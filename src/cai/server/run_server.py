import uvicorn

def main():
    """
    Entry point for the Pentellia API server.
    Loads environment variables and starts uvicorn.
    """
    print("[*] Starting Pentellia Engine (CAI server wrapper)...")
    uvicorn.run("cai.server.app:app", host="0.0.0.0", port=8000, reload=True)

if __name__ == "__main__":
    main()
