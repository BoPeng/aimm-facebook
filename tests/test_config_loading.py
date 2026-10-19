"""Facebook's built-in sections and the first-run config with Facebook installed."""

from pathlib import Path

import pytest
from ai_marketplace_monitor.config import Config, load_config_dicts
from ai_marketplace_monitor.email_notify import EmailNotificationConfig
from ai_marketplace_monitor.unitysvc_notify import UnitySVCNotificationConfig


def test_load_config_dicts_merges_user_files(tmp_path: Path) -> None:
    first = tmp_path / "a.toml"
    first.write_text(
        '[marketplace.facebook]\nsearch_city = "houston"\n[user.u]\npushbullet_token = "x"\n'
    )
    second = tmp_path / "b.toml"
    second.write_text('[item.bike]\nsearch_phrases = "bike"\n')
    system, user = load_config_dicts([first, second])
    assert "region" in system
    # the user's pushbullet_token is migrated into a [notification.*] section
    assert set(user) == {"marketplace", "user", "notification", "item"}
    assert "bike" in Config.from_dicts(system, user).item


def test_default_template_is_a_working_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first-run config works once the environment variables are set (as in Docker)."""
    import logging
    from unittest.mock import MagicMock

    from ai_marketplace_monitor.commands.common import DEFAULT_CONFIG_TEMPLATE

    monkeypatch.setenv("FACEBOOK_USERNAME", "me@example.com")
    monkeypatch.setenv("FACEBOOK_PASSWORD", "secret")
    monkeypatch.setenv("UNITYSVC_API_KEY", "svcpass_key")
    path = tmp_path / "config.toml"
    path.write_text(DEFAULT_CONFIG_TEMPLATE, encoding="utf-8")
    logger = MagicMock(spec=logging.Logger)
    cfg = Config([path], logger)

    facebook = cfg.marketplace["facebook"]
    assert (facebook.username, facebook.password) == ("me@example.com", "secret")
    assert cfg.ai["unitysvc"].api_key == "svcpass_key"
    assert cfg.ai["unitysvc"].model == "balanced"
    me = cfg.user["me"]
    assert me.notify_with == ["email.unitysvc", "notification.unitysvc"]
    email, unitysvc = me.channels()
    assert (email.name, email.config.notify_method) == ("email.unitysvc", "email")
    assert isinstance(email.config, EmailNotificationConfig)
    assert (email.config.smtp_server, email.config.smtp_password) == (
        "smtp.svcpass.com",
        "svcpass_key",
    )
    assert isinstance(unitysvc.config, UnitySVCNotificationConfig)
    assert unitysvc.name == "notification.unitysvc"
    assert unitysvc.config.unitysvc_api_key == "svcpass_key"
    # the full digest by email, none on the phone
    assert (email.config.digest_at, unitysvc.config.digest_at) == ("08:00", None)
    # channel defaults shared by both notifications are not reported as overrides
    logger.warning.assert_not_called()


def test_the_built_in_sections_come_from_the_marketplaces(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regions and translations are each marketplace's (system_config_path); the user's win."""
    from ai_marketplace_monitor import config as aimm_config

    system, _ = load_config_dicts([])
    assert "usa" in system["region"] and "es" in system["translation"]  # Facebook's

    # without marketplaces there are none
    monkeypatch.setattr(aimm_config, "supported_marketplaces", {})
    assert load_config_dicts([]) == ({}, {})
