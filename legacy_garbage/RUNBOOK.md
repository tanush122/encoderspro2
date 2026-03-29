# Operator Runbook: Pentellia Client & Server

## 1. Local Server Initialization
To run the server on your own machine (for local testing):
1. **Set your API Key** so the engine can reason.
   `export GROQ_API_KEY="gsk_..."` (Linux/Mac)
   `$env:GROQ_API_KEY="gsk_..."` (Windows)
2. **Start the Engine Server**:
   ```bash
   python src/cai/server/run_server.py
   ```
   *The server will boot up and bind to `http://localhost:8000`*.

## 2. Remote VPS Initialization
If you are deploying Pentellia to a Linux VPS (DigitalOcean, AWS, etc.):
1. SSH into the server and clone the `caiencoder` repository.
2. Install dependencies: `pip install -e .[dev]`
3. Export keys and run it using a terminal multiplexer like `tmux` or `screen`:
   ```bash
   export CAI_SERVER_API_KEY="your-secure-auth-token"
   python src/cai/server/run_server.py
   ```
4. Expose port `8000` through the firewall (e.g. `ufw allow 8000`).

## 3. Connecting the Client (Your Interface)
From your local operator laptop:
1. Ensure the `cai-client/` package is installed:
   ```bash
   cd cai-client
   pip install -e .
   ```
2. Configure your connection by exporting the URL (and custom token if used):
   ```bash
   export CAI_SERVER_URL="http://localhost:8000"  # or VPS IP
   ```
3. Boot up the RePL Interface:
   ```bash
   cai-client
   ```

## 4. Interaction Guide
Once the terminal pops up (`pentester@agentic>`), you are live!
- Type `/help` to view local slash commands.
- Type `/agents` to query the backend for available personas.
- Type `/exit` to kill the local connection (the engine running on the VPS will persist your session).
- **Normal typing**: Just talk to it! Type "Scan 10.10.10.10 for open ports" and the IntentAnalyzer will pick it up, route it to the Offensive Pipeline, and execute the nmap logic, streaming results back to your client.

## 5. Troubleshooting
- **401 Unauthorized**: Ensure your `CAI_SERVER_API_KEY` on the Server matches your `CAI_API_KEY` on your Client laptop.
- **WebSocket Timeout**: Ensure your VPS firewall is permitting TCP 8000, or reverse-proxy it behind Nginx with Upgrade headers enabled.
