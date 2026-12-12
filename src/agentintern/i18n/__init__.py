from __future__ import annotations

from . import en, zh_tw

DEFAULT = "en"
CATALOGS: dict[str, dict[str, str]] = {"en": en.MESSAGES, "zh-TW": zh_tw.MESSAGES}
NAMES = {"en": "English", "zh-TW": "Traditional Chinese (zh-TW)"}
LANGUAGES = tuple(CATALOGS)


def normalize(language: str | None) -> str:
    if not language:
        return DEFAULT
    wanted = language.strip().replace("_", "-").lower()
    for code in CATALOGS:
        if code.lower() == wanted:
            return code
    raise ValueError(f"unsupported language: {language} (available: {', '.join(LANGUAGES)})")


def t(language: str, key: str, **params: object) -> str:
    return CATALOGS[language].get(key, CATALOGS[DEFAULT][key]).format(**params)
