"""Download and curate license-tracked candidates for intent-model training.

This script deliberately produces *candidate* corpora. Nothing it downloads is
promoted to the gold SFT set until it passes provenance and human review.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen


SOURCES = (
    {
        "id": "vishnuOI/unity-dev-instructions",
        "url": "https://huggingface.co/datasets/vishnuOI/unity-dev-instructions/resolve/main/data/train.jsonl",
        "filename": "unity_dev_train.jsonl",
        "license": "CC-BY-4.0",
        "use": "Unity-domain candidate examples; retain row-level source attribution",
    },
    {
        "id": "vishnuOI/unity-dev-instructions-test",
        "url": "https://huggingface.co/datasets/vishnuOI/unity-dev-instructions/resolve/main/data/test.jsonl",
        "filename": "unity_dev_test.jsonl",
        "license": "CC-BY-4.0",
        "use": "Holdout candidates only; never merge into training split",
    },
)

UNITY_CATEGORIES = {
    "animation", "audio", "editor", "gameplay", "graphics", "input",
    "mobile", "networking", "performance", "physics", "rendering",
    "scripting", "ui", "xr",
}
TURKISH_INTENT_TERMS = re.compile(
    r"\b(ekle|ekleme|oluştur|üret|değiştir|düzenle|kaldır|sil|koru|"
    r"dokunma|yalnızca|sadece|tüm|hepsi|yeniden|düzelt|onar|"
    r"sınıflandır|çıkar|dönüştür|json|listele|açıkla)\b",
    re.IGNORECASE,
)
MOJIBAKE_MARKERS = ("Ã", "Ä", "Å", "Â")


def download(url: str, destination: Path) -> None:
    if destination.exists() and destination.stat().st_size:
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".partial")
    request = Request(url, headers={"User-Agent": "AIEngineer-DatasetPrep/1.0"})
    digest = hashlib.sha256()
    with urlopen(request, timeout=120) as response, partial.open("wb") as output:
        while chunk := response.read(1024 * 1024):
            output.write(chunk)
            digest.update(chunk)
    partial.replace(destination)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def write_jsonl(path: Path, rows) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8", newline="\n") as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + "\n")
            count += 1
    return count


def unity_candidates(path: Path):
    with path.open(encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            instruction = str(row.get("instruction", "")).strip()
            response = str(row.get("response", "")).strip()
            category = str(row.get("category", "")).casefold()
            if (
                not instruction
                or not response
                or any(marker in instruction + response for marker in MOJIBAKE_MARKERS)
                or category not in UNITY_CATEGORIES
            ):
                continue
            provenance = str(row.get("source", "unknown"))
            yield {
                "instruction": instruction,
                "output": response,
                "metadata": {
                    "dataset": "vishnuOI/unity-dev-instructions",
                    "row_id": row.get("id", ""),
                    "source": provenance,
                    "category": category,
                    "license": "CC-BY-4.0",
                    # The aggregate dataset license is not enough to prove the
                    # license of every upstream documentation/Q&A/repository row.
                    "review_required": True,
                    "purpose": "domain_knowledge_candidate",
                },
            }


def turkish_candidates(path: Path, limit: int):
    with path.open(encoding="utf-8") as source:
        rows = json.load(source)
    count = 0
    for row in rows:
        instruction = str(row.get("instruction", "")).strip()
        output = str(row.get("output", "")).strip()
        if (
            not instruction
            or not output
            or any(marker in instruction + output for marker in MOJIBAKE_MARKERS)
            or not TURKISH_INTENT_TERMS.search(instruction)
        ):
            continue
        yield {
            "instruction": instruction,
            "input": str(row.get("input", "")).strip(),
            "output": output,
            "metadata": {
                "dataset": "TFLai/Turkish-Alpaca",
                "license": "Apache-2.0",
                "review_required": True,
                "purpose": "turkish_instruction_augmentation_candidate",
            },
        }
        count += 1
        if count >= limit:
            break


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("Data/IntentTraining"))
    args = parser.parse_args()
    raw = args.root / "raw"
    curated = args.root / "candidates"

    manifest = {"policy": "candidate-only; human and license review required", "sources": []}
    for item in SOURCES:
        destination = raw / item["filename"]
        download(item["url"], destination)
        manifest["sources"].append({
            **item,
            "path": destination.as_posix(),
            "bytes": destination.stat().st_size,
            "sha256": sha256(destination),
        })

    unity_count = write_jsonl(
        curated / "unity_domain_candidates.jsonl",
        unity_candidates(raw / "unity_dev_train.jsonl"),
    )
    manifest["outputs"] = {
        "unity_domain_candidates": unity_count,
    }
    args.root.mkdir(parents=True, exist_ok=True)
    (args.root / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest["outputs"], ensure_ascii=False))


if __name__ == "__main__":
    main()
