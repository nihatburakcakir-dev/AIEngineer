import re
from pathlib import Path

from Source.Indexer.parser import UnityDocumentParser

DOCS_ROOT = Path(
    r"C:\AIEngineer\Documents\Unity\UnityDocumentation\Documentation\en"
)

HTML_EXTENSIONS = {".html", ".htm"}

TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{2,}")

# Retrieval vocabulary only: these terms do not decide an action or generate a
# plan. They let Turkish requests find the English offline Unity Manual archive
# without spending a second LLM call merely to translate search keywords.
TURKISH_UNITY_TERMS = {
    "buton": "button selectable onclick ui",
    "dugme": "button selectable onclick ui",
    "ekran": "screen canvas recttransform",
    "sigdir": "canvas scaler scale screen size recttransform",
    "sahne": "scene scenemanager loadscene",
    "gorsel": "image sprite texture",
    "resim": "image sprite texture",
    "efekt": "particle system visual effect",
    "parcacik": "particle system",
    "animasyon": "animation animator",
    "ses": "audio audiosource audioclip",
    "fizik": "physics rigidbody collider",
    "yatay": "landscape screen orientation",
    "dikey": "portrait screen orientation",
    "mobil": "mobile safe area canvas scaler",
    "dokunmatik": "touch input system",
}

UNITY_TASK_RECIPES = {
    "responsive_ui": {
        "keywords": {"mobil", "mobile", "canvas", "ekran", "responsive", "safe area", "tasmasin"},
        "documentation_query": "CanvasScaler RectTransform anchors Screen.safeArea",
        "operations": ["set_property"],
        "rules": [
            "Modify the existing Canvas and RectTransforms; do not create a replacement application or scene.",
            "Use CanvasScaler ScaleWithScreenSize with the requested reference resolution and MatchWidthOrHeight.",
            "Preserve anchors and offsets unless the request explicitly asks for a layout redesign.",
            "Use Screen.safeArea through one focused runtime component only when notches/cutouts must be handled.",
        ],
    },
    "runtime_button": {
        "keywords": {"buton", "button", "onclick", "tiklandiginda", "basildiginda"},
        "documentation_query": "Button.onClick UnityEvent AddListener",
        "operations": ["write_text", "add_component", "set_property"],
        "rules": [
            "Attach one concise runtime adapter to a real scene GameObject.",
            "Bind the real Button.onClick event; a prefab or animation asset alone is not executable wiring.",
            "Keep one-shot and loop semantics exactly as requested.",
        ],
    },
    "particle_vfx": {
        "keywords": {"efekt", "vfx", "particle", "parcacik", "patlama", "yildirim", "ruzgar", "duman", "ates"},
        "documentation_query": "ParticleSystem MainModule EmissionModule ShapeModule renderer material",
        "operations": ["create_effect", "create_prefab", "instantiate_prefab"],
        "rules": [
            "Use the active render pipeline and a compatible particle material; pink output is a validation failure.",
            "Stop and clear a playing ParticleSystem before changing duration or structural modules.",
            "All VelocityOverLifetime axis curves must use compatible curve modes.",
            "Respect exclusions literally; never add smoke, fire, audio or unrelated particles when excluded.",
        ],
    },
    "audio": {
        "keywords": {"ses", "audio", "sound", "muzik", "music"},
        "documentation_query": "AudioSource PlayOneShot AudioClip",
        "operations": ["assign_audio"],
        "rules": [
            "Use an AudioClip path that exists in project context; never invent an asset path.",
            "Bind AudioSource to a real scene target and preserve loop, playOnAwake, volume and spatialBlend.",
        ],
    },
    "physics": {
        "keywords": {"fizik", "physics", "rigidbody", "collider", "carpis", "hiz", "force"},
        "documentation_query": "Rigidbody Collider FixedUpdate collision",
        "operations": ["replace_text", "set_property"],
        "rules": [
            "Use Rigidbody APIs from FixedUpdate for dynamic motion.",
            "Inspect existing colliders, layers, triggers and project scripts before changing physics behavior.",
            "For code edits use an exact supplied search block; otherwise create a focused adapter instead of guessing.",
        ],
    },
    "animation": {
        "keywords": {"animasyon", "animation", "animator", "rig", "hareket"},
        "documentation_query": "Animator AnimationClip RuntimeAnimatorController",
        "operations": ["create_animation_clip", "create_animator_controller", "assign_animation"],
        "rules": [
            "Create and wire the clip/controller; an unassigned animation asset is incomplete.",
            "Use real scene or prefab targets and preserve requested loop and trigger behavior.",
        ],
    },
    "scene_edit": {
        "keywords": {"sahne", "scene", "gameobject", "nesne", "component", "bilesen", "prefab"},
        "documentation_query": "GameObject component prefab scene AssetDatabase",
        "operations": ["create_game_object", "add_component", "set_property", "instantiate_prefab", "save_scene"],
        "rules": [
            "Scene targetPath is a Hierarchy path, never an Assets path or scene file path.",
            "Prefab and material assets are modified through their dedicated operations, not scene-object operations.",
            "Save the existing scene after scene mutations; do not create a new scene unless explicitly requested.",
        ],
    },
}


class DocumentKnowledge:
    """
    Gercek Unity Manual / ScriptReference HTML sayfalarini
    (Documents/Unity/UnityDocumentation/Documentation/en altinda)
    tarayip, kullanici isteklerine gore ilgili dokuman icerigini
    (baslik, paragraf, kod bloklari) dondurur.
    """

    def __init__(self, docs_root=DOCS_ROOT):

        self.docs_root = Path(docs_root)

        self.parser = UnityDocumentParser()

        self._index = None

    def _build_index(self):

        index = []

        if not self.docs_root.exists():
            return index

        for file in self.docs_root.rglob("*"):

            if not file.is_file():
                continue

            if file.suffix.lower() not in HTML_EXTENSIONS:
                continue

            try:
                section = file.relative_to(self.docs_root).parts[0]
            except Exception:
                section = ""

            index.append({
                "name": file.stem,
                "path": file,
                "section": section
            })

        return index

    def _ensure_index(self):

        if self._index is None:
            self._index = self._build_index()

        return self._index

    def index_size(self):

        return len(self._ensure_index())

    def search(self, text, limit=3):

        index = self._ensure_index()

        normalized = self._normalize_search_text(text)
        tokens = set(t.lower() for t in TOKEN_RE.findall(normalized))
        for token in tuple(tokens):
            for turkish_term, unity_terms in TURKISH_UNITY_TERMS.items():
                # Turkish case suffixes commonly attach to the noun (butonu,
                # ekrana, sahneyi). Prefix matching keeps retrieval linguistic,
                # while never selecting or authorising a Unity operation.
                if token.startswith(turkish_term):
                    tokens.update(unity_terms.split())

        if not tokens:
            return []

        scored = []

        for entry in index:

            name_lower = entry["name"].lower()

            score = 0

            for t in tokens:

                if name_lower == t:
                    score += 100

                elif (
                    name_lower.startswith(t + ".")
                    or name_lower.startswith(t + "-")
                ):
                    score += 40

                elif t in name_lower:
                    score += 5

            if score > 0:
                scored.append((score, entry))

        scored.sort(key=lambda x: -x[0])

        seen = set()

        results = []

        for score, entry in scored:

            key = (
                entry["name"]
                .split(".")[0]
                .split("-")[0]
                .lower()
            )

            if key in seen:
                continue

            seen.add(key)

            results.append(entry)

            if len(results) >= limit:
                break

        return results

    @staticmethod
    def _normalize_search_text(text):
        table = str.maketrans({
            "ı": "i", "İ": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g",
            "ü": "u", "Ü": "u", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c",
        })
        return str(text).translate(table).lower()

    def get_document(self, text, limit=3, max_paragraphs=8, max_code_blocks=4):

        results = []

        for entry in self.search(text, limit=limit):

            try:
                data = self.parser.parse(entry["path"])
            except Exception:
                continue

            results.append({

                "title": data["title"],

                "section": entry["section"],

                "path": str(entry["path"]),

                "paragraphs": data["paragraphs"][:max_paragraphs],

                "code_blocks": data["code_blocks"][:max_code_blocks]

            })

        return results

    def task_guidance(self, text, max_recipes=4):
        """Return compact operation contracts backed by the offline Unity docs."""
        normalized = self._normalize_search_text(text)
        tokens = set(TOKEN_RE.findall(normalized))
        matches = []
        for name, recipe in UNITY_TASK_RECIPES.items():
            score = 0
            for keyword in recipe["keywords"]:
                normalized_keyword = self._normalize_search_text(keyword)
                if " " in normalized_keyword:
                    score += 4 if normalized_keyword in normalized else 0
                elif any(token.startswith(normalized_keyword) or normalized_keyword.startswith(token) for token in tokens):
                    score += 2
            if score <= 0:
                continue
            docs = self.search(recipe["documentation_query"], limit=2)
            matches.append({
                "task": name,
                "score": score,
                "recommended_operations": list(recipe["operations"]),
                "rules": list(recipe["rules"]),
                "documentation_sources": [
                    {"name": item["name"], "section": item["section"], "path": str(item["path"])}
                    for item in docs
                ],
            })
        matches.sort(key=lambda item: (-item["score"], item["task"]))
        return matches[:max_recipes]
