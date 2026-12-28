from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
GUIDES_TEXT_DIR = BASE_DIR / "data" / "guides"
GUIDES_PDF_DIR = BASE_DIR / "data" / "docs"

CROPS = {
    "cucumbers": {
        "name": "Огурцы",
        "emoji": "🥒",
        "text_file": "cucumbers.txt",
        "pdf_file": "Методичка по огурцам от А до Я.pdf",
    },
    "tomatoes": {
        "name": "Томаты",
        "emoji": "🍅",
        "text_file": "tomatoes.txt",
        "pdf_file": "Методичка по томатам от А до Я.pdf",
    },
    "peppers": {
        "name": "Перцы",
        "emoji": "🌶",
        "text_file": "peppers.txt",
        "pdf_file": "Методичка по перцам от А до Я.pdf",
    },
}

_guides_cache: dict[str, str] = {}


def load_guide_text(crop: str) -> str:
    if crop not in _guides_cache:
        info = CROPS[crop]
        path = GUIDES_TEXT_DIR / info["text_file"]
        _guides_cache[crop] = path.read_text(encoding="utf-8") if path.exists() else ""
    return _guides_cache[crop]


def get_all_guides_prompt_block() -> str:
    blocks = []
    for crop, info in CROPS.items():
        text = load_guide_text(crop)
        blocks.append(f"=== МЕТОДИЧКА: {info['name'].upper()} (ключ: {crop}) ===\n{text}")
    return "\n\n".join(blocks)


def get_pdf_path(crop: str) -> Path:
    return GUIDES_PDF_DIR / CROPS[crop]["pdf_file"]
