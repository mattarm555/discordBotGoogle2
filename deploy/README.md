# Hosting JengBot 24/7

## Live JengChat status

On the machine running the Discord bot, set `JENGCHAT_STATUS_URL` in the bot's
`.env` to the JengChat status endpoint. It should return HTTP 200 with JSON such
as `{"online":true,"players":["Alice","Bob"]}`. An empty `players` array means
nobody is online. `{"online":false}` reports a known outage. If the endpoint is
missing or unreachable, the bot can use `JENGCHAT_HOST` and `JENGCHAT_PORT`
to check reachability or fetch the roster over TLS as described below.

For a JengChat server with TLS roster support, use `JENGCHAT_HOST` and
`JENGCHAT_PORT` with `JENGCHAT_STATUS_TOKEN` and `JENGCHAT_CERT_SHA256` instead.
Generate a 32-byte hex token (`openssl rand -hex 32`) and set the same value in
the server process and bot `.env`. Set `JENGCHAT_CERT_SHA256` on the bot to the
server's public certificate SHA-256 fingerprint (64 hex digits, no colons).
Get the fingerprint from the trusted certificate file on the server with
`openssl x509 -in server.crt -noout -fingerprint -sha256`. Update the pin when
the certificate changes. If the roster check fails, availability still works.

After restarting the bot, a bot admin can run `/jengchat show` to set up the
live status. The bot updates one message per Discord server every 15 minutes
and resumes after a restart. Any member can run `/jengchat show` to refresh
the status and move it into the current channel. A bot admin can run
`/jengchat delete` to remove the message and stop automatic checks for that server.
`/server status` still gives an on-demand snapshot.

### Public status for the download page

Set `JENGCHAT_PUBLIC_STATUS_PORT` (for example `8790`) in `.env` and the bot also serves the roster at
`http://127.0.0.1:<port>/jengchat-status.json`, refreshed every minute from the same checks as the embed:

```json
{"server": "online", "players": ["Alice", "Bob"], "updated": "2026-11-22T22:30:00+00:00"}
```

`server` is `online` or `offline` (offline also covers "unreachable"), and `players` is `null` when only the
connection check answered. It listens on 127.0.0.1 only, answers only that path, and allows cross-origin
reads from `https://mattarm555.github.io` (`JENGCHAT_PUBLIC_STATUS_ORIGIN` changes it). To make it public, expose
just that port with Tailscale Funnel:

```powershell
tailscale funnel --bg --https=8443 http://127.0.0.1:8790
```

The download page then reads `https://<machine>.<tailnet>.ts.net:8443/jengchat-status.json`. Anyone with that
URL sees who's online. `tailscale funnel --https=8443 off` takes it down. Test it without Discord or the game
server with `venv\Scripts\python.exe tests\test_public_status.py`.

Target: **Oracle Cloud Always Free** Ampere A1 VM (Ubuntu 24.04, ARM). Cost: $0.
Fallback: any Ubuntu VPS (Hetzner CX22 ≈ €4/mo) — the steps are identical.

## 1. Create the VM (Oracle Cloud)
1. Sign up at cloud.oracle.com (needs a card for verification; Always Free resources are never billed).
   Pick a home region close to you — you can't change it later.
2. **Compute → Instances → Create instance**
   - Image: **Canonical Ubuntu 24.04**
   - Shape: **Ampere → VM.Standard.A1.Flex**, 2 OCPU / 12 GB is plenty (free up to 4 / 24).
   - Networking: defaults (public IPv4 on). No inbound ports are needed besides SSH — the bot only makes outbound connections.
   - SSH keys: "Generate a key pair" and **download the private key**.
3. If you get **"Out of capacity"**: try another availability domain, try again later, or upgrade the
   account to *Pay As You Go* (still $0 for Always Free shapes, and A1 capacity is much easier to get).

## 2. Set up the server
From Windows PowerShell:
```powershell
ssh -i C:\path\to\ssh-key.key ubuntu@<VM_PUBLIC_IP>
```
Then on the VM:
```bash
curl -fsSL https://raw.githubusercontent.com/mattarm555/discordBotGoogle2/main/deploy/setup.sh | BRANCH=main bash
```
This installs Python, FFmpeg, Opus, Deno, Docker + the PO-token provider, clones the repo, creates the
venv, installs the systemd service and a weekly auto-update cron job.

## 3. Copy the bot's memory (data files) from this PC
From the repo folder on Windows:
```powershell
.\deploy\migrate.ps1 -Server ubuntu@<VM_PUBLIC_IP> -Key C:\path\to\ssh-key.key
```
Copies `.env`, every `*.json` data file, and `cards/`, then starts the bot.
**Only run the bot in one place at a time** — stop the copy on your PC, or the two will fight over the token
and the JSON files will diverge.

## 4. Day-to-day
| Task | Command (on the VM) |
| --- | --- |
| Live logs | `journalctl -u jengbot -f` |
| Restart | `sudo systemctl restart jengbot` |
| Stop / start | `sudo systemctl stop jengbot` / `start` |
| Update now | `bash ~/discordBotGoogle2/deploy/update.sh` |
| Back up data to PC | `scp -i key ubuntu@IP:~/discordBotGoogle2/*.json .` (from Windows) |

The service restarts on crash and on reboot. `update.sh` runs every Monday 05:00 (pulls git, upgrades
yt-dlp — YouTube breaks old versions often).

## 5. Check YouTube works from the VM
```bash
cd ~/discordBotGoogle2 && venv/bin/yt-dlp -v -F "https://www.youtube.com/watch?v=dQw4w9WgXcQ" 2>&1 | grep -Ei "pot|deno|jsc|error|sign in" ; venv/bin/yt-dlp -F "https://www.youtube.com/watch?v=dQw4w9WgXcQ" | tail -5
```
- A list of audio formats → you're good.
- `Sign in to confirm you're not a bot` → YouTube is blocking the VM's IP. In order:
  1. Make sure the provider is running: `docker ps` should show `bgutil-provider`.
  2. Export cookies from a **throwaway** Google account (browser extension "Get cookies.txt LOCALLY",
     while logged in on youtube.com, in a private window you then close). Copy to the VM as
     `~/discordBotGoogle2/yt_cookies.txt` and add `YT_COOKIES=/home/ubuntu/discordBotGoogle2/yt_cookies.txt`
     to `.env`, then restart. (Google may eventually flag that account — never use your main one.)
  3. The bot already falls back to SoundCloud automatically when a YouTube stream can't be resolved,
     and `/play sc:<song>` searches SoundCloud directly.
