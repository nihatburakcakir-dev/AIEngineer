"""Read-only prompt-routing matrix for the running AI Engineer backend.

The script calls only /v1/plan. It never approves or applies a change set.
Each case verifies the operation contract, not merely that HTTP returned 200.
"""

from __future__ import annotations

from copy import deepcopy
import json
import time
import urllib.error
import urllib.request


URL = "http://127.0.0.1:8080/v1/plan"
REFERENCE = "Assets/AIEngineerGenerated/References/arka2_5fd8d0878d.png"
PREFAB = "Assets/AIEngineerGenerated/Effects/ButtonVFX_e6b2042980c1.prefab"
LIGHTNING = "Assets/Matthew Guz/Hits Effects FREE/Prefab/Lightning Hit Blue.prefab"
AUDIO = "Assets/Combo.wav"
BUTTON = "Canvas/MenuPanel/Start"

BASE = {
    "projectPath": r"C:\Bozkut1\Bozkurt",
    "activeScene": "Assets/Scenes/SampleScene.unity",
    "referenceViews": [],
    "assetMode": "2d",
    "modelMode": "local",
    "language": "Turkish",
    "objects": [
        {
            "name": "Text (TMP)",
            "path": f"{BUTTON}/Text (TMP)",
            "components": ["TextMeshProUGUI"],
        },
        {
            "name": "Start",
            "path": BUTTON,
            "components": ["UnityEngine.UI.Button", "Image"],
        },
        {
            "name": "MaviTop",
            "path": "MaviTop",
            "components": ["Transform", "SpriteRenderer", "CircleCollider2D"],
        },
        {
            "name": "AI Feature - Ball Pop Lightning",
            "path": "AI Feature - Ball Pop Lightning",
            "components": ["Transform", "BallPopLightningObserver"],
        },
        {
            "name": "Canvas",
            "path": "Canvas",
            "components": ["Canvas", "CanvasScaler", "GraphicRaycaster"],
        },
    ],
    "project": {
        "scenes": ["Assets/Scenes/SampleScene.unity"],
        "prefabs": [PREFAB, LIGHTNING],
        "materials": [],
        "textures": [REFERENCE],
        "audio": [AUDIO],
        "scripts": [
            "Assets/Scripts/Managers/BallSpawner.cs",
            "Assets/Scripts/Shooter/BallShooter.cs",
        ],
        "animations": [],
    },
}


def request_plan(name: str, prompt: str, **overrides):
    payload = deepcopy(BASE)
    payload.update(overrides)
    payload["prompt"] = prompt
    request = urllib.request.Request(
        URL,
        json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        {"Content-Type": "application/json; charset=utf-8"},
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        raise AssertionError(f"{name}: HTTP {error.code}: {body[:900]}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(
            "AI Engineer backend is not ready at http://127.0.0.1:8080. "
            "Start it with: python -m Source.Server.autonomous_server"
        ) from error
    elapsed = time.perf_counter() - started
    kinds = [item["kind"] for item in result.get("operations", [])]
    print(
        f"{name:30} {elapsed:6.2f}s  model={result.get('model')} "
        f"count={len(kinds)} kinds={kinds}"
    )
    return result


def kinds(result):
    return [item["kind"] for item in result.get("operations", [])]


def require_no(result, *forbidden):
    emitted = set(kinds(result))
    assert emitted.isdisjoint(forbidden), (emitted, forbidden)


def main():
    passed = 0

    # 1. New, button-triggered, one-shot VFX.
    result = request_plan(
        "vfx_button_one_shot",
        "Başlat butonuna basıldığında ekranın ortasında tek seferlik mor "
        "elektriklerle çevrili buz kasırgası oluştur. Duman veya ateş ekleme.",
        imagePath="",
    )
    assert result["model"] == "deterministic-vfx-recipe"
    assert kinds(result) == ["create_effect", "write_text", "add_component", "set_property"]
    effect = result["operations"][0]
    assert effect["loop"] is False and effect["playOnAwake"] is False
    assert effect["systems"] == ["lightning", "wind", "frost"]
    passed += 1

    # 2. Existing VFX must be wired, never regenerated.
    result = request_plan(
        "vfx_existing_button",
        "ButtonVFX_e6b2042980c1 efekti Start butonuna basınca bir kez çalışsın.",
        imagePath=REFERENCE,
    )
    assert result["model"] == "deterministic-existing-vfx-trigger"
    assert kinds(result) == ["write_text", "add_component", "set_property"]
    require_no(result, "generate_image", "generate_vfx", "create_effect")
    assert result["operations"][1]["targetPath"] == BUTTON
    passed += 1

    # 3. Existing prefab placement must instantiate the named asset.
    result = request_plan(
        "prefab_screen_center",
        "ButtonVFX_e6b2042980c1 efektini referans görselimin tam ortasına ekle.",
        imagePath=REFERENCE,
    )
    assert result["model"] == "deterministic-prefab-placement"
    assert kinds(result) == ["instantiate_prefab"]
    assert result["operations"][0]["targetRegion"] == "screen_center"
    passed += 1

    # 4. A simple object glow uses a bounded ParticleSystem recipe.
    result = request_plan(
        "scene_object_glow",
        "MaviTop nesnesinin üzerinde sürekli, yumuşak mavi parlama efekti oluştur.",
        imagePath="",
    )
    assert kinds(result) == ["create_effect"]
    assert result["operations"][0]["targetPath"] == "MaviTop"
    assert result["operations"][0]["loop"] is True
    require_no(result, "generate_image", "generate_vfx", "create_ui_screen")
    passed += 1

    # 5. Explicit removal must never be interpreted as effect creation.
    result = request_plan(
        "effect_remove",
        "MaviTop üzerindeki parçacık efektini kaldır; yeni efekt oluşturma.",
        imagePath="",
    )
    require_no(result, "create_effect", "generate_vfx", "generate_image")
    passed += 1

    # 6. Grounded lightning + an explicitly named existing audio asset.
    result = request_plan(
        "effect_audio_wiring",
        "Top patladığında mevcut yıldırım efektiyle birlikte Assets/Combo.wav "
        "sesini aynı noktadan bir kez çal.",
        imagePath="",
    )
    assert result["model"] == "grounded-effect-audio-router"
    assert kinds(result) == ["assign_audio", "set_property", "set_property"]
    assert result["operations"][0]["audioClipPath"] == AUDIO
    passed += 1

    # 7. Reference edit must preserve the image and produce a Sprite prefab.
    result = request_plan(
        "reference_sprite_edit",
        "Referans görselindeki kurdun yalnızca gözlerini sarı yap ve sprite prefab olarak ver.",
        imagePath=REFERENCE,
    )
    assert kinds(result) == ["generate_image", "create_prefab"]
    edit = result["operations"][0]
    assert edit["preserveUnmaskedPixels"] is True
    assert edit["targetColor"] == "#FFD21F"
    passed += 1

    # 8. Single-view 3D is routed directly to local Hunyuan.
    result = request_plan(
        "reference_3d_single",
        "Bu referans görselini yüksek kaliteli hacimli 3D modele çevir.",
        imagePath=REFERENCE,
        assetMode="3d",
    )
    assert kinds(result) == ["generate_3d"]
    assert result["model"] == "local-hunyuan3d-router"
    require_no(result, "create_scene", "create_prefab")
    passed += 1

    # 9. Multi-view 3D chooses the multi-view route.
    result = request_plan(
        "reference_3d_multiview",
        "Ön, sol, sağ ve arka referansları kullanarak tutarlı bir 3D model oluştur.",
        imagePath=REFERENCE,
        referenceViews=[REFERENCE, REFERENCE, REFERENCE, REFERENCE],
        assetMode="3d",
    )
    assert kinds(result) == ["generate_3d"]
    assert result["model"] == "local-hunyuan3d-2mv-standard-router"
    assert result["operations"][0]["octreeResolution"] == 380
    passed += 1

    # 10. A UI theme request must not drift into VFX merely because it says ice.
    result = request_plan(
        "ui_ice_theme",
        "Buz temalı mobil ana menü oluştur; Başlat ve Ayarlar butonları olsun.",
        imagePath="",
    )
    require_no(result, "create_effect", "generate_vfx", "generate_3d")
    assert "create_ui_screen" in kinds(result)
    passed += 1

    # 11. A selected script edit must remain a code edit.
    result = request_plan(
        "code_existing_script",
        "BallSpawner içindeki başlangıç top sayısını 25'ten 35'e çıkar. "
        "Başka oyun davranışını değiştirme.",
        imagePath="",
        selectedAssets=["Assets/Scripts/Managers/BallSpawner.cs"],
    )
    assert set(kinds(result)).issubset({"replace_text", "write_text"})
    assert "replace_text" in kinds(result)
    require_no(result, "create_effect", "create_ui_screen", "generate_prototype")
    passed += 1

    # 12. Explicit deletion may disable/delete only the named target.
    result = request_plan(
        "scene_object_remove",
        "Sahnedeki 'AI Feature - Ball Pop Lightning' nesnesini kaldır. "
        "Başka nesnelere dokunma.",
        imagePath="",
    )
    require_no(result, "create_effect", "create_ui_screen", "generate_prototype")
    assert any(
        item.get("targetPath") == "AI Feature - Ball Pop Lightning"
        for item in result.get("operations", [])
    )
    passed += 1

    # 13. Cross-device mobile layout uses existing CanvasScaler immediately.
    result = request_plan(
        "mobile_responsive_canvas",
        "Mevcut sahne ekranımı tüm mobil telefon cihazlarında taşmadan ve düzenli "
        "şekilde ekranı kaplayacak biçimde ayarla.",
        imagePath="",
        targetOrientation="landscape",
    )
    assert result["model"] == "deterministic-responsive-canvas"
    assert kinds(result) == ["set_property"] * 4
    assert result["operations"][0]["targetPath"] == "Canvas"
    passed += 1

    result = request_plan(
        "existing_buttons_only",
        "Arka plani degistirmeden mevcut menudeki tum dugmeleri Gokturk oyma metal "
        "levha stilinde yap. Yazilar ayri Unity metni kalsin.",
        imagePath="",
    )
    assert result["model"] == "deterministic-ui-style-specialist"
    assert kinds(result) == ["restyle_ui_buttons"]
    require_no(result, "generate_image", "create_ui_screen")
    passed += 1

    result = request_plan(
        "existing_button_layout",
        "Start dugmesini biraz yukari tasi ve daha guzel mavi bir tasarim yap; "
        "yeni gorsel uretme.",
        imagePath="",
    )
    assert result["model"] == "deterministic-button-layout"
    require_no(result, "generate_image", "create_ui_screen")
    assert all(item.get("targetPath") == BUTTON for item in result["operations"])
    passed += 1

    print(f"LIVE_PROMPT_MATRIX_OK {passed}/15")


if __name__ == "__main__":
    main()
