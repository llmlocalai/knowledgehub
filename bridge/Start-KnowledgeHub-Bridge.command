#!/bin/zsh
# Start-KnowledgeHub-Bridge.command
# Installs the KnowledgeHub bridge as a LaunchAgent (starts at login, restarts if it dies),
# listening on 127.0.0.1:8790, and publishes it with Tailscale Funnel on :10000.
# First run creates a random token in bridge.env. Put that token in Vercel as BRIDGE_TOKEN.
# Safe to run again: it reinstalls the agent and restarts the bridge with the current code.
set -e
if ! /sbin/mount | grep -q "on /Volumes/AI_DATA "; then echo "AI_DATA is not mounted."; exit 1; fi
DIR="/Volumes/AI_DATA/apps/knowledgehub-bridge"
ENVF="$DIR/bridge.env"
# Run from the repo copy: put the current bridge files in place first, keeping the old ones beside them.
SRC="$(cd "$(dirname "$0")" && pwd)"
if [ "$SRC" != "$DIR" ]; then
  mkdir -p "$DIR"; OLDV="$DIR/previous-$(date +%Y%m%d-%H%M%S)"; mkdir "$OLDV"
  for f in kh_conductor.py kh_atlas.py kh_risk.py kh_raw.py kh_ledger.py kh_follow.py kh_follow_view.py kh_line.py kh_gold.py kh_peel.py kh_news.py kh_graph.py kh_ideas.py kh_catalog.py catalog-dod-fm.json kh_scout.py kh_case.py kh_self.py views-dod-fm.json anchors.json kh_tables.py kh_tie.py kh_books.py kh_ocr.py kh_words.py world-dod-fm.json knowledgehub_bridge.py kh_flows.py kh_lab.py kh_model.py kh_tune.py kh_coach.py kh_search.py kh_services.py kh_signs.py kh_trace.py kh_paper.py kh_tools.py kh_ref.py kh_fact.py kh_setup.py kh_rag.py kh_exam.py kh_zh.py kh_guide.py kh_check.py kh_backup.py kh_fetch.py kh_word.py kh_switch.py kh_guide_exam.py kh_owner.py kh_key.py guide-exam.json raw_inventory.py solutions.json; do
    [ -f "$DIR/$f" ] && cp -p "$DIR/$f" "$OLDV/"
    cp "$SRC/$f" "$DIR/$f"
  done
  cp "$SRC/../public/foundry-app/guide-pack.json" "$SRC/../public/foundry-app/guide-pack-zh.json" "$DIR/"
  echo "Installed the bridge from $SRC (old files in $OLDV)"
fi
# The old Excel format (.xls) needs one small reader. Without it those files are skipped and said so.
AV="/Volumes/AI_DATA/apps/agent-server/venv/bin/python"
[ -x "$AV" ] && { "$AV" -c "import xlrd" 2>/dev/null || "$AV" -m pip install -q xlrd==2.0.2 || echo "xlrd could not be installed. Old .xls files stay unread."; }
LABEL="com.macllp.knowledgehub-bridge"
LA="$HOME/Library/LaunchAgents"
LOG="/Volumes/AI_DATA/logs/knowledgehub-bridge.log"
mkdir -p "$DIR" /Volumes/AI_DATA/logs "$LA"
if [ ! -f "$ENVF" ]; then
  echo "KH_BRIDGE_TOKEN=$(/usr/bin/openssl rand -hex 24)" > "$ENVF"; chmod 600 "$ENVF"
  echo "Created $ENVF"
fi
set -a; source "$ENVF"; set +a

# A bridge started by the old nohup version of this script: stop it so launchd owns the port.
OLD=$(/usr/sbin/lsof -tiTCP:8790 -sTCP:LISTEN 2>/dev/null || true)
[ -n "$OLD" ] && ! launchctl list | grep -q "$LABEL" && kill $OLD 2>/dev/null && sleep 1

cat > "$LA/$LABEL.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key><string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/python3</string>
        <string>$DIR/knowledgehub_bridge.py</string>
    </array>
    <key>EnvironmentVariables</key>
    <dict>
        <key>KH_BRIDGE_TOKEN</key><string>$KH_BRIDGE_TOKEN</string>
        <key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
    </dict>
    <key>WorkingDirectory</key><string>$DIR</string>
    <key>RunAtLoad</key><true/>
    <key>KeepAlive</key><true/>
    <key>ThrottleInterval</key><integer>15</integer>
    <key>ProcessType</key><string>Background</string>
    <key>StandardOutPath</key><string>$LOG</string>
    <key>StandardErrorPath</key><string>$LOG</string>
</dict>
</plist>
PLIST
chmod 600 "$LA/$LABEL.plist"
launchctl unload "$LA/$LABEL.plist" >/dev/null 2>&1 || true
launchctl load   "$LA/$LABEL.plist" >/dev/null 2>&1 || true
sleep 2
if launchctl list | grep -q "$LABEL" && /usr/bin/curl -fsS -m 3 -H "Authorization: Bearer $KH_BRIDGE_TOKEN" http://127.0.0.1:8790/health >/dev/null; then
  echo "Bridge running under launchd ($LABEL). Restarts on crash and at login. Log: $LOG"
else
  echo "Bridge did not answer on 127.0.0.1:8790. Last log lines:"; tail -n 15 "$LOG" 2>/dev/null || true
fi

TS=$(command -v tailscale 2>/dev/null || true)
[ -z "$TS" ] && [ -x /Applications/Tailscale.app/Contents/MacOS/Tailscale ] && TS=/Applications/Tailscale.app/Contents/MacOS/Tailscale
if [ -n "$TS" ]; then
  if "$TS" status 2>&1 | grep -qi "stopped"; then echo "Starting Tailscale..."; "$TS" up --accept-routes --timeout=40s || echo "Tailscale did not start. Read the message above."; sleep 2; fi
  "$TS" funnel --bg --https=10000 8790 && echo "Funnel: https://$("$TS" status --json | /usr/bin/python3 -c 'import sys,json;print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))'):10000"
  echo; echo "Everything Tailscale serves from this Mac now:"; "$TS" funnel status || true
else
  echo "Tailscale CLI not found; publish 127.0.0.1:8790 yourself."
fi
echo
echo "Vercel env vars for the knowledgehub project:"
echo "  BRIDGE_URL   = the Funnel URL above"
echo "  BRIDGE_TOKEN = the value in $ENVF"
echo "  HUB_PASS     = a password of your choice (turns on login and live triggers)"
