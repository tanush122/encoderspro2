import os
from pathlib import Path
from dataclasses import dataclass
import logging

try:
    import tomllib as tomli
except ImportError:
    import tomli

@dataclass
class ClientConfig:
    server_url: str
    ws_url: str
    api_key: str
    debug: bool = False

def load_config() -> ClientConfig:
    """
    Loads configuration from environment variables first, 
    falling back to `~/.cai-client/config.toml`, then defaults.
    """
    # Defaults
    server_url = "http://localhost:8000"
    api_key = "dev-key-123"
    debug = False
    
    # Try local config file (e.g. standard operator setup)
    config_path = Path.home() / ".cai-client" / "config.toml"
    if config_path.exists():
        try:
            with open(config_path, "rb") as f:
                data = tomli.load(f)
                server_url = data.get("server_url", server_url)
                api_key = data.get("api_key", api_key)
                debug = data.get("debug", debug)
        except Exception as e:
            logging.warning(f"Failed to parse config.toml: {e}")

    # Environment variables override file config (ideal for CI/CD or scripts)
    server_url = os.environ.get("CAI_SERVER_URL", server_url)
    api_key = os.environ.get("CAI_API_KEY", api_key)
    
    # Derive websocket URL
    ws_url = server_url.replace("http://", "ws://").replace("https://", "wss://")

    return ClientConfig(
        server_url=server_url.rstrip("/"),
        ws_url=ws_url.rstrip("/"),
        api_key=api_key,
        debug=debug
    )

config = load_config()
