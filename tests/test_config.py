"""Unit tests for Settings env parsing (CSV vs JSON list fields).

Regression guard: list-typed settings (``symbols``, ``cors_origins``) must accept a
plain comma-separated env string. pydantic-settings would otherwise json.loads() the
raw value first and raise on CSV; the NoDecode annotation + validator handle both forms.

These set real ``LM_``-prefixed environment variables (via monkeypatch) so they exercise
the EnvSettingsSource path - the exact source that crashed before the fix.
"""

import pytest

from live_metrics.config import Settings


@pytest.fixture
def make_settings(monkeypatch):
    def _make(**env: str) -> Settings:
        for key, value in env.items():
            monkeypatch.setenv(f"LM_{key.upper()}", value)
        # _env_file=None so a developer's local .env never leaks into the assertions.
        return Settings(_env_file=None)

    return _make


def test_cors_origins_accepts_csv(make_settings):
    s = make_settings(cors_origins="http://localhost:8080,http://localhost:5173")
    assert s.cors_origins == ["http://localhost:8080", "http://localhost:5173"]


def test_symbols_accepts_csv_with_whitespace(make_settings):
    s = make_settings(symbols="btcusdt, ethusdt , solusdt")
    assert s.symbols == ["btcusdt", "ethusdt", "solusdt"]


def test_list_fields_accept_json_array(make_settings):
    s = make_settings(symbols='["btcusdt", "ethusdt"]')
    assert s.symbols == ["btcusdt", "ethusdt"]


def test_single_value_csv_is_one_element_list(make_settings):
    s = make_settings(cors_origins="http://localhost:5173")
    assert s.cors_origins == ["http://localhost:5173"]


def test_defaults_apply_without_env(make_settings):
    s = make_settings()
    assert s.symbols == ["btcusdt", "ethusdt", "solusdt", "bnbusdt"]
    assert s.symbol_list == ["btcusdt", "ethusdt", "solusdt", "bnbusdt"]
