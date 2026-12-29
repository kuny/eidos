#!/bin/sh
set -eu
test "$(uname -s)" = Darwin
app=work/m3b/Probe.app
mkdir -p "$app/Contents/MacOS"
mkdir -p "$app/Contents/Resources"
cp tests/m3b/Info.plist "$app/Contents/Info.plist"
xcrun clang -Wall -Wextra -Werror tests/m3b/probe.c -o work/m3b/control
xcrun clang -Wall -Wextra -Werror tests/m3b/launch.c -o "$app/Contents/Resources/launch"
cp work/m3b/control "$app/Contents/MacOS/Probe"
codesign -f -s - --entitlements tests/m3b/entitlements.plist "$app"
codesign --verify --strict "$app"
