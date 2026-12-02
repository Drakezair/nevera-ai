#!/usr/bin/env bash
# Configure this Mac as the Nevera AI model server.
set -euo pipefail

VISION_MODEL="${VISION_MODEL:-qwen3-vl:4b-instruct}"
TEXT_MODEL="${TEXT_MODEL:-qwen2.5:3b}"
B=$'\033[1m'; G=$'\033[32m'; Y=$'\033[33m'; N=$'\033[0m'
step() { printf "\n${B}▸ %s${N}\n" "$1"; }

[[ "$(uname -s)" == "Darwin" ]] || { echo "macOS only."; exit 1; }
command -v ollama >/dev/null || { echo "Install Ollama first: brew install ollama"; exit 1; }

step "1/4 Models"
ollama pull "$VISION_MODEL"
ollama pull "$TEXT_MODEL"

step "2/4 Expose Ollama on Tailscale only"
TS=$(command -v tailscale || echo /Applications/Tailscale.app/Contents/MacOS/Tailscale)
TS_IP=""
if [[ -x "$TS" ]]; then TS_IP=$("$TS" ip -4 2>/dev/null | head -1 || true); fi
if [[ -z "$TS_IP" ]]; then
  printf "${Y}Tailscale is not connected.${N} Install it from https://tailscale.com/download, log in and rerun.\n"
else
  echo "Mac Tailscale IP: $TS_IP"
  launchctl setenv OLLAMA_HOST "$TS_IP:11434"
  launchctl setenv OLLAMA_KEEP_ALIVE "30m"
  echo "OLLAMA_HOST=$TS_IP:11434 set via launchctl (not persistent across reboots, see docs/mac-setup.md)."
  if pgrep -xq Ollama; then
    osascript -e 'quit app "Ollama"' || true
    sleep 2
    open -a Ollama
  else
    echo "Start Ollama with: OLLAMA_HOST=$TS_IP:11434 ollama serve"
  fi
  printf "\nFrom the VPS: curl http://%s:11434/api/version\n" "$TS_IP"
  printf "Dokploy: ${G}OLLAMA_URL=http://%s:11434${N}\n" "$TS_IP"
fi

step "3/4 Keep the Mac awake on AC power"
if sudo -n true 2>/dev/null || [[ -t 0 ]]; then
  sudo pmset -c sleep 0 displaysleep 10 disksleep 0 powernap 0 || true
else
  echo "Run: sudo pmset -c sleep 0 displaysleep 10"
fi

step "4/4 Tailscale ACL"
cat <<'ACL'
Only the VPS (tag:nevera-vps) may reach port 11434 on the Mac (tag:nevera-mac):

  "tagOwners": { "tag:nevera-vps": ["autogroup:admin"], "tag:nevera-mac": ["autogroup:admin"] },
  "grants": [
    { "src": ["tag:nevera-vps"], "dst": ["tag:nevera-mac"], "ip": ["tcp:11434"] }
  ]
ACL

printf "\n${G}${B}Done.${N} Run 'make doctor' to verify.\n"
