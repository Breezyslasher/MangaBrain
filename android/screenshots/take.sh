#!/usr/bin/env bash
# Screenshots of the Android app in the emulator, against
# ios/screenshots/mock_server.py on the host (10.0.2.2 from the emulator).
# The screen size and density are switched with `wm` to stand in for a
# phone, an unfolded foldable in landscape (with a large font, as many
# people set one), and a landscape tablet.
# Usage: take.sh <debug apk> <out dir>
set -uo pipefail
APK="$1"
OUT="$2"
PKG=io.github.breezyslasher.mangabrain
mkdir -p "$OUT"

adb wait-for-device
adb install -r "$APK"
# The emulator's launcher is slow to start on a CI runner, and its "isn't
# responding" dialog landed over every shot. Hide system error dialogs.
adb shell settings put global hide_error_dialogs 1
adb shell settings put secure anr_show_background 0

# Point the debug build at the mock server: its SharedPreferences file,
# written through run-as (debug builds are debuggable).
prefs=$(mktemp)
cat > "$prefs" <<'XML'
<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
    <string name="server_url">http://10.0.2.2:8009/</string>
</map>
XML
adb push "$prefs" /data/local/tmp/mangabrain.xml >/dev/null
adb shell "run-as $PKG mkdir -p shared_prefs"
adb shell "run-as $PKG cp /data/local/tmp/mangabrain.xml shared_prefs/mangabrain.xml"

link() {  # opens a mangabrain:// link (deep links, docs/DEEPLINKS.md)
  adb shell "am start -W -a android.intent.action.VIEW -d '$1' $PKG" >/dev/null
}

shoot() {  # file name, link
  link "$2"
  sleep 9
  adb shell am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS >/dev/null 2>&1
  adb exec-out screencap -p > "$OUT/$1.png"
  echo "took $1"
}

screen() {  # tag, size or reset, density or reset, font scale
  adb shell wm size "$2"
  adb shell wm density "$3"
  adb shell settings put system font_scale "$4"
  adb shell am force-stop "$PKG"
  sleep 2
  # A cold start first, to load the settings and warm the cover cache.
  link "mangabrain://discover"
  sleep 8
  shoot "$1-1-browse" "mangabrain://browse"
  shoot "$1-2-seed" "mangabrain://title/1"
  shoot "$1-3-filters" "mangabrain://filters"
  shoot "$1-4-settings" "mangabrain://settings"
}

screen phone reset reset 1.0
screen fold8 2000x1510 408 1.15
screen fold-landscape 2208x1840 420 1.3
screen tablet-landscape 2560x1600 320 1.0
ls -la "$OUT"
