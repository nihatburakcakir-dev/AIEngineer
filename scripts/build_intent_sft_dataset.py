"""Build leakage-safe SFT splits for AI Engineer semantic intent extraction."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Source.Core.Planner.intent_contract import IntentContractResolver
from Source.Core.Planner.semantic_intent_resolver import PROMPT, SYSTEM


ROOT = Path("Data/IntentTraining")
SCENARIOS = (
    {
        "id": "ui_recolour_only",
        "prompts": [
            "Yalnızca mevcut Başlat ve Ayarlar butonlarını mavi yap; arka planı değiştirme.",
            "Sadece Unity butonlarının rengini maviye çevir, diğer UI öğelerine dokunma.",
            "Mevcut menü düğmelerini blue yap fakat background aynı kalsın.",
            "Butonları mavi metal levha stiline getir; sahneyi ve arka planı koru.",
        ],
        "targets": ["existing Unity buttons"],
        "preserve": ["background", "scene", "other UI elements"],
        "criteria": ["existing buttons are blue", "background is unchanged"],
    },
    {
        "id": "reference_background_redesign",
        "prompts": [
            "Referanstaki arka planı Türk mitolojisine göre yeniden üret; kurdu koru, yazı ve sahte butonları kaldır. Ses veya 3D ekleme.",
            "Görseli Türk mitolojisi temasıyla düzenle. Kurt kalsın; resme gömülü metinleri ve sahte kontrolleri temizle. 3D ve ses istemiyorum.",
            "Reference image içindeki background'u yeniden tasarla, wolf karakterini değiştirme, baked text ve button çizimlerini kaldır; audio ekleme.",
            "Arka plan sanatını Göktürk temasına uyarla ama kurda dokunma. Görseldeki yazıları sil, gerçek butonları daha sonra Unity'de tut; 3D üretme.",
        ],
        "targets": ["reference background", "baked text", "fake buttons"],
        "preserve": ["wolf character", "real Unity controls"],
        "criteria": ["background reflects Turkish mythology", "wolf is preserved", "baked UI is removed"],
    },
    {
        "id": "looping_crystal_glow",
        "prompts": [
            "Sahnedeki tüm mavi kristallere sürekli yumuşak mavi parlama ekle; MaviTop'a uygulama.",
            "Referansta görünen 5-6 kristalin hepsi sonsuz döngüde mavi yanıp sönsün, top nesnelerine efekt verme.",
            "Make every blue crystal pulse blue continuously; exclude MaviTop and do not add smoke or fire.",
            "Bütün kristaller nefes alır gibi mavi parlayıp sönsün. Duman, ateş ve ses ekleme.",
        ],
        "targets": ["all blue crystals"],
        "preserve": ["MaviTop"],
        "criteria": ["every crystal pulses continuously", "excluded objects receive no effect"],
    },
    {
        "id": "button_one_shot_vfx",
        "prompts": [
            "Başlat butonuna basıldığında ekran ortasında tek seferlik mor elektrikli buz kasırgası oluştur; duman veya ateş ekleme.",
            "Start tıklanınca bir kez purple lightning ve frost kasırgası oynat. Smoke, fire ve audio kullanma.",
            "Buton click olayında merkezde bir defa mor elektrikli buz efekti çalışsın; döngüye alma ve ses ekleme.",
            "Başlat düğmesi yalnızca bir kere mor buz fırtınası tetiklesin. Duman ve ateş olmasın.",
        ],
        "targets": ["Start button", "screen center"],
        "preserve": ["existing scene"],
        "criteria": ["effect is triggered by the button", "effect plays once", "excluded systems are absent"],
    },
    {
        "id": "remove_existing_effect",
        "prompts": [
            "MaviTop üzerindeki parçacık efektini kaldır; yerine yeni efekt oluşturma.",
            "Remove the ParticleSystem child from MaviTop and do not generate a replacement.",
            "Mavi topun glow efektini sil, başka hiçbir nesneye dokunma.",
            "Yalnızca seçili nesnedeki mevcut VFX'i devre dışı bırak; yeni içerik üretme.",
        ],
        "targets": ["existing effect on MaviTop"],
        "preserve": ["MaviTop", "other scene objects"],
        "criteria": ["existing effect is removed or disabled", "no replacement is created"],
    },
    {
        "id": "code_null_repair",
        "prompts": [
            "BallShooter.SwapBalls içindeki NullReferenceException hatasını proje koduna göre düzelt.",
            "Fix the null reference at BallShooter.cs line 199 without changing unrelated gameplay.",
            "Console'daki SwapBalls null hatasını onar ve derlemeyi doğrula.",
            "BallShooter scriptindeki null erişimini güvenli şekilde düzelt; diğer sistemleri koru.",
        ],
        "targets": ["BallShooter.SwapBalls"],
        "preserve": ["unrelated gameplay"],
        "criteria": ["null reference is fixed", "project compiles"],
    },
    {
        "id": "gameplay_parameter_change",
        "prompts": [
            "Spawn olan top sayısını 25'ten 35'e çıkar ve maksimum atış hakkını 55 yap.",
            "BallSpawner başlangıç top sayısı 35, BallShooter maxShots 55 olsun.",
            "Increase spawned balls to 35 and shooting allowance to 55; do not change ball speed.",
            "Yalnızca top adedini 35 ve atış hakkını 55 olarak güncelle, görsel üretme.",
        ],
        "targets": ["BallSpawner count", "BallShooter max shots"],
        "preserve": ["ball speed", "visual assets"],
        "criteria": ["spawn count is 35", "maximum shots is 55"],
    },
    {
        "id": "mobile_canvas_fit",
        "prompts": [
            "Mevcut Canvas tüm mobil ekranlarda taşmadan görünsün; yeni sahne oluşturma.",
            "UI'ı farklı telefon en-boy oranlarına güvenli alanla uyarla, mevcut tasarımı koru.",
            "Fix the existing Canvas for portrait mobile screens without rebuilding the menu.",
            "Canvas Scaler ve anchor ayarlarını düzenle; ekrandan taşan UI kalmasın.",
        ],
        "targets": ["existing Canvas", "mobile layouts"],
        "preserve": ["existing menu", "scene"],
        "criteria": ["UI fits supported aspect ratios", "existing menu is not rebuilt"],
    },
    {
        "id": "prefab_placement",
        "prompts": [
            "ButtonVFX prefabını ekranın tam ortasına yerleştir; yeniden üretme.",
            "Place the existing ButtonVFX prefab at screen center without generating a new asset.",
            "Mevcut efekti referansın merkezine instantiate et, prefabı değiştirme.",
            "Seçili prefabı sahnenin ortasına ekle; kopya görsel oluşturma.",
        ],
        "targets": ["existing ButtonVFX prefab", "screen center"],
        "preserve": ["prefab asset"],
        "criteria": ["existing prefab is instantiated at the requested location"],
    },
    {
        "id": "reference_to_3d",
        "asset_mode": "3d",
        "prompts": [
            "Ön, arka, sağ ve sol referanslardan gerçek bir 3D kurt modeli oluştur.",
            "Convert the supplied multi-view wolf references into a textured 3D model.",
            "Bu görseli 3D mesh'e çevir ve ayrı bir önizleme sahnesi oluştur.",
            "Referanstaki karakterin 3D modelini üret; 2D prefabı değiştirme.",
        ],
        "targets": ["reference character", "3D model"],
        "preserve": ["existing 2D prefab"],
        "criteria": ["a real 3D mesh is produced", "2D asset remains unchanged"],
    },
    {
        "id": "audio_assignment",
        "prompts": [
            "Top patlama efektine projedeki Boom.wav sesini bağla ve yalnızca bir kez çal.",
            "Assign the existing explosion AudioClip to the particle effect; loop must be off.",
            "Patlama prefabındaki AudioSource'a Assets/Audio/Boom.wav ata.",
            "Mevcut patlama nesnesi Boom sesini bir defa oynatsın; yeni ses üretme.",
        ],
        "targets": ["explosion effect", "existing Boom audio clip"],
        "preserve": ["audio asset"],
        "criteria": ["existing clip is assigned", "audio does not loop"],
    },
    {
        "id": "unity_question",
        "prompts": [
            "Unity'de Canvas Scaler neden farklı telefonlarda taşma yapar?",
            "Particle System neden pembe görünüyor, açıklar mısın?",
            "How should I diagnose a NullReferenceException in a Unity MonoBehaviour?",
            "URP ile Built-in material farkı nedir? Projede değişiklik yapma.",
        ],
        "targets": ["Unity explanation"],
        "preserve": ["project files"],
        "criteria": ["response is an explanation", "no project mutation is requested"],
    },
)

# Each English prompt is the semantic mirror of the Turkish/mixed seed at the
# same index in SCENARIOS.  A mirror stays in the same split_group as its source
# so an intent cannot leak into evaluation merely by changing language.
ENGLISH_MIRRORS = {
    "ui_recolour_only": (
        "Make only the existing Start and Settings buttons blue; do not change the background.",
        "Change only the Unity buttons to blue and leave every other UI element untouched.",
        "Make the existing menu buttons blue, but keep the background unchanged.",
        "Give the buttons a blue metal-plaque style; preserve the scene and background.",
    ),
    "reference_background_redesign": (
        "Regenerate the reference background with a Turkish mythology theme; preserve the wolf, remove baked text and fake buttons, and add no audio or 3D content.",
        "Edit the image with a Turkish mythology theme. Keep the wolf, remove embedded text and fake controls, and do not add 3D or audio.",
        "Redesign the background in the reference image without changing the wolf; remove baked text and button drawings and add no audio.",
        "Adapt the background art to a Gokturk theme but do not alter the wolf. Remove text from the image, keep real Unity buttons separate, and do not generate 3D content.",
    ),
    "looping_crystal_glow": (
        "Add a continuous soft blue glow to every blue crystal in the scene; do not apply it to MaviTop.",
        "Make all five or six crystals visible in the reference pulse blue forever; do not put the effect on ball objects.",
        "Make every blue crystal pulse blue continuously; exclude MaviTop and do not add smoke or fire.",
        "Make all crystals pulse with a breathing blue glow. Add no smoke, fire, or audio.",
    ),
    "button_one_shot_vfx": (
        "When the Start button is pressed, create a one-shot purple-electric ice storm at screen center; add no smoke or fire.",
        "On Start click, play a purple lightning and frost storm once. Do not use smoke, fire, or audio.",
        "On button click, play one purple-electric ice effect at the center; do not loop it or add audio.",
        "The Start button must trigger a purple ice storm only once. There must be no smoke or fire.",
    ),
    "remove_existing_effect": (
        "Remove the particle effect from MaviTop and do not create a replacement effect.",
        "Remove the ParticleSystem child from MaviTop and do not generate a replacement.",
        "Delete the glow effect from MaviTop and do not touch any other object.",
        "Disable only the existing VFX on the selected object; do not generate new content.",
    ),
    "code_null_repair": (
        "Fix the NullReferenceException in BallShooter.SwapBalls according to the project code.",
        "Fix the null reference at BallShooter.cs line 199 without changing unrelated gameplay.",
        "Repair the SwapBalls null error from the Unity Console and verify compilation.",
        "Safely fix the null access in the BallShooter script and preserve the other systems.",
    ),
    "gameplay_parameter_change": (
        "Increase the spawned ball count from 25 to 35 and set the maximum shot allowance to 55.",
        "Set the BallSpawner initial ball count to 35 and BallShooter maxShots to 55.",
        "Increase spawned balls to 35 and shooting allowance to 55; do not change ball speed.",
        "Update only the ball count to 35 and the shot allowance to 55; do not generate visuals.",
    ),
    "mobile_canvas_fit": (
        "Make the existing Canvas fit every mobile screen without overflow; do not create a new scene.",
        "Adapt the UI to different phone aspect ratios using safe areas while preserving the existing design.",
        "Fix the existing Canvas for portrait mobile screens without rebuilding the menu.",
        "Adjust Canvas Scaler and anchors so no UI extends beyond the screen.",
    ),
    "prefab_placement": (
        "Place the ButtonVFX prefab at the exact center of the screen; do not regenerate it.",
        "Place the existing ButtonVFX prefab at screen center without generating a new asset.",
        "Instantiate the existing effect at the center of the reference and do not modify the prefab.",
        "Add the selected prefab to the center of the scene; do not create a duplicate image.",
    ),
    "reference_to_3d": (
        "Create a real 3D wolf model from the front, back, right, and left references.",
        "Convert the supplied multi-view wolf references into a textured 3D model.",
        "Convert this image into a 3D mesh and create a separate preview scene.",
        "Generate a 3D model of the reference character without changing the 2D prefab.",
    ),
    "audio_assignment": (
        "Assign the project's Boom.wav sound to the ball explosion effect and play it only once.",
        "Assign the existing explosion AudioClip to the particle effect; loop must be off.",
        "Assign Assets/Audio/Boom.wav to the AudioSource on the explosion prefab.",
        "Make the existing explosion object play the Boom sound once; do not generate new audio.",
    ),
    "unity_question": (
        "Why does Unity Canvas Scaler overflow on different phones?",
        "Why does a Particle System appear pink in Unity? Please explain.",
        "How should I diagnose a NullReferenceException in a Unity MonoBehaviour?",
        "What is the difference between URP and Built-in materials? Do not modify the project.",
    ),
}

# A few legacy seeds were already English. These are their reviewed Turkish
# counterparts; they prevent an English seed from masquerading as Turkish in
# metadata and guarantee both languages in every split family.
TURKISH_OVERRIDES = {
    ("looping_crystal_glow", 2): "Tüm mavi kristaller sürekli mavi parlayıp sönsün; MaviTop'u hariç tut ve duman ya da ateş ekleme.",
    ("gameplay_parameter_change", 2): "Oluşturulan top sayısını 35'e, atış hakkını 55'e çıkar; top hızını değiştirme.",
    ("prefab_placement", 1): "Mevcut ButtonVFX prefabını yeni bir varlık üretmeden ekranın ortasına yerleştir.",
    ("remove_existing_effect", 1): "MaviTop altındaki ParticleSystem nesnesini kaldır ve yerine yenisini üretme.",
    ("audio_assignment", 1): "Mevcut patlama AudioClip'ini parçacık efektine ata; döngü kapalı olmalı.",
    ("code_null_repair", 1): "BallShooter.cs dosyasının 199. satırındaki null referansı ilgisiz oynanışı değiştirmeden düzelt.",
    ("reference_to_3d", 1): "Verilen çoklu kurt referanslarını dokulu bir 3D modele dönüştür.",
    ("unity_question", 2): "Unity MonoBehaviour içindeki NullReferenceException hatasını nasıl teşhis etmeliyim?",
    ("mobile_canvas_fit", 2): "Mevcut Canvas'ı menüyü yeniden kurmadan dikey mobil ekranlara uyarla.",
}

SCENARIO_CORE = {
    "ui_recolour_only": {
        "action": "modify", "domains": ["ui"], "scope": "bounded",
        "temporal": "unspecified", "reference_role": "none",
        "requires_visible_result": True, "requires_runtime_wiring": False,
    },
    "reference_background_redesign": {
        "action": "modify", "domains": ["image2d"], "scope": "bounded",
        "temporal": "unspecified", "reference_role": "style_or_target",
        "requires_visible_result": True, "requires_runtime_wiring": False,
    },
    "looping_crystal_glow": {
        "action": "create", "domains": ["scene", "vfx"], "scope": "all",
        "temporal": "loop", "reference_role": "none",
        "requires_visible_result": True, "requires_runtime_wiring": False,
    },
    "button_one_shot_vfx": {
        "action": "create", "domains": ["ui", "vfx"], "scope": "bounded",
        "temporal": "one_shot", "reference_role": "none",
        "requires_visible_result": True, "requires_runtime_wiring": True,
    },
    "remove_existing_effect": {
        "action": "remove", "domains": ["vfx"], "scope": "bounded",
        "temporal": "unspecified", "reference_role": "none",
        "requires_visible_result": True, "requires_runtime_wiring": False,
    },
    "code_null_repair": {
        "action": "repair", "domains": ["code"], "scope": "bounded",
        "temporal": "unspecified", "reference_role": "none",
        "requires_visible_result": False, "requires_runtime_wiring": False,
    },
    "gameplay_parameter_change": {
        "action": "modify", "domains": ["gameplay"], "scope": "bounded",
        "temporal": "unspecified", "reference_role": "none",
        "requires_visible_result": False, "requires_runtime_wiring": True,
    },
    "mobile_canvas_fit": {
        "action": "repair", "domains": ["ui"], "scope": "all",
        "temporal": "unspecified", "reference_role": "none",
        "requires_visible_result": True, "requires_runtime_wiring": False,
    },
    "prefab_placement": {
        "action": "create", "domains": ["scene", "vfx"], "scope": "bounded",
        "temporal": "unspecified", "reference_role": "none",
        "requires_visible_result": True, "requires_runtime_wiring": False,
    },
    "reference_to_3d": {
        "action": "create", "domains": ["image2d", "model3d", "scene"], "scope": "bounded",
        "temporal": "unspecified", "reference_role": "style_or_target",
        "requires_visible_result": True, "requires_runtime_wiring": False,
    },
    "audio_assignment": {
        "action": "modify", "domains": ["audio", "vfx"], "scope": "bounded",
        "temporal": "one_shot", "reference_role": "none",
        "requires_visible_result": False, "requires_runtime_wiring": True,
    },
    "unity_question": {
        "action": "query", "scope": "bounded", "temporal": "unspecified",
        "reference_role": "none", "requires_visible_result": False,
        "requires_runtime_wiring": False,
    },
}

# Prompt-level fields are reviewed per seed.  The deterministic resolver is a
# useful safety net at runtime, but substring heuristics must never become SFT
# truth (for example "verilen" previously produced the colour "red", and
# "do not loop" was previously mislabelled as excluding the whole VFX domain).
SCENARIO_SEED_FIELDS = {
    "ui_recolour_only": {i: {"requested_colors": ["blue"], "exclusions": []} for i in range(4)},
    "reference_background_redesign": {
        0: {"requested_colors": [], "exclusions": ["audio", "3d"]},
        1: {"requested_colors": [], "exclusions": ["3d", "audio"]},
        2: {"requested_colors": [], "exclusions": ["audio"]},
        3: {"requested_colors": [], "exclusions": ["3d"]},
    },
    "looping_crystal_glow": {
        0: {"requested_colors": ["blue"], "exclusions": []},
        1: {"requested_colors": ["blue"], "exclusions": []},
        2: {"requested_colors": ["blue"], "exclusions": ["smoke", "fire"]},
        3: {"requested_colors": ["blue"], "exclusions": ["smoke", "fire", "audio"]},
    },
    "button_one_shot_vfx": {
        0: {"requested_colors": ["purple"], "exclusions": ["smoke", "fire"]},
        1: {"requested_colors": ["purple"], "exclusions": ["smoke", "fire", "audio"]},
        2: {"requested_colors": ["purple"], "exclusions": ["loop", "audio"]},
        3: {"requested_colors": ["purple"], "exclusions": ["smoke", "fire"]},
    },
    "remove_existing_effect": {
        0: {"requested_colors": [], "exclusions": ["replacement"]},
        1: {"requested_colors": [], "exclusions": ["replacement"]},
        2: {"requested_colors": ["blue"], "exclusions": []},
        3: {"requested_colors": [], "exclusions": ["new_content"]},
    },
    "code_null_repair": {i: {"requested_colors": [], "exclusions": []} for i in range(4)},
    "gameplay_parameter_change": {
        0: {"requested_colors": [], "exclusions": []},
        1: {"requested_colors": [], "exclusions": []},
        2: {"requested_colors": [], "exclusions": []},
        3: {"requested_colors": [], "exclusions": ["image"]},
    },
    "mobile_canvas_fit": {
        0: {"requested_colors": [], "exclusions": ["scene"]},
        1: {"requested_colors": [], "exclusions": []},
        2: {"requested_colors": [], "exclusions": []},
        3: {"requested_colors": [], "exclusions": []},
    },
    "prefab_placement": {
        0: {"requested_colors": [], "exclusions": ["regeneration"]},
        1: {"requested_colors": [], "exclusions": ["generation"]},
        2: {"requested_colors": [], "exclusions": ["prefab_modification"]},
        3: {"requested_colors": [], "exclusions": ["image_generation"]},
    },
    "reference_to_3d": {i: {"requested_colors": [], "exclusions": []} for i in range(4)},
    "audio_assignment": {i: {"requested_colors": [], "exclusions": []} for i in range(4)},
    "unity_question": {i: {"requested_colors": [], "exclusions": []} for i in range(4)},
}


def normalise(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().casefold())


def contract_for(prompt: str, scenario: dict, seed_index: int) -> dict:
    contract = IntentContractResolver.resolve(
        prompt,
        has_reference=scenario["id"] in {"reference_background_redesign", "reference_to_3d"},
        asset_mode=scenario.get("asset_mode", "2d"),
    )
    contract.targets = list(scenario["targets"])
    contract.preserve = list(scenario["preserve"])
    contract.success_criteria = list(scenario["criteria"])
    for field, value in SCENARIO_CORE[scenario["id"]].items():
        setattr(contract, field, list(value) if isinstance(value, list) else value)
    for field, value in SCENARIO_SEED_FIELDS[scenario["id"]][seed_index].items():
        setattr(contract, field, list(value))
    contract.source = "curated-template"
    contract.confidence = 1.0
    return contract.to_dict()


def example(prompt: str, intent: dict, metadata: dict) -> dict:
    model_intent = {
        "action": intent["action"],
        "domains": intent["domains"],
        "colors": intent["requested_colors"],
        "exclusions": intent["exclusions"],
        "scope": intent["scope"],
        "temporal": intent["temporal"],
        "referenceRole": intent["reference_role"],
        "requiresVisibleResult": intent["requires_visible_result"],
        "requiresRuntimeWiring": intent["requires_runtime_wiring"],
        "targets": intent["targets"],
        "requestedChanges": intent["requested_changes"],
        "preserve": intent["preserve"],
        "successCriteria": intent["success_criteria"],
        "ambiguities": intent["ambiguities"],
        "confidence": intent["confidence"],
    }
    has_reference = intent["reference_role"] != "none"
    asset_mode = "3d" if "model3d" in intent["domains"] else "2d"
    runtime_prompt = PROMPT.format(
        prompt=prompt, has_reference=has_reference, asset_mode=asset_mode
    )
    return {
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": runtime_prompt},
            {"role": "assistant", "content": json.dumps(model_intent, ensure_ascii=False, sort_keys=True)},
        ],
        "metadata": {**metadata, "raw_prompt": prompt},
    }


def controlled_variants(prompt: str) -> list[str]:
    base = prompt.strip()
    english = bool(re.search(r"\b(the|and|with|without|create|add|make|fix|remove|how|why|should)\b", base.casefold()))
    if english:
        forms = (
            base, base.casefold(),
            "In my Unity project, " + base[0].lower() + base[1:],
            "Inspect the active scene and do this: " + base,
            "Use Control Center to do this: " + base,
            "Please " + base[0].lower() + base[1:],
            "Requested operation: " + base,
            base.rstrip(".?!") + "; do not go beyond this request.",
            base.rstrip(".?!") + ", please.", base.replace("; ", ", "),
        )
    else:
        forms = (
            base, base.casefold(),
            "Unity projemde " + base[0].lower() + base[1:],
            "Aktif sahneyi inceleyip şunu uygula: " + base,
            "Control Center üzerinden bunu yap: " + base,
            "Hocam, " + base[0].lower() + base[1:],
            "İstediğim işlem şu: " + base,
            base.rstrip(".?!") + "; bu isteğin dışına çıkma.",
            base.rstrip(".?!") + " lütfen.", base.replace("; ", ", "),
        )
    return list(dict.fromkeys(form for form in forms if form.strip()))


# Training-only contrast examples for intent families that are easy to confuse.
# They never reuse validation/test wording and therefore do not leak evaluation
# prompts into training.  The seed index selects the already reviewed contract.
HARD_TRAINING_CASES = (
    ("audio_assignment", 0, "Turkish", (
        "Boom.wav dosyasını mevcut patlama AudioSource bileşenine ata; bir defa çalsın.",
        "Yeni efekt üretmeden patlama ses bağlantısını yap ve döngüyü kapalı tut.",
        "Var olan Boom sesini top patlamasına bağla, yalnız tek oynatım kullan.",
    )),
    ("audio_assignment", 0, "English", (
        "Wire the existing Boom.wav clip to the explosion and play it once.",
        "Assign Boom.wav to the current explosion AudioSource without creating a visual.",
        "Use the existing explosion sound once with looping disabled.",
    )),
    ("prefab_placement", 0, "Turkish", (
        "Hazır ButtonVFX prefabını sahnede ekran merkezine instantiate et; asseti yeniden üretme.",
        "ButtonVFX mevcut prefabını merkeze yerleştir, yeni UI veya görsel oluşturma.",
        "Var olan efekt prefabını ekran ortasına koy ve prefab dosyasını koru.",
    )),
    ("prefab_placement", 0, "English", (
        "Instantiate the existing ButtonVFX effect prefab at screen center; do not regenerate it.",
        "Place the current ButtonVFX prefab in the scene center without making a UI screen.",
        "Use the existing VFX prefab at the requested center point and preserve the asset.",
    )),
    ("remove_existing_effect", 0, "Turkish", (
        "MaviTop altındaki mevcut VFX nesnesini kaldır; yerine başka efekt koyma.",
        "Top üzerindeki ParticleSystem'i sil, yeni içerik üretmeden MaviTop'u koru.",
        "Yalnız mevcut parçacık efektini devre dışı bırak ve replacement oluşturma.",
    )),
    ("remove_existing_effect", 0, "English", (
        "Remove the existing VFX from MaviTop without creating a replacement.",
        "Disable MaviTop's current ParticleSystem and preserve the ball itself.",
        "Delete only the attached particle effect; generate no substitute effect.",
    )),
    ("mobile_canvas_fit", 2, "Turkish", (
        "Mevcut Canvas bütün dikey telefon oranlarına sığsın; menüyü baştan üretme.",
        "Canvas düzenini tüm portre mobil ekranlara uyarla ve mevcut UI'ı koru.",
        "Yeni sahne kurmadan bütün mobil çözünürlüklerde taşmayı düzelt.",
    )),
    ("mobile_canvas_fit", 2, "English", (
        "Fit the existing Canvas across all portrait phone aspect ratios without rebuilding it.",
        "Repair the current UI layout for every supported mobile portrait screen.",
        "Keep the menu and make its Canvas fit all mobile resolutions.",
    )),
    ("looping_crystal_glow", 0, "Turkish", (
        "Bütün mavi kristaller sürekli yumuşakça parlasın; MaviTop korunacak hedeftir.",
        "Sahnedeki her kristale döngülü mavi glow ver ama MaviTop'a dokunma.",
        "Tüm kristaller sonsuz mavi pulse kullansın, efekt MaviTop'a uygulanmasın.",
    )),
    ("looping_crystal_glow", 0, "English", (
        "Give every blue crystal a continuous soft glow while preserving MaviTop unchanged.",
        "Loop a blue pulse on all crystals, but do not apply the effect to MaviTop.",
        "All crystals should glow blue forever; MaviTop is an excluded target, not an effect type.",
    )),
    ("button_one_shot_vfx", 2, "Turkish", (
        "Butona tıklanınca merkezde bir kez mor buz elektriği oynat; loop ve audio ekleme.",
        "Mevcut düğme tek seferlik mor frost VFX tetiklesin, ses kullanma.",
        "Click olayı bir defa mor elektrikli buz efekti çalıştırsın; döngü kapalı olsun.",
    )),
    ("button_one_shot_vfx", 2, "English", (
        "On click, trigger one purple frost-electric VFX at center with no loop or audio.",
        "The existing button must play the purple ice effect once and add no sound.",
        "Wire a one-shot purple electric frost effect to the button; looping and audio are excluded.",
    )),
    ("reference_background_redesign", 2, "Turkish", (
        "Referans arka planını yeniden tasarla; kurdu koru, gömülü yazı ve sahte düğmeleri kaldır, ses ekleme.",
        "Background sanatını değiştirirken wolf aynı kalsın; baked text ve çizilmiş butonları temizle.",
        "Görselin arka planını düzenle, karaktere dokunma ve resimdeki sahte UI'ı kaldır.",
    )),
    ("reference_background_redesign", 2, "English", (
        "Redesign the referenced background, preserve the wolf, remove baked UI, and add no audio.",
        "Edit only the background art while keeping the wolf and removing embedded button drawings.",
        "Change the reference background; baked text is a removal target, not an exclusion.",
    )),
    ("ui_recolour_only", 0, "Turkish", (
        "Mevcut Başlat ve Ayarlar düğmelerinin rengini mavi yap, background değişmeden kalsın.",
        "Sadece var olan iki Unity butonunu maviye boya ve diğer UI öğelerini koru.",
        "Start ile Settings butonlarını mavi yap; bu sınırlı düzenlemede arka plana dokunma.",
    )),
    ("ui_recolour_only", 0, "English", (
        "Recolour the existing Start and Settings buttons blue and leave the background unchanged.",
        "This bounded edit changes the two Unity buttons to blue, preserving all other UI.",
        "Make the current Start and Settings controls blue without altering the background.",
    )),
    # English-heavy corrections from the v4 Ollama pilot. These deliberately
    # teach object preservation, reference roles and exact Unity domains
    # without copying held-out evaluation prompts verbatim.
    ("looping_crystal_glow", 0, "English", (
        "Apply a continuously looping blue glow to each crystal while leaving MaviTop untouched.",
        "Every blue crystal should pulse forever; MaviTop is an object to preserve, not an excluded VFX type.",
        "Add the blue loop to all crystal objects and explicitly skip MaviTop.",
        "Keep MaviTop unchanged while every scene crystal receives the continuous blue pulse.",
    )),
    ("mobile_canvas_fit", 2, "English", (
        "Adapt the existing Canvas for all portrait mobile displays and preserve the current menu.",
        "Make the current menu Canvas fit every supported portrait phone without rebuilding it.",
        "Repair Canvas scaling across all mobile portrait aspect ratios; keep the menu hierarchy.",
        "Use Canvas Scaler and anchors so the existing UI fits all portrait phones.",
    )),
    ("prefab_placement", 0, "English", (
        "Place the existing ButtonVFX prefab at screen center; regeneration is forbidden.",
        "Instantiate ButtonVFX in the scene center and preserve the prefab asset unchanged.",
        "Use the already-created ButtonVFX at the exact screen center, with no new generation.",
        "This is scene placement of an existing VFX prefab, not image or UI generation.",
    )),
    ("reference_to_3d", 2, "English", (
        "Use the supplied image as the target for a real 3D mesh and a separate preview scene.",
        "Convert the reference character into 3D while preserving the existing 2D prefab.",
        "The supplied visual is a style-and-target reference for a new mesh; leave 2D assets unchanged.",
        "Generate a real 3D model from this reference and show it in its own preview scene.",
    )),
    ("reference_to_3d", 2, "Turkish", (
        "Verilen görseli gerçek bir 3D mesh hedefi olarak kullan ve ayrı önizleme sahnesinde göster.",
        "Referans karakteri 3D modele dönüştürürken mevcut 2D prefabı koru.",
        "Bu görsel 3D model için stil ve hedef referansıdır; 2D varlıkları değiştirme.",
        "Referanstan gerçek 3D model üret ve kendine ait önizleme sahnesi oluştur.",
    )),
    ("unity_question", 2, "English", (
        "Explain how to investigate a Unity MonoBehaviour NullReferenceException without modifying project files.",
        "How do I diagnose a null reference in a MonoBehaviour? This is a Unity code question only.",
        "Give a Unity debugging explanation for NullReferenceException and make no project changes.",
        "Why does a MonoBehaviour throw NullReferenceException, and how should I trace it safely?",
    )),
    ("unity_question", 2, "Turkish", (
        "Proje dosyalarını değiştirmeden Unity MonoBehaviour NullReferenceException nasıl araştırılır, açıkla.",
        "MonoBehaviour içindeki null referansı nasıl teşhis ederim? Yalnızca Unity kod sorusudur.",
        "NullReferenceException için Unity hata ayıklama açıklaması ver ve projeyi değiştirme.",
        "MonoBehaviour neden NullReferenceException verir ve güvenli biçimde nasıl izlenir?",
    )),
    ("reference_background_redesign", 2, "English", (
        "Use the supplied image as an edit reference: redesign only its background and preserve the wolf.",
        "Edit the reference background, remove embedded text and drawn buttons, and do not add audio.",
        "The wolf is immutable; change the background art and erase baked UI from the supplied image.",
        "Produce revised background art from the reference while keeping the character unchanged.",
    )),
)


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def build_gold() -> dict[str, list[dict]]:
    # Split by seed family, never by the generated surface form. Controlled
    # variants of one seed therefore cannot leak across train/evaluation while
    # every intent class remains represented in every split.
    splits = {"train": [], "validation": [], "test": []}
    seen = {"train": set(), "validation": set(), "test": set()}
    for scenario_index, scenario in enumerate(SCENARIOS):
        for seed_index, seed_prompt in enumerate(scenario["prompts"]):
            test_seed = 0 if scenario_index % 2 == 0 else 2
            split = "test" if seed_index == test_seed else ("validation" if seed_index == 1 else "train")
            mirror = ENGLISH_MIRRORS[scenario["id"]][seed_index]
            # The bilingual pair has one reviewed semantic label. Never run the
            # English surface form through a second labeller: that would teach
            # the model different actions merely because the language changed.
            shared_intent = contract_for(seed_prompt, scenario, seed_index)
            turkish_prompt = TURKISH_OVERRIDES.get((scenario["id"], seed_index), seed_prompt)
            for language, source_prompt in (("Turkish", turkish_prompt), ("English", mirror)):
                for prompt in controlled_variants(source_prompt):
                    key = normalise(prompt)
                    if key in seen[split]:
                        continue
                    seen[split].add(key)
                    splits[split].append(example(prompt, shared_intent, {
                        "quality": "gold_controlled_bilingual",
                        "language": language,
                        "scenario_id": scenario["id"],
                        "seed_index": seed_index,
                        "license": "project-authored",
                        "split_group": f"{scenario['id']}:{seed_index}",
                    }))
    scenarios_by_id = {scenario["id"]: scenario for scenario in SCENARIOS}
    for scenario_id, seed_index, language, prompts in HARD_TRAINING_CASES:
        scenario = scenarios_by_id[scenario_id]
        intent = contract_for(scenario["prompts"][seed_index], scenario, seed_index)
        for prompt in prompts:
            key = normalise(prompt)
            if key in seen["train"]:
                continue
            seen["train"].add(key)
            splits["train"].append(example(prompt, intent, {
                "quality": "gold_hard_contrast",
                "language": language,
                "scenario_id": scenario_id,
                "seed_index": seed_index,
                "license": "project-authored",
                "split_group": f"hard:{scenario_id}",
            }))
    return splits


def build_silver() -> list[dict]:
    path = Path("Data/critique_events.jsonl")
    if not path.exists():
        return []
    unique: dict[str, dict] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            prompt = str(row.get("prompt", "")).strip()
            if not prompt or any(marker in prompt for marker in ("Ã", "Ä", "Å", "Â")):
                continue
            key = normalise(prompt)
            contract = IntentContractResolver.resolve(prompt).to_dict()
            contract["source"] = "deterministic-silver"
            contract["confidence"] = 0.65
            unique[key] = example(prompt, contract, {
                "quality": "silver_requires_review",
                "source": "Data/critique_events.jsonl",
                "warning_codes": [item.get("code", "") for item in row.get("warnings", [])],
            })
    return list(unique.values())


def build_review_queue(limit: int = 500) -> list[dict]:
    source = ROOT / "candidates" / "unity_domain_candidates.jsonl"
    if not source.exists():
        return []
    rows = []
    with source.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            intent = IntentContractResolver.resolve(row["instruction"]).to_dict()
            intent["source"] = "automatic-review-candidate"
            intent["confidence"] = 0.4
            rows.append(example(row["instruction"], intent, {
                **row["metadata"], "quality": "external_requires_review",
            }))
            if len(rows) >= limit:
                break
    return rows


def main() -> None:
    random.seed(42)
    output = ROOT / "sft"
    splits = build_gold()
    for name, rows in splits.items():
        random.shuffle(rows)
        write_jsonl(output / f"gold_{name}.jsonl", rows)
    silver = build_silver()
    review = build_review_queue()
    write_jsonl(output / "silver_review.jsonl", silver)
    write_jsonl(output / "external_review_queue.jsonl", review)

    split_groups = {
        split: {row["metadata"]["split_group"] for row in rows}
        for split, rows in splits.items()
    }
    assert not (split_groups["train"] & split_groups["validation"])
    assert not (split_groups["train"] & split_groups["test"])
    assert not (split_groups["validation"] & split_groups["test"])
    manifest = {
        "schema": "ai-engineer.intent-sft/v1",
        "counts": {**{f"gold_{k}": len(v) for k, v in splits.items()}, "silver": len(silver), "external_review": len(review)},
        "split_policy": "seed-family-grouped; no controlled paraphrase family crosses splits",
        "training_policy": "Only gold_*.jsonl is immediately eligible. Silver and external rows require review.",
        "fingerprint": hashlib.sha256(json.dumps({
            "system": SYSTEM,
            "scenarios": SCENARIOS,
            "english_mirrors": ENGLISH_MIRRORS,
            "scenario_core": SCENARIO_CORE,
            "scenario_seed_fields": SCENARIO_SEED_FIELDS,
            "hard_training_cases": HARD_TRAINING_CASES,
            "turkish_overrides": sorted(
                (scenario_id, seed_index, prompt)
                for (scenario_id, seed_index), prompt in TURKISH_OVERRIDES.items()
            ),
            "split_policy": "seed-family-grouped-bilingual-v2",
        }, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest(),
    }
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False))


if __name__ == "__main__":
    main()
