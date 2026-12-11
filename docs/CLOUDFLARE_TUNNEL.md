# Hosting Nano Banana from Home with Cloudflare Tunnel

This guide shows you how to run Nano Banana on your home computer and access it from
Claude.ai (web) and Claude iOS — anywhere in the world — using a free Cloudflare Tunnel.

No port forwarding, no static IP, no VPS required.

---

## How It Works

```
Claude.ai / Claude iOS
        │
        │  HTTPS (your-domain.com/nanobanana/mcp)
        ▼
Cloudflare Tunnel (encrypted, free)
        │
        │  localhost:9000
        ▼
Your Home Computer (Mac, Linux, Windows)
  running: uvicorn asgi:app --port 9000
```

The tunnel creates an encrypted connection from Cloudflare's edge to `cloudflared`
running on your machine. No inbound firewall rules needed — `cloudflared` dials out.

---

## Prerequisites

| Requirement | Notes |
|-------------|-------|
| A domain name | Can be any domain you own, managed by Cloudflare (free plan works) |
| Cloudflare account | Free at cloudflare.com |
| Python 3.11+ | With `uv` or `pip` |
| `cloudflared` CLI | See installation below |
| Gemini API key | Free at [aistudio.google.com](https://aistudio.google.com/app/apikey) |

---

## Step 1: Install the Server

```bash
# Clone the repo
git clone https://github.com/YOUR_USERNAME/nanobanana-mcp-server.git
cd nanobanana-mcp-server

# Create virtual environment and install (using uv)
uv sync

# Or with pip
python3 -m venv .venv && source .venv/bin/activate
pip install -e .

# Create your .env file
cp .env.example .env
# Edit .env — set GEMINI_API_KEY and FASTMCP_TRANSPORT=http
```

---

## Step 2: Verify the Server Runs Locally

```bash
# Activate your environment
source .venv/bin/activate    # or .venv\Scripts\activate on Windows

# Start the server
uvicorn asgi:app --host 0.0.0.0 --port 9000

# Test it (in another terminal)
curl http://localhost:9000/health
# Should return: {"status":"ok","service":"nanobanana"}
```

---

## Step 3: Install cloudflared

**macOS:**
```bash
brew install cloudflare/cloudflare/cloudflared
```

**Linux:**
```bash
# Debian/Ubuntu
curl -L --output cloudflared.deb \
  https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
sudo dpkg -i cloudflared.deb

# Or via package manager on Arch, RHEL, etc.
# See: https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/
```

**Windows:**
Download the latest `.msi` from the [cloudflared releases page](https://github.com/cloudflare/cloudflared/releases/latest).

---

## Step 4: Create a Cloudflare Tunnel

### 4a. Log in

```bash
cloudflared tunnel login
# Opens your browser — log in and select your domain
```

### 4b. Create the tunnel

```bash
cloudflared tunnel create nanobanana
# Note the tunnel ID printed — you'll need it
```

### 4c. Create the tunnel config file

Create `~/.cloudflared/config.yml` (Linux/macOS) or `%USERPROFILE%\.cloudflared\config.yml` (Windows):

```yaml
tunnel: YOUR-TUNNEL-ID-HERE
credentials-file: /home/YOUR_USERNAME/.cloudflared/YOUR-TUNNEL-ID.json  # adjust path

ingress:
  - hostname: mcp.yourdomain.com
    service: http://localhost:9000
  - service: http_status:404
```

Replace `mcp.yourdomain.com` with your actual subdomain.

### 4d. Create the DNS record

```bash
cloudflared tunnel route dns nanobanana mcp.yourdomain.com
```

This creates a CNAME in your Cloudflare DNS automatically.

---

## Step 5: Test the Tunnel

Start both in separate terminals:

**Terminal 1 — MCP server:**
```bash
cd nanobanana-mcp-server
source .venv/bin/activate
uvicorn asgi:app --host 0.0.0.0 --port 9000
```

**Terminal 2 — Cloudflare tunnel:**
```bash
cloudflared tunnel run nanobanana
```

**Verify from anywhere:**
```bash
curl https://mcp.yourdomain.com/health
# Should return: {"status":"ok","service":"nanobanana"}
```

---

## Step 6: Configure Claude.ai (Web)

1. Go to **Claude.ai → Settings → Integrations** (or **Connections**)
2. Click **Add Integration**
3. Enter your MCP URL:
   ```
   https://mcp.yourdomain.com/mcp
   ```
4. Save and authorize

Claude will connect to your home server and the Nano Banana tools will appear.

---

## Step 7: Configure Claude iOS

1. Open **Claude app → Settings → Integrations**
2. Tap **Add integration**
3. Enter the same URL:
   ```
   https://mcp.yourdomain.com/mcp
   ```
4. Tap **Connect**

Because your tunnel uses HTTPS with a real Cloudflare certificate, iOS trusts it without any
special configuration.

---

## Step 8: Keep It Running (Auto-start)

### macOS — launchd

Create `~/Library/LaunchAgents/com.yourname.nanobanana.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.yourname.nanobanana</string>
  <key>ProgramArguments</key>
  <array>
    <string>/path/to/nanobanana-mcp-server/.venv/bin/uvicorn</string>
    <string>asgi:app</string>
    <string>--host</string>
    <string>0.0.0.0</string>
    <string>--port</string>
    <string>9000</string>
    <string>--reload</string>
    <string>--reload-dir</string>
    <string>/path/to/nanobanana-mcp-server/nanobanana_mcp_server</string>
  </array>
  <key>WorkingDirectory</key>
  <string>/path/to/nanobanana-mcp-server</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>GEMINI_API_KEY</key>
    <string>your-key-here</string>
    <key>FASTMCP_TRANSPORT</key>
    <string>http</string>
  </dict>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>StandardOutPath</key>
  <string>/tmp/nanobanana.log</string>
  <key>StandardErrorPath</key>
  <string>/tmp/nanobanana.error.log</string>
</dict>
</plist>
```

```bash
launchctl load ~/Library/LaunchAgents/com.yourname.nanobanana.plist
```

Also run cloudflared as a service:
```bash
sudo cloudflared service install
```

### Linux — systemd

Create `/etc/systemd/system/nanobanana.service`:

```ini
[Unit]
Description=Nano Banana MCP Server
After=network.target

[Service]
Type=simple
User=YOUR_USERNAME
WorkingDirectory=/path/to/nanobanana-mcp-server
ExecStart=/path/to/nanobanana-mcp-server/.venv/bin/uvicorn asgi:app --host 0.0.0.0 --port 9000
Environment=GEMINI_API_KEY=your-key-here
Environment=FASTMCP_TRANSPORT=http
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now nanobanana

# Cloudflared as a service
sudo cloudflared service install
sudo systemctl enable --now cloudflared
```

### Windows — Task Scheduler / NSSM

Use [NSSM](https://nssm.cc/) to run both uvicorn and cloudflared as Windows services:

```powershell
# Install NSSM, then:
nssm install NanoBanana "C:\path\to\.venv\Scripts\uvicorn.exe" "asgi:app --host 0.0.0.0 --port 9000"
nssm set NanoBanana AppDirectory "C:\path\to\nanobanana-mcp-server"
nssm set NanoBanana AppEnvironmentExtra "GEMINI_API_KEY=your-key FASTMCP_TRANSPORT=http"
nssm start NanoBanana

# Cloudflared as a service
cloudflared service install
```

---

## Security Considerations

### What Cloudflare Provides (for free)
- **TLS termination** — HTTPS with a valid certificate from Cloudflare
- **DDoS protection** — Cloudflare absorbs attacks before they reach your machine
- **No exposed ports** — Your firewall stays closed; `cloudflared` dials out

### What You Should Add

**1. Cloudflare Access (strongly recommended)**

Protect your MCP endpoint so only you can reach it:

1. Cloudflare Zero Trust dashboard → **Access → Applications → Add an application**
2. Choose **Self-hosted**, hostname: `mcp.yourdomain.com`
3. Add a policy: **Email → your-email@example.com**

Claude.ai supports Access via a service token. Create a token in Zero Trust → **Access → Service Auth → Create Service Token**, then in Claude.ai add the token as an HTTP header:
```
CF-Access-Client-Id: your-client-id.access
CF-Access-Client-Secret: your-client-secret
```

Or scope only `/mcp` behind Access and leave `/health` public.

**2. Keep your GEMINI_API_KEY in `.env` only — never in code**

The `.gitignore` already excludes `.env`. Double-check before pushing:
```bash
git diff --cached | grep -i "api.key\|secret\|password"  # should be empty
```

**3. Rate limiting**

Cloudflare's free plan includes basic rate limiting rules. Enable them in the Cloudflare dashboard under **Security → WAF → Rate Limiting**.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `curl health` fails locally | Server not running, or wrong port |
| `curl health` works locally but not via tunnel | Check `cloudflared tunnel run` is running; check DNS propagation |
| Claude.ai shows "connection refused" | Verify the URL ends in `/mcp` not just the domain |
| Claude iOS won't connect | Check the URL uses `https://` and the cert is valid (`curl` from your phone's browser) |
| Images save but aren't visible | Check `IMAGE_OUTPUT_DIR` is writable |
| Tunnel stops after sleeping | Enable KeepAlive in launchd/systemd config above |

### View tunnel logs
```bash
cloudflared tunnel --loglevel debug run nanobanana
```

### Check what's listening
```bash
lsof -i :9000   # macOS/Linux
netstat -ano | findstr :9000   # Windows
```

---

## Using a Secrets Manager (Optional)

Instead of storing `GEMINI_API_KEY` in a plist or `.env`, consider:

- **[Doppler](https://www.doppler.com/)** (free tier): `doppler run -- uvicorn asgi:app ...`
- **macOS Keychain**: Use `security find-generic-password` in your startup script
- **AWS Secrets Manager / GCP Secret Manager**: For cloud-hosted deployments

---

## Architecture Notes

The `asgi.py` entrypoint wraps the FastMCP Streamable HTTP server in a Starlette app exposing:
- `/mcp` — Stateless Streamable HTTP MCP endpoint (`stateless_http=True`, compatible with Claude.ai Custom Connectors, Claude iOS, Claude Desktop, and Claude Code)
- `/health` — Monitoring & Cloudflare Tunnel health probe
- `/ul` — Optional multipart upload endpoint (protected by `UPLOAD_TOKEN` if configured)
- `/dl/{asset_id}` — Full-resolution image and SVG download endpoint (protected by `DOWNLOAD_TOKEN` if configured)

### Using with a Cloudflare Worker OAuth Gateway + Cloudflare Access

If you front your tunnel with a Cloudflare Worker acting as your OAuth 2.1 Authorization Server (handling DCR, PKCE, and bearer token issuance) that proxies authenticated requests through Cloudflare Access (`CF-Access-Client-Id` / `CF-Access-Client-Secret`) down the tunnel to your Mac:

```
MCP Client (Claude) → mcp.yourdomain.com (Worker: OAuth + DCR) → kms.yourdomain.com (CF Access) → cloudflared → localhost:9000
```

Recommended `.env` settings on your Mac origin:
- `ONECLI_ENABLED=true` and `ONECLI_GATEWAY_URL=http://127.0.0.1:10255` (routes Gemini API calls through your local `onecli` gateway so the real `GEMINI_API_KEY` stays in OneCLI's vault; optional `ONECLI_AGENT_TOKEN` and `ONECLI_CA_CERT`)
- `MCP_AUTH_MODE=none` (the Worker already validates OAuth tokens and strips `Authorization` before proxying)
- `FASTMCP_STATELESS_HTTP=true`
- `FASTMCP_HOST_ORIGIN_PROTECTION=false` (or explicitly list `FASTMCP_ALLOWED_HOSTS` / `FASTMCP_ALLOWED_ORIGINS`)
- `PUBLIC_BASE_URL=https://kms.yourdomain.com` (or your Worker URL if `/dl/` is also proxied)

When clients connect, FastMCP handles stateless Streamable HTTP requests across restarts without requiring sticky sessions.
