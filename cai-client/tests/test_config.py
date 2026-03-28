import os
import pytest
from cai_client.config import load_config

def test_config_env_overrides(monkeypatch):
    monkeypatch.setenv("CAI_SERVER_URL", "https://pentellia.io:8443")
    monkeypatch.setenv("CAI_API_KEY", "prod-secret-999")
    
    config = load_config()
    
    assert config.server_url == "https://pentellia.io:8443"
    assert config.ws_url == "wss://pentellia.io:8443"
    assert config.api_key == "prod-secret-999"

def test_config_default_ws_derivation():
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("CAI_SERVER_URL", "http://127.0.0.1:8000")
    config = load_config()
    assert config.ws_url == "ws://127.0.0.1:8000"
