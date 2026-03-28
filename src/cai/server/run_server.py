import sys
import os
import uvicorn

# Force UTF-8 for this process and all child workers on Windows.
# Must be set before any imports that print emoji/Unicode.
os.environ.setdefault("PYTHONUTF8", "1")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Load .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv not installed; rely on shell env vars


def main():
    """
    Entry point for the Pentellia API server.
    Loads environment variables and starts uvicorn.

    Env vars:
        CAI_HOST        Bind address (default: 0.0.0.0)
        CAI_PORT        Bind port    (default: 8000)
        CAI_DEV         Set to "1" / "true" to enable hot-reload (dev only)
    """
    host = os.getenv("CAI_HOST", "0.0.0.0")
    port = int(os.getenv("CAI_PORT", "8000"))
    reload = os.getenv("CAI_DEV", "").lower() in ("1", "true", "yes")

    print(f"[*] Starting Pentellia Engine on {host}:{port} (reload={reload})")
    uvicorn.run("cai.server.app:app", host=host, port=port, reload=reload)

if __name__ == "__main__":
    main()
