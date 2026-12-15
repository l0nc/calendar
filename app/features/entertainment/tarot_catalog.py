import json
from pathlib import Path


_IMAGE_ROOT = "/static/images/tarot"
_SOURCE = Path(__file__).with_name("tarot_cards.json")
_SUITS = {"w": "Жезлы", "c": "Кубки", "s": "Мечи", "p": "Пентакли"}
_ELEMENTS = {"w": "Огонь", "c": "Вода", "s": "Воздух", "p": "Земля"}
_ARCANA = {"m": "major", "w": "minor", "c": "minor", "s": "minor", "p": "minor"}

with _SOURCE.open(encoding="utf-8") as source_file:
    _raw_cards = json.load(source_file)

TAROT_CARDS = tuple(
    {
        **card,
        "filename": f"{card['id']}.webp",
        "image_url": f"{_IMAGE_ROOT}/{card['id']}.webp",
        "arcana": _ARCANA[card["id"][0]],
        "arcana_label": "Старший аркан" if card["id"].startswith("m") else "Младший аркан",
        "number": int(card["id"][1:]),
        "suit": _SUITS.get(card["id"][0]),
        "element": _ELEMENTS.get(card["id"][0]),
    }
    for card in _raw_cards
)

_CARD_BY_ID = {card["id"]: card for card in TAROT_CARDS}
_LEGACY_KEYS = {
    "fool": "m00",
    "magician": "m01",
    "priestess": "m02",
    "empress": "m03",
    "emperor": "m04",
    "hierophant": "m05",
    "lovers": "m06",
    "chariot": "m07",
    "justice": "m08",
    "hermit": "m09",
    "wheel": "m10",
    "strength": "m11",
    "hanged": "m12",
    "death": "m13",
    "temperance": "m14",
    "devil": "m15",
    "tower": "m16",
    "star": "m17",
    "moon": "m18",
    "sun": "m19",
    "judgement": "m20",
    "world": "m21",
}


def get_tarot_card(card_key: str) -> dict | None:
    canonical_key = _LEGACY_KEYS.get(card_key, card_key)
    return _CARD_BY_ID.get(canonical_key)
