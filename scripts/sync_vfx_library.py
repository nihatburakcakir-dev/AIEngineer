"""Download approved free Unity VFX sources and build a searchable catalog."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from urllib.request import Request, urlopen
import zipfile
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "Data" / "VFXLibrary" / "sources.json"
LIBRARY = ROOT / "Tools" / "VFXLibrary"
INDEX = ROOT / "Data" / "VFXLibrary" / "index.json"
ASSET_SUFFIXES = {
    ".prefab": "prefab",
    ".vfx": "vfx_graph",
    ".shadergraph": "shader_graph",
    ".shader": "shader",
    ".compute": "compute_shader",
    ".mat": "material",
    ".anim": "animation",
    ".controller": "animator_controller",
    ".png": "texture",
    ".tga": "texture",
    ".exr": "texture",
}


def run(command: list[str], cwd: Path | None = None) -> None:
    subprocess.run(command, cwd=cwd, check=True)


def sync_source(source: dict, update: bool) -> Path:
    target = LIBRARY / source["id"]
    if source.get("sourceType") == "zip":
        marker = target / ".ai-engineer-source.json"
        if marker.exists() and not update:
            return target
        archive = LIBRARY / "_downloads" / f"{source['id']}.zip"
        archive.parent.mkdir(parents=True, exist_ok=True)
        request = Request(source["url"], headers={"User-Agent": "AIEngineer-VFXLibrary/1.0"})
        with urlopen(request, timeout=120) as response:
            archive.write_bytes(response.read())
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        with zipfile.ZipFile(archive) as bundle:
            for member in bundle.infolist():
                destination = (target / member.filename).resolve()
                if target.resolve() not in destination.parents and destination != target.resolve():
                    raise RuntimeError(f"Unsafe archive member: {member.filename}")
            bundle.extractall(target)
        marker.write_text(json.dumps({
            "url": source["url"],
            "license": source["license"],
        }, indent=2), encoding="utf-8")
        return target
    if (target / ".git").exists():
        if update:
            run(["git", "pull", "--ff-only"], target)
        return target
    if target.exists():
        raise RuntimeError(f"Target exists but is not a git checkout: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    run(["git", "clone", "--depth", "1", "--filter=blob:none", source["url"], str(target)])
    return target


def find_license(source_root: Path) -> str:
    candidates = sorted(
        path for path in source_root.iterdir()
        if path.is_file() and path.name.casefold().startswith(("license", "copying"))
    )
    return str(candidates[0].relative_to(ROOT)).replace("\\", "/") if candidates else ""


def build_index(sources: list[dict]) -> dict:
    records: list[dict] = []
    installed: list[dict] = []
    for source in sources:
        source_root = LIBRARY / source["id"]
        if not source_root.exists():
            continue
        license_path = find_license(source_root)
        count = 0
        for path in source_root.rglob("*"):
            if not path.is_file() or ".git" in path.parts:
                continue
            suffix = path.suffix.casefold()
            asset_type = ASSET_SUFFIXES.get(suffix)
            if not asset_type:
                continue
            relative = str(path.relative_to(source_root)).replace("\\", "/")
            searchable = " ".join((
                source["name"],
                relative,
                " ".join(source.get("tags", [])),
                source.get("pipeline", ""),
            )).casefold()
            records.append({
                "sourceId": source["id"],
                "sourceName": source["name"],
                "license": source["license"],
                "licensePath": license_path,
                "pipeline": source.get("pipeline", "Unknown"),
                "type": asset_type,
                "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                "relativePath": relative,
                "tags": source.get("tags", []),
                "searchText": searchable,
            })
            count += 1
        installed.append({
            "id": source["id"],
            "name": source["name"],
            "license": source["license"],
            "licensePath": license_path,
            "assetCount": count,
        })
    result = {
        "schemaVersion": 1,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "installedSources": installed,
        "assetCount": len(records),
        "assets": records,
    }
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true", help="Clone enabled sources.")
    parser.add_argument("--update", action="store_true", help="Fast-forward installed sources.")
    parser.add_argument("--include-large", action="store_true", help="Include disabled large sources.")
    parser.add_argument("--clean-index", action="store_true", help="Rebuild the catalog only.")
    args = parser.parse_args()

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    sources = [
        source for source in manifest["sources"]
        if source.get("enabled") or args.include_large
    ]
    if args.download:
        if not shutil.which("git"):
            raise RuntimeError("git is required to download VFX sources.")
        for source in sources:
            print(f"[VFX] Syncing {source['name']} ({source['license']})")
            sync_source(source, args.update)
    result = build_index(sources)
    print(f"[VFX] Indexed {result['assetCount']} assets from {len(result['installedSources'])} sources.")
    print(f"[VFX] Catalog: {INDEX}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
