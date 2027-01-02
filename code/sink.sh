#!/bin/bash
# sink.sh: run vanitas on its own Mac mini (plugged in), for good. The spring and the screen start at login and come back if they stop.
#   bash code/sink.sh install     start now and at every login (needs Google Chrome in /Applications; asks for the
#                                 password once, to keep the Mac awake and start it again after a power cut)
#   bash code/sink.sh spring      on any other Mac: only the spring, public, now and at every login. No screen, no
#                                 password, no setting changed. At login, not at power-on: a Mac at its login screen has no water
#   bash code/sink.sh status      is it running? the last lines the spring wrote
#   bash code/sink.sh restart     stop and start both
#   bash code/sink.sh remove      stop, and no longer start at login
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$(pwd); PY="$ROOT/.venv/bin/python"; LA="$HOME/Library/LaunchAgents"; LOG="$HOME/Library/Logs/vanitas"
SPRING=vanitas.veritas.spring; SCREEN=vanitas.veritas.screen
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
mkdir -p "$LA" "$LOG"

plist() {  # label, then the program and its arguments
  local label=$1; shift
  { echo '<?xml version="1.0" encoding="UTF-8"?>'
    echo '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">'
    echo "<plist version=\"1.0\"><dict><key>Label</key><string>$label</string><key>ProgramArguments</key><array>"
    for a in "$@"; do printf '<string>%s</string>' "$(printf '%s' "$a" | sed 's/&/\&amp;/g')"; done
    echo "</array><key>RunAtLoad</key><true/><key>KeepAlive</key><true/><key>ThrottleInterval</key><integer>${THROTTLE:-10}</integer>"
    # launchd's own PATH is bare: the agent gets this shell's, so the tools found at install are the tools it finds
    echo "<key>EnvironmentVariables</key><dict><key>PATH</key><string>$(printf '%s' "$PATH" | sed 's/&/\&amp;/g; s/</\&lt;/g')</string></dict>"
    echo "<key>WorkingDirectory</key><string>$ROOT</string>"
    echo "<key>StandardOutPath</key><string>$LOG/$label.log</string><key>StandardErrorPath</key><string>$LOG/$label.log</string>"
    echo "</dict></plist>"; } > "$LA/$label.plist"
}

spring_agent() {  # the spring's agent, kept awake with caffeinate's flags in $1: public, its log kept under a cap by the spring itself
  # (--log), with any more of the spring's own flags after $1. Started at most once in two minutes: a spring that dies while its
  # model loads is not loaded again at once.
  local awake=$1; shift
  THROTTLE=120 plist $SPRING /usr/bin/caffeinate "$awake" "$PY" code/spring.py --public --log "$LOG/$SPRING.log" "$@"
}

load() {  # start each agent now and at every login; one that is running is stopped first, and given half a minute to be gone
  local l i
  for l in "$@"; do
    launchctl bootout gui/$(id -u)/$l 2>/dev/null || true   # it may answer that the stop is still under way: wait either way
    for i in $(seq 30); do launchctl print gui/$(id -u)/$l >/dev/null 2>&1 || break; sleep 1; done
    launchctl bootstrap gui/$(id -u) "$LA/$l.plist"
  done
}

case "${1:-}" in
  install)
    [ -x "$PY" ] || { echo "Run bash code/setup_sink.sh first."; exit 1; }
    [ -x "$CHROME" ] || { echo "Install Google Chrome into /Applications first."; exit 1; }
    mkdir -p spring_feed; [ -s spring_feed/key ] || "$PY" -c "import secrets; print(secrets.token_urlsafe(18))" > spring_feed/key
    KEY=$(tr -d '[:space:]' < spring_feed/key)   # the same key the spring reads: only this screen may send the camera's frame
    URL="http://127.0.0.1:8770/sync.html?spring=feed/&sink&camera&key=$KEY"
    sudo pmset -a sleep 0 disksleep 0 autorestart 1   # never sleep; power back on by itself when the power returns
    spring_agent -dims --faces                    # the screen's page sends the camera's frame: its spring loads the face adapter
    plist $SCREEN /bin/bash -c "until curl -sf http://127.0.0.1:8770/feed/now.json >/dev/null || curl -sf http://127.0.0.1:8770/ >/dev/null; do sleep 2; done; exec \"$CHROME\" --kiosk --noerrdialogs --disable-session-crashed-bubble --disable-infobars --no-first-run --autoplay-policy=no-user-gesture-required --use-fake-ui-for-media-stream --user-data-dir=\"$HOME/.vanitas-chrome\" \"$URL\""
    load $SPRING $SCREEN
    echo "Installed. The screen opens when the spring answers (about a minute). Logs: $LOG"
    echo "Last step, by hand: System Settings > Users & Groups > Automatically log in as this user (FileVault must be off)." ;;
  spring)
    [ -x "$PY" ] || PY=$(command -v python3) || { echo "python3 not found."; exit 1; }   # no venv of the sink's: this shell's python3, by its full path
    "$PY" -c "import importlib.util as u, sys; sys.exit(any(u.find_spec(m) is None for m in ('torch', 'diffusers')))" \
      || { echo "$PY has no torch and diffusers: run bash code/setup_sink.sh first."; exit 1; }
    "$PY" -c "import sys; sys.path.insert(0, 'code'); import spring; sys.exit(not spring.tool('cloudflared'))" \
      || { echo "cloudflared not found, so the spring could not be public: run bash code/setup_sink.sh first."; exit 1; }
    spring_agent -i; load $SPRING
    echo "Installed: the spring starts now, at every login, and again whenever it stops. Its log: $LOG/$SPRING.log"
    echo "It starts at login, not at power-on: after a restart the water waits until someone logs in." ;;
  status)
    for l in $SPRING $SCREEN; do launchctl print gui/$(id -u)/$l 2>/dev/null | grep -E '^\s*(state|pid) =' | sed "s/^/$l: /" || echo "$l: not installed"; done
    tail -n 5 "$LOG/$SPRING.log" 2>/dev/null || true ;;
  restart)
    n=0; for l in $SPRING $SCREEN; do if launchctl print gui/$(id -u)/$l >/dev/null 2>&1; then launchctl kickstart -k gui/$(id -u)/$l; n=$((n + 1)); fi; done
    if [ $n -gt 0 ]; then echo "Restarted."; else echo "Nothing to restart: not installed."; exit 1; fi ;;
  remove)
    for l in $SPRING $SCREEN; do launchctl bootout gui/$(id -u)/$l 2>/dev/null || true; rm -f "$LA/$l.plist"; done; echo "Removed." ;;
  *) sed -n '2,9p' "$0" ;;
esac
