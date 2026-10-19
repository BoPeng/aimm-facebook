"""The web UI signs in with the Facebook login (FACEBOOK_USERNAME, FACEBOOK_PASSWORD)."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest
from ai_marketplace_monitor.webui.config_auth import (
    extract_credentials,
)


@pytest.fixture(autouse=True)
def no_credentials_in_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests set the environment themselves where they need it."""
    monkeypatch.delenv("FACEBOOK_USERNAME", raising=False)
    monkeypatch.delenv("FACEBOOK_PASSWORD", raising=False)
    monkeypatch.delenv("AIMM_WEBUI_USERNAME", raising=False)
    monkeypatch.delenv("AIMM_WEBUI_PASSWORD", raising=False)
    monkeypatch.delenv("AIMM_WEBUI_AUTH", raising=False)


def _write(tmp_path: Path, content: str) -> Path:
    p = tmp_path / "config.toml"
    p.write_text(content, encoding="utf-8")
    return p


def test_extract_falls_back_to_env_vars(tmp_path: Path) -> None:
    """When config has no credentials, FACEBOOK_USERNAME/PASSWORD are used."""
    p = _write(tmp_path, "[marketplace.facebook]\n")
    with patch.dict(os.environ, {"FACEBOOK_USERNAME": "envuser", "FACEBOOK_PASSWORD": "envpass"}):
        got = extract_credentials([p])
    assert got.username == "envuser"
    assert got.password == "envpass"


def test_extract_config_takes_priority_over_env(tmp_path: Path) -> None:
    """Config credentials should win over environment variables."""
    p = _write(
        tmp_path,
        '[marketplace.facebook]\nusername = "cfguser"\npassword = "cfgpass"\n',
    )
    with patch.dict(os.environ, {"FACEBOOK_USERNAME": "envuser", "FACEBOOK_PASSWORD": "envpass"}):
        got = extract_credentials([p])
    assert got.username == "cfguser"
    assert got.password == "cfgpass"


def test_extract_env_vars_need_both(tmp_path: Path) -> None:
    """Only FACEBOOK_USERNAME without FACEBOOK_PASSWORD should not match."""
    p = _write(tmp_path, "")
    with patch.dict(os.environ, {"FACEBOOK_USERNAME": "envuser"}, clear=False):
        env = os.environ.copy()
        env.pop("FACEBOOK_PASSWORD", None)
        with patch.dict(os.environ, env, clear=True):
            got = extract_credentials([p])
    assert got.username is None
    assert got.password is None


def test_extract_unset_reference_falls_back_to_env_vars(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An unset ${VAR} is no value: never the literal text as the login."""
    p = _write(
        tmp_path,
        '[marketplace.facebook]\nusername = "${UNSET_USER}"\npassword = "${UNSET_PASS}"\n',
    )
    monkeypatch.delenv("UNSET_USER", raising=False)
    monkeypatch.delenv("UNSET_PASS", raising=False)
    assert extract_credentials([p]).username is None
    monkeypatch.setenv("FACEBOOK_USERNAME", "envuser")
    monkeypatch.setenv("FACEBOOK_PASSWORD", "envpass")
    got = extract_credentials([p])
    assert got.username == "envuser"
    assert got.password == "envpass"


FACEBOOK = '[marketplace.facebook]\nusername = "fb@example.com"\npassword = "fb-pw"\n'


NO_CREDENTIALS = '[marketplace.facebook]\nsearch_city = "houston"\n'


def _start(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    content: str,
    host: str = "0.0.0.0",
) -> tuple:
    from ai_marketplace_monitor.webui.log_handler import LogBroadcastHandler
    from ai_marketplace_monitor.webui.server import WebUIConfig, WebUIServer, start_webui

    monkeypatch.setattr(WebUIServer, "start", lambda self: None)
    config = WebUIConfig(
        host=host, config_files=[_write(tmp_path, content)], log_handler=LogBroadcastHandler()
    )
    server, info = start_webui(config)
    return server, info


@pytest.mark.parametrize("value", [None, "auto", " AUTO "])
def test_auto_signs_in_with_facebook_credentials_when_configured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    """Installs from before auto sign in as they did, even with a web UI password set."""
    if value is not None:
        monkeypatch.setenv("AIMM_WEBUI_AUTH", value)
    monkeypatch.setenv("AIMM_WEBUI_PASSWORD", "generated-secret")
    server, info = _start(tmp_path, monkeypatch, FACEBOOK)
    assert info.username == "fb@example.com"
    assert server._state.mode == "marketplace"
    assert server._state.marketplace == "Facebook Marketplace"


def test_auto_uses_the_webui_password_without_facebook_credentials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AIMM_WEBUI_PASSWORD", "generated-secret")
    monkeypatch.setenv("AIMM_WEBUI_USERNAME", "me")
    server, info = _start(tmp_path, monkeypatch, NO_CREDENTIALS)
    assert info.username == "me"
    assert server._state.mode == "local"  # the login page asks for the web UI's password


def test_auth_mode_named_after_facebook_is_the_marketplace_login() -> None:
    from ai_marketplace_monitor.webui.proxy_auth import webui_auth_mode

    assert webui_auth_mode({"AIMM_WEBUI_AUTH": "facebook"}) == "marketplace"
    assert webui_auth_mode({"AIMM_WEBUI_AUTH": " Facebook "}) == "marketplace"


def test_login_env_help_names_the_facebook_variables() -> None:
    from ai_marketplace_monitor.webui.config_auth import login_env_help

    assert "FACEBOOK_USERNAME and FACEBOOK_PASSWORD" in login_env_help()
