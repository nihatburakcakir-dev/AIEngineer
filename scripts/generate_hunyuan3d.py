"""Generate a Unity-ready OBJ from a reference image with Hunyuan3D 2.1."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import threading
import time


class ProgressReporter:
    """Writes an atomic heartbeat consumed by the Unity editor dashboard."""

    def __init__(self, path: str | None):
        self.path = Path(path).resolve() if path else None
        self.stage = "starting"
        self.percent = 1
        self.message = "3D üretimi hazırlanıyor"
        self.started = time.time()
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        if self.path is None:
            return
        self.write()
        self._thread = threading.Thread(target=self._heartbeat, daemon=True)
        self._thread.start()

    def update(self, stage: str, percent: int, message: str):
        self.stage = stage
        self.percent = percent
        self.message = message
        self.write()

    def finish(self, stage: str, percent: int, message: str):
        self.update(stage, percent, message)
        self._stop.set()

    def write(self):
        if self.path is None:
            return
        payload = {
            "stage": self.stage,
            "percent": self.percent,
            "message": self.message,
            "startedAtUnix": self.started,
            "heartbeatUnix": time.time(),
            "processId": os.getpid(),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )
        os.replace(temporary, self.path)

    def _heartbeat(self):
        while not self._stop.wait(2.0):
            try:
                self.write()
            except OSError:
                pass


_progress = ProgressReporter(None)


def prepare_reference(image_path: Path, preview_path: Path):
    from PIL import Image
    from hy3dshape.rembg import BackgroundRemover
    import numpy as np

    source = Image.open(image_path).convert("RGB")
    image = Image.open(image_path)
    alpha = image.getchannel("A") if "A" in image.getbands() else None
    needs_removal = image.mode == "RGB" or alpha is None or alpha.getextrema()[0] == 255
    if needs_removal:
        print(json.dumps({"stage": "removing_background"}, ensure_ascii=False), flush=True)
        image = BackgroundRemover()(source)
        alpha_values = np.asarray(image.convert("RGBA"))[:, :, 3]
        solid_fraction = float((alpha_values > 127).mean())
        mean_alpha = float(alpha_values.mean() / 255.0)
        if solid_fraction < 0.08 or mean_alpha < 0.12:
            print(json.dumps({
                "stage": "background_fallback",
                "reason": "u2net_removed_foreground",
                "solidFraction": round(solid_fraction, 5),
                "meanAlpha": round(mean_alpha, 5),
            }, ensure_ascii=False), flush=True)
            image = _grabcut_reference(source)
    else:
        image = image.convert("RGBA")
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(preview_path)
    return image


def _grabcut_reference(source):
    """Preserve dark subjects with luminous outlines when U2Net erases them."""
    import cv2
    import numpy as np
    from PIL import Image

    rgb = np.asarray(source.convert("RGB"))
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    height, width = bgr.shape[:2]
    border = max(2, int(min(height, width) * 0.025))
    rectangle = (border, border, width - border * 2, height - border * 2)
    mask = np.full((height, width), cv2.GC_BGD, dtype=np.uint8)
    background = np.zeros((1, 65), dtype=np.float64)
    foreground = np.zeros((1, 65), dtype=np.float64)
    cv2.grabCut(
        bgr, mask, rectangle, background, foreground, 8, cv2.GC_INIT_WITH_RECT
    )
    alpha = np.where(
        (mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0
    ).astype(np.uint8)
    kernel = np.ones((3, 3), dtype=np.uint8)
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, kernel, iterations=2)
    alpha = cv2.GaussianBlur(alpha, (5, 5), 0)
    if float((alpha > 127).mean()) < 0.08:
        raise RuntimeError(
            "Reference foreground could not be isolated safely; 3D generation was stopped."
        )
    return Image.fromarray(np.dstack((rgb, alpha)), "RGBA")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--scene", required=True)
    parser.add_argument("--model-root", default=r"C:\AIEngineer\Models\Hunyuan3D-2.1")
    parser.add_argument("--repo", default=r"C:\AIEngineer\Tools\Hunyuan3D-2.1")
    parser.add_argument("--multiview-model-root", default=r"C:\AIEngineer\Models\Hunyuan3D-2mv")
    parser.add_argument("--multiview-repo", default=r"C:\AIEngineer\Tools\Hunyuan3D-2mv")
    parser.add_argument(
        "--texture-model-root",
        default=r"C:\AIEngineer\Models\Hunyuan3D-2.1\tencent\Hunyuan3D-2.1",
    )
    parser.add_argument("--skip-texture", action="store_true")
    parser.add_argument("--front")
    parser.add_argument("--left")
    parser.add_argument("--right")
    parser.add_argument("--back")
    parser.add_argument("--steps", type=int, default=30)
    parser.add_argument("--octree-resolution", type=int, default=256)
    parser.add_argument("--seed", type=int, default=12345)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--progress-file")
    return parser.parse_args()


def main() -> int:
    global _progress
    args = parse_args()
    _progress = ProgressReporter(args.progress_file)
    _progress.start()
    _progress.update("preparing", 5, "Referans görseller hazırlanıyor")
    image_path = Path(args.image).resolve()
    output_path = Path(args.output).resolve()
    scene_path = args.scene.replace("\\", "/")
    repo = Path(args.repo).resolve()
    multiview_repo = Path(args.multiview_repo).resolve()
    view_paths = {
        name: Path(value).resolve()
        for name, value in (
            ("front", args.front),
            ("left", args.left),
            ("right", args.right),
            ("back", args.back),
        )
        if value
    }
    is_multiview = len(view_paths) >= 2
    if not image_path.is_file():
        raise FileNotFoundError(f"Reference image does not exist: {image_path}")
    if not (repo / "hy3dshape").is_dir():
        raise FileNotFoundError(f"Hunyuan3D repository is missing: {repo}")
    if output_path.suffix.lower() != ".obj":
        raise ValueError("Unity output must use .obj for native Unity import.")

    os.environ["HY3DGEN_MODELS"] = str(Path(args.model_root).resolve())
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    sys.path.insert(0, str(repo / "hy3dshape"))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    isolated_path = output_path.with_name(output_path.stem + "_isolated.png")
    prepared_image = prepare_reference(image_path, isolated_path)
    prepared_views = {}
    if is_multiview:
        if not (multiview_repo / "hy3dgen" / "shapegen").is_dir():
            raise FileNotFoundError(f"Hunyuan3D-2mv repository is missing: {multiview_repo}")
        for view_name, view_path in view_paths.items():
            if not view_path.is_file():
                raise FileNotFoundError(f"{view_name} reference does not exist: {view_path}")
            view_output = output_path.with_name(output_path.stem + f"_{view_name}_isolated.png")
            prepared_views[view_name] = prepare_reference(view_path, view_output)
    if args.prepare_only:
        _progress.finish("complete", 100, "Referans hazırlığı tamamlandı")
        print(json.dumps({
            "stage": "prepared",
            "output": str(isolated_path),
        }, ensure_ascii=False), flush=True)
        return 0

    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("Hunyuan3D requires a CUDA GPU, but CUDA is unavailable.")

    provider = "tencent/Hunyuan3D-2mv" if is_multiview else "tencent/Hunyuan3D-2.1"
    _progress.update("loading_model", 15, "3D modeli GPU belleğine yükleniyor")
    print(json.dumps({
        "stage": "loading_model",
        "provider": provider,
        "gpu": torch.cuda.get_device_name(0),
        "image": str(image_path),
        "views": list(prepared_views),
    }, ensure_ascii=False), flush=True)

    if is_multiview:
        sys.path.insert(0, str(multiview_repo))
        from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
        pipeline = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
            str(Path(args.multiview_model_root).resolve()),
            subfolder="hunyuan3d-dit-v2-mv",
            use_safetensors=True,
            device="cuda",
        )
        generator = torch.manual_seed(args.seed)
        generation_image = prepared_views
    else:
        from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline
        pipeline = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
            "tencent/Hunyuan3D-2.1",
            subfolder="hunyuan3d-dit-v2-1",
            device="cuda",
            dtype=torch.float16,
        )
        generator = torch.Generator(device="cuda").manual_seed(args.seed)
        generation_image = prepared_image
    _progress.update("generating_mesh", 25, "3D geometri oluşturuluyor")
    print(json.dumps({"stage": "generating_mesh"}, ensure_ascii=False), flush=True)
    mesh = pipeline(
        image=generation_image,
        num_inference_steps=args.steps,
        octree_resolution=args.octree_resolution,
        generator=generator,
    )[0]
    extents = mesh.extents
    volume_ratio = float(min(extents) / max(extents)) if max(extents) > 0 else 0.0
    if volume_ratio < 0.05:
        raise RuntimeError(
            "Hunyuan3D produced a flat relief instead of a 3D object "
            f"(extents={extents.tolist()}, volumeRatio={volume_ratio:.4f})."
        )
    mesh.export(str(output_path), include_normals=True)
    _progress.update("mesh_ready", 65, "Geometri hazır; kaplama aşamasına geçiliyor")
    vertex_count = int(len(mesh.vertices))
    face_count = int(len(mesh.faces))

    textured = False
    if not args.skip_texture:
        _progress.update("generating_pbr_texture", 70, "PBR texture ve malzemeler üretiliyor")
        print(json.dumps({"stage": "generating_pbr_texture"}, ensure_ascii=False), flush=True)
        del pipeline
        del mesh
        import gc
        gc.collect()
        torch.cuda.empty_cache()
        _generate_pbr_texture(
            output_path,
            isolated_path,
            repo,
            Path(args.texture_model_root).resolve(),
        )
        textured = True
        _progress.update("texture_ready", 95, "Texture hazır; Unity dosyaları yazılıyor")

    manifest_path = output_path.parent / f"{output_path.stem}.scene.json"
    manifest_path.write_text(json.dumps({
        "modelAssetPath": _unity_asset_path(output_path),
        "sceneAssetPath": scene_path,
        "prefabAssetPath": (
            "Assets/AIEngineerGenerated/Prefabs3D/" + output_path.stem + ".prefab"
        ),
        "rootName": output_path.stem,
        "sourceImage": str(image_path),
        "provider": provider,
        "seed": args.seed,
        "textured": textured,
        "albedoAssetPath": _unity_asset_path(output_path.with_suffix(".png")) if textured else "",
        "metallicSmoothnessAssetPath": (
            _unity_asset_path(output_path.with_name(output_path.stem + "_metallic_smoothness.png"))
            if textured else ""
        ),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    _progress.finish("complete", 100, "3D model ve texture tamamlandı")
    print(json.dumps({
        "stage": "complete",
        "output": str(output_path),
        "manifest": str(manifest_path),
        "seconds": round(time.time() - started, 1),
        "vertices": vertex_count,
        "faces": face_count,
        "extents": [round(float(value), 5) for value in extents],
        "volumeRatio": round(volume_ratio, 5),
        "textured": textured,
    }, ensure_ascii=False), flush=True)
    return 0


def _generate_pbr_texture(
    mesh_path: Path,
    reference_path: Path,
    repo: Path,
    texture_model_root: Path,
) -> None:
    model_folder = texture_model_root / "hunyuan3d-paintpbr-v2-1"
    required = (
        model_folder / "unet" / "diffusion_pytorch_model.bin",
        model_folder / "text_encoder" / "pytorch_model.bin",
        model_folder / "image_encoder" / "model.safetensors",
        model_folder / "vae" / "diffusion_pytorch_model.bin",
    )
    missing = [str(path) for path in required if not path.is_file() or path.stat().st_size < 1024]
    if missing:
        raise FileNotFoundError("Hunyuan3D PBR texture weights are incomplete: " + ", ".join(missing))

    # BasicSR 1.4.2 imports a private module removed by recent TorchVision.
    # The public implementation is unchanged, so expose a small compatibility
    # alias instead of downgrading the CUDA-matched Torch/TorchVision pair.
    import types
    import torchvision.transforms.functional as torchvision_functional

    if "torchvision.transforms.functional_tensor" not in sys.modules:
        functional_tensor = types.ModuleType(
            "torchvision.transforms.functional_tensor"
        )
        functional_tensor.rgb_to_grayscale = (
            torchvision_functional.rgb_to_grayscale
        )
        sys.modules["torchvision.transforms.functional_tensor"] = (
            functional_tensor
        )

    paint_root = repo / "hy3dpaint"
    sys.path.insert(0, str(paint_root))
    from textureGenPipeline import Hunyuan3DPaintConfig, Hunyuan3DPaintPipeline

    config = Hunyuan3DPaintConfig(max_num_view=6, resolution=512)
    config.multiview_cfg_path = str(paint_root / "cfgs" / "hunyuan-paint-pbr.yaml")
    config.custom_pipeline = str(paint_root / "hunyuanpaintpbr")
    config.multiview_pretrained_path = str(texture_model_root)
    local_dino = texture_model_root.parents[2] / "dinov2-giant"
    if local_dino.joinpath("model.safetensors").is_file():
        config.dino_ckpt_path = str(local_dino)
    config.realesrgan_ckpt_path = str(paint_root / "ckpt" / "RealESRGAN_x4plus.pth")
    if not Path(config.realesrgan_ckpt_path).is_file():
        raise FileNotFoundError("RealESRGAN texture enhancer is missing: " + config.realesrgan_ckpt_path)

    paint_pipeline = Hunyuan3DPaintPipeline(config)
    paint_pipeline(
        mesh_path=str(mesh_path),
        image_path=str(reference_path),
        output_mesh_path=str(mesh_path),
        use_remesh=False,
        save_glb=False,
    )
    _create_unity_metallic_smoothness(mesh_path)


def _create_unity_metallic_smoothness(mesh_path: Path) -> None:
    from PIL import Image
    import numpy as np

    metallic_path = _first_existing_texture(
        mesh_path, ("_metallic.png", "_metallic.jpg", "_metallic.jpeg")
    )
    roughness_path = _first_existing_texture(
        mesh_path, ("_roughness.png", "_roughness.jpg", "_roughness.jpeg")
    )
    if not metallic_path.is_file() or not roughness_path.is_file():
        raise FileNotFoundError("PBR generation completed without metallic or roughness maps.")
    metallic = np.asarray(Image.open(metallic_path).convert("L"), dtype=np.uint8)
    roughness_image = Image.open(roughness_path).convert("L").resize(
        (metallic.shape[1], metallic.shape[0])
    )
    roughness = np.asarray(roughness_image, dtype=np.uint8)
    mask = np.zeros((metallic.shape[0], metallic.shape[1], 4), dtype=np.uint8)
    mask[:, :, 0] = metallic
    mask[:, :, 3] = 255 - roughness
    Image.fromarray(mask, "RGBA").save(
        mesh_path.with_name(mesh_path.stem + "_metallic_smoothness.png")
    )
    albedo_path = _first_existing_texture(mesh_path, (".png", ".jpg", ".jpeg"))
    if albedo_path.suffix.casefold() != ".png":
        Image.open(albedo_path).convert("RGB").save(mesh_path.with_suffix(".png"))


def _first_existing_texture(mesh_path: Path, suffixes: tuple[str, ...]) -> Path:
    for suffix in suffixes:
        candidate = mesh_path.with_name(mesh_path.stem + suffix)
        if candidate.is_file():
            return candidate
    return mesh_path.with_name(mesh_path.stem + suffixes[0])


def _unity_asset_path(path: Path) -> str:
    parts = list(path.parts)
    indexes = [index for index, part in enumerate(parts) if part.lower() == "assets"]
    if not indexes:
        raise ValueError(f"Output must be inside a Unity Assets folder: {path}")
    return "/".join(parts[indexes[-1]:])


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BaseException as error:
        if not isinstance(error, SystemExit) or error.code not in (None, 0):
            _progress.finish("failed", 100, "3D üretimi başarısız: " + str(error))
        raise
