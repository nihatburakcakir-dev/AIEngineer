from pathlib import Path
import logging

logger = logging.getLogger(__name__)

def _dbg(*args, **kwargs):
    try:
        logger.info(" ".join(str(a) for a in args))
    except Exception:
        pass
    print(*args, **kwargs)

# Unity dokümanlarının bulunduğu klasör
DOCS_PATH = Path(r"C:\AIEngineer\Documents\Unity\UnityDocumentation")

# HTML uzantıları
HTML_EXTENSIONS = {".html", ".htm"}

html_files = []

for file in DOCS_PATH.rglob("*"):
    if file.suffix.lower() in HTML_EXTENSIONS:
        html_files.append(file)

_dbg("=" * 50)
_dbg("Unity Documentation Scanner")
_dbg("=" * 50)

_dbg(f"Toplam HTML dosyası : {len(html_files)}")

_dbg("\nİlk 20 dosya:\n")

for file in html_files[:20]:
    _dbg(file.relative_to(DOCS_PATH))