#!/usr/bin/env bash
# Environment check: prints ✓/✗ and a fix for each failure.
set -uo pipefail

VISION_MODEL="${VISION_MODEL:-qwen3-vl:4b-instruct}"
TEXT_MODEL="${TEXT_MODEL:-qwen2.5:3b}"
OLLAMA="${OLLAMA_URL_LOCAL:-http://localhost:11434}"
API="${API_URL:-http://localhost:8000}"

G=$'\033[32m'; R=$'\033[31m'; Y=$'\033[33m'; D=$'\033[2m'; B=$'\033[1m'; N=$'\033[0m'
FAILS=0
ok()   { printf "  ${G}✓${N} %s\n" "$1"; }
bad()  { printf "  ${R}✗${N} %s\n    ${D}→ %s${N}\n" "$1" "$2"; FAILS=$((FAILS+1)); }
warn() { printf "  ${Y}!${N} %s\n    ${D}→ %s${N}\n" "$1" "$2"; }
section() { printf "\n${B}%s${N}\n" "$1"; }

section "Ollama"
if command -v ollama >/dev/null 2>&1; then
  ok "CLI installed ($(ollama --version 2>/dev/null | grep -Eo '[0-9]+\.[0-9]+\.[0-9]+' | head -1))"
else
  bad "Ollama is not installed" "brew install ollama or https://ollama.com/download"
fi
if TAGS=$(curl -fsS -m 3 "$OLLAMA/api/tags" 2>/dev/null); then
  ok "Ollama reachable at $OLLAMA"
  for m in "$VISION_MODEL" "$TEXT_MODEL"; do
    if grep -q "\"name\":\"$m\"" <<<"$TAGS"; then ok "Model $m present"
    else bad "Missing model $m" "make models (or: ollama pull $m)"; fi
  done
  LISTEN=$(lsof -nP -iTCP:11434 -sTCP:LISTEN 2>/dev/null | awk 'NR>1{print $9}' | sort -u | tr '\n' ' ')
  if [[ "$LISTEN" == *"127.0.0.1"* ]]; then
    warn "Ollama listens on 127.0.0.1 only ($LISTEN)" "Fine for Docker Desktop; for production run make setup-mac (OLLAMA_HOST=<Tailscale IP>)"
  elif [[ -n "$LISTEN" ]]; then ok "Listening on: $LISTEN"; fi
else
  bad "Ollama not reachable at $OLLAMA" "Open the Ollama app or run: ollama serve"
fi

section "Docker"
if ! command -v docker >/dev/null 2>&1; then
  bad "Docker is not installed" "Install Docker Desktop or OrbStack"
elif docker info >/dev/null 2>&1; then
  ok "Docker running ($(docker version --format '{{.Server.Version}}' 2>/dev/null))"
  docker compose version >/dev/null 2>&1 && ok "docker compose available" || bad "docker compose v2 missing" "Update Docker Desktop"
  if TAGS_C=$(docker run --rm --add-host=host.docker.internal:host-gateway curlimages/curl:latest -fsS -m 4 http://host.docker.internal:11434/api/version 2>/dev/null); then
    ok "Containers reach Ollama via host.docker.internal ($TAGS_C)"
  else
    warn "Containers cannot reach host.docker.internal:11434" "Try OLLAMA_HOST=0.0.0.0 or use make dev-mock"
  fi
else
  bad "Docker is installed but not running" "Start Docker Desktop"
fi

section "Ports"
RUNNING=$(docker compose -f docker-compose.dev.yml ps --services --status running 2>/dev/null | tr '\n' ' ')
for p in 3000 8000; do
  if lsof -nP -iTCP:$p -sTCP:LISTEN >/dev/null 2>&1; then
    if [[ -n "$RUNNING" ]]; then ok "Port $p used by the Nevera AI stack"
    else bad "Port $p used by another process" "lsof -nP -iTCP:$p -sTCP:LISTEN"; fi
  else ok "Port $p free"; fi
done

section "Local API"
if H=$(curl -fsS -m 4 "$API/api/health" 2>/dev/null); then
  ok "API up: $(grep -Eo '"llm_mode":"[a-z]+"' <<<"$H") $(grep -Eo '"llm":\{"status":"[a-z]+"' <<<"$H" | sed 's/"llm":{//')"
else
  warn "API not running at $API" "make dev (or make dev-mock)"
fi

section "Tailscale (production only)"
TS=$(command -v tailscale || echo /Applications/Tailscale.app/Contents/MacOS/Tailscale)
if [[ -x "$TS" ]] || command -v tailscale >/dev/null 2>&1; then
  if IP=$("$TS" ip -4 2>/dev/null | head -1) && [[ -n "$IP" ]]; then
    ok "Tailscale connected, Mac IP $IP (OLLAMA_URL=http://$IP:11434)"
  else
    warn "Tailscale installed but disconnected" "Open Tailscale and log in"
  fi
else
  warn "Tailscale not installed" "https://tailscale.com/download"
fi

echo
if [[ $FAILS -eq 0 ]]; then printf "${G}${B}All good.${N}\n"; else printf "${R}${B}%d problem(s) found.${N}\n" "$FAILS"; fi
exit 0
