#!/bin/zsh
# Start-KnowledgeHub-Bridge.command
# Starts the KnowledgeHub bridge on 127.0.0.1:8790 and publishes it with Tailscale Funnel on :10000.
# First run creates a random token in bridge.env. Put that token in Vercel as BRIDGE_TOKEN.
set -e
if ! /sbin/mount | grep -q "on /Volumes/AI_DATA "; then echo "AI_DATA is not mounted."; exit 1; fi
DIR="/Volumes/AI_DATA/apps/knowledgehub-bridge"
ENVF="$DIR/bridge.env"
mkdir -p "$DIR" /Volumes/AI_DATA/logs
if [ ! -f "$ENVF" ]; then
  echo "KH_BRIDGE_TOKEN=$(/usr/bin/openssl rand -hex 24)" > "$ENVF"; chmod 600 "$ENVF"
  echo "Created $ENVF"
fi
set -a; source "$ENVF"; set +a
if /usr/sbin/lsof -iTCP:8790 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Bridge already listening on 8790."
else
  nohup /usr/bin/python3 "$DIR/knowledgehub_bridge.py" >> /Volumes/AI_DATA/logs/knowledgehub-bridge.log 2>&1 &
  sleep 1; echo "Bridge started (pid $!). Log: /Volumes/AI_DATA/logs/knowledgehub-bridge.log"
fi
TS=$(command -v tailscale 2>/dev/null || true)
[ -z "$TS" ] && [ -x /Applications/Tailscale.app/Contents/MacOS/Tailscale ] && TS=/Applications/Tailscale.app/Contents/MacOS/Tailscale
if [ -n "$TS" ]; then
  "$TS" funnel --bg --https=10000 8790 && echo "Funnel: https://$("$TS" status --json | /usr/bin/python3 -c 'import sys,json;print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))'):10000"
else
  echo "Tailscale CLI not found; publish 127.0.0.1:8790 yourself."
fi
echo
echo "Vercel env vars for the knowledgehub project:"
echo "  BRIDGE_URL   = the Funnel URL above"
echo "  BRIDGE_TOKEN = the value in $ENVF"
echo "  HUB_PASS     = a password of your choice (turns on login for the hub)"
