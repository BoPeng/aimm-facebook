"""Facebook's page labels in other languages: the ``[translation.*]`` sections.

aimm reads Facebook's pages by their labels ("Condition", "Description", ...), which Facebook
shows in the language of the account. A ``[translation.<language>]`` section gives each label
in that language, with a ``locale`` naming the language::

    [translation.es]
    locale = "Spanish"
    "Condition" = "Estado"

A marketplace section whose ``language`` names one (``language = "es"``) reads its pages with
it. aimm-facebook owns these sections (``FacebookMarketplace.owned_sections``) and ships a few
(``system_config.toml``); the user's win over them, label by label.
"""

from typing import Any, Dict, Mapping, Tuple

# the owned top-level table
SECTION = "translation"
# keys of a [translation.*] section that are settings, not labels
SETTINGS: Tuple[str, ...] = ("request", "enabled", "locale")


class Translator:
    """A label in the language of the pages: the label itself without a translation."""

    def __init__(
        self: "Translator", locale: str | None = None, dictionary: Mapping[str, str] | None = None
    ) -> None:
        self.locale = locale
        self._dictionary: Dict[str, str] = dict(dictionary or {})

    def __call__(self: "Translator", word: str) -> str:
        return self._dictionary.get(word, word)

    @property
    def dictionary(self: "Translator") -> Dict[str, str]:
        return dict(self._dictionary)


def check_translations(value: Any) -> None:
    """Check the [translation.*] tables; raise ValueError if one is wrong."""
    if not isinstance(value, dict):
        raise ValueError("[translation] must hold [translation.<language>] sections.")
    for name, section in value.items():
        if not isinstance(section, dict):
            raise ValueError(f"translation.{name} must be a section of labels (a table).")
        if not isinstance(section.get("locale"), str):
            raise ValueError(f"Translation section {name} must contain a locale.")
        enabled = section.get("enabled")
        if enabled is not None and not isinstance(enabled, bool):
            raise ValueError(f"Translation section {name} enabled must be true or false.")
        if not all(isinstance(v, str) for k, v in section.items() if k not in SETTINGS):
            raise ValueError(f"Translation section {name} translations must be strings.")


def enabled_translations(value: Any) -> Dict[str, Dict[str, str]]:
    """The enabled [translation.*] tables by language, with their locale and labels."""
    if not isinstance(value, dict):
        return {}
    return {
        name: {k: v for k, v in section.items() if k not in ("request", "enabled")}
        for name, section in value.items()
        if isinstance(section, dict) and section.get("enabled") is not False
    }


def select_translation(
    language: str, translations: Mapping[str, Mapping[str, str]]
) -> Tuple[str, Mapping[str, str]] | None:
    """The translation of a language: its own, else one of its family; None if none.

    ``es_MX`` takes ``es_MX``, else ``es``, else another ``es_*``; ``es`` takes ``es``, else
    an ``es_*``.
    """
    if language in translations:
        return language, translations[language]
    family = language.split("_")[0]
    if family in translations:
        return family, translations[family]
    for name, table in translations.items():
        if name.startswith(family + "_"):
            return name, table
    return None


def translator_of(table: Mapping[str, str]) -> Translator:
    """The translator of one [translation.*] table (its locale and labels)."""
    return Translator(
        locale=table.get("locale"),
        dictionary={k: v for k, v in table.items() if k not in SETTINGS},
    )
