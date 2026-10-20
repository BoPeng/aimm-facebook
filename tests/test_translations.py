"""Facebook's page labels in other languages: the [translation.*] sections it owns."""

from pathlib import Path

import pytest
from ai_marketplace_monitor.config import Config

from aimm_facebook import FacebookMarketplaceConfig, Translator
from aimm_facebook.translation import select_translation

BASE = """
[marketplace.facebook]
search_city = "houston"

[user]

[item.bike]
search_phrases = "bike"
"""


def _load(tmp_path: Path, text: str = "", marketplace: str = "") -> Config:
    path = tmp_path / "config.toml"
    path.write_text(
        BASE.replace("[marketplace.facebook]\n", f"[marketplace.facebook]\n{marketplace}") + text
    )
    return Config([path])


def _translator(config: Config) -> Translator:
    section = config.marketplace["facebook"]
    assert isinstance(section, FacebookMarketplaceConfig)
    return section.translator()


@pytest.mark.parametrize(
    ("language", "vehicle", "seller"),
    [
        ("es", "Información sobre este vehículo", "Descripción del vendedor"),
        ("zh", "车辆信息", "卖家描述"),
        ("sv", "Om detta fordon", "Säljarens beskrivning"),
    ],
)
def test_bundled_vehicle_headings(
    tmp_path: Path, language: str, vehicle: str, seller: str
) -> None:
    translator = _translator(_load(tmp_path, marketplace=f'language = "{language}"\n'))
    assert translator("About this vehicle") == vehicle
    assert translator("Seller's description") == seller


def test_without_a_language_the_labels_are_english(tmp_path: Path) -> None:
    translator = _translator(_load(tmp_path))
    assert translator("Condition") == "Condition" and translator.locale is None


def test_the_translations_are_kept_for_the_plugin(tmp_path: Path) -> None:
    config = _load(tmp_path)
    assert {"es", "zh", "sv"} <= set(config.owned["translation"])
    section = config.marketplace["facebook"]
    assert isinstance(section, FacebookMarketplaceConfig)
    assert section.translations is not None and "es" in section.translations


def test_enabled_is_a_setting_not_a_word(tmp_path: Path) -> None:
    config = _load(
        tmp_path,
        '[translation.de]\nenabled = true\nlocale = "German"\nCondition = "Zustand"\n',
        'language = "de"\n',
    )
    translator = _translator(config)
    assert translator("Condition") == "Zustand"
    assert translator.dictionary == {"Condition": "Zustand"}
    assert translator.locale == "German"


def test_the_users_labels_win_over_the_built_in_ones(tmp_path: Path) -> None:
    config = _load(tmp_path, '[translation.es]\nCondition = "Condición"\n', 'language = "es"\n')
    translator = _translator(config)
    assert translator("Condition") == "Condición"
    assert translator("Description") == "Descripción"  # the built-in one
    assert translator.locale == "Spanish"


def test_disabled_translation_is_dropped(tmp_path: Path) -> None:
    config = _load(
        tmp_path, '[translation.de]\nenabled = false\nlocale = "German"\nCondition = "Zustand"\n'
    )
    translations = config.marketplace["facebook"].translations  # type: ignore[attr-defined]
    assert "de" not in translations
    assert "es" in translations  # bundled translations still load


def test_marketplace_language_needs_an_enabled_translation(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Translation for language de is not supported"):
        _load(
            tmp_path,
            '[translation.de]\nenabled = false\nlocale = "German"\nCondition = "Zustand"\n',
            'language = "de"\n',
        )


def test_missing_locale_keeps_its_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="must contain a locale"):
        _load(tmp_path, '[translation.de]\nCondition = "Zustand"\n')


def test_non_string_translation_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="translations must be strings"):
        _load(tmp_path, '[translation.de]\nlocale = "German"\nCondition = 3\n')


def test_a_language_takes_the_translation_of_its_family() -> None:
    tables = {"es": {"locale": "Spanish"}, "pt_BR": {"locale": "Portuguese"}}
    assert select_translation("es", tables) == ("es", tables["es"])
    assert select_translation("es_MX", tables) == ("es", tables["es"])
    assert select_translation("pt", tables) == ("pt_BR", tables["pt_BR"])
    assert select_translation("pt_PT", tables) == ("pt_BR", tables["pt_BR"])
    assert select_translation("de", tables) is None
