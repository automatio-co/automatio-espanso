#!/usr/bin/env bash
# Types the triggers in a text field while the real Espanso runs. Needs Xvfb, openbox, xdotool, python3-tk, scrot and espanso.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=$PWD/out; mkdir -p "$OUT"
export DISPLAY=:77 ESPANSO_CONFIG_DIR=$OUT/config XDG_CONFIG_HOME=$OUT/home
Xvfb :77 -screen 0 1100x700x24 >/dev/null 2>&1 & X=$!
python3 tests/mock.py 8766 "$OUT/calls.log" & M=$!
trap 'kill $M $X 2>/dev/null || true; pkill -f "espanso (daemon|worker)" || true' EXIT
sleep 1; openbox >/dev/null 2>&1 & sleep 1
mkdir -p "$ESPANSO_CONFIG_DIR/config" "$ESPANSO_CONFIG_DIR/match/packages"
echo 'show_notifications: false' > "$ESPANSO_CONFIG_DIR/config/default.yml"
echo 'matches: []' > "$ESPANSO_CONFIG_DIR/match/base.yml"
cp -r package "$ESPANSO_CONFIG_DIR/match/packages/automatio"
sed -i 's#https://automatio.ai/api/v1#http://127.0.0.1:8766/api/v1#' "$ESPANSO_CONFIG_DIR/match/packages/automatio/automatio.py"
python3 tests/field.py "$OUT/text.txt" & sleep 2
espanso --version; espanso match list | head -20
# The daemon is what `espanso start` runs once the welcome window of a first start is closed.
setxkbmap us; espanso daemon >"$OUT/daemon.txt" 2>&1 & sleep 8; espanso status

type_trigger() { # trigger, text for its form (or -), word that must appear, picture
  xdotool search --name "Test field" windowfocus --sync; xdotool key ctrl+a BackSpace; sleep 1
  xdotool type --delay 60 "$1"; sleep 3
  if [ "$2" != - ]; then
    scrot -o "$OUT/$4-form.png"
    xdotool type --delay 30 "$2"; sleep 0.5; xdotool key ctrl+Return
  fi
  for _ in $(seq 30); do grep -q "$3" "$OUT/text.txt" && break; sleep 1; done
  scrot -o "$OUT/$4.png"; echo "--- $1"; cat "$OUT/text.txt"; echo
  grep -q "$3" "$OUT/text.txt"
}
type_trigger :websearch "desk lamps" "save your API key first" no-key
type_trigger :webkey "test-key" "the key is saved" key
type_trigger :websearch "desk lamps" "Result 5 for desk lamps: https://example.com/5" search
type_trigger :webread "example.com" "Text of the page" read
type_trigger :webask "What is the capital of France?" "Paris is the capital" ask
type_trigger :webanswer - "Paris is the capital" answer
echo "all triggers worked"
