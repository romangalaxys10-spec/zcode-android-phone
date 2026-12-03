---
name: android-phone
description: Control a REAL Android phone over adb: tap, type, swipe, keyevents, screenshots, UI tree, APK install, package listing. Use when the user asks to act on their physical Android device (open an app, read the screen, test on device). Not the android-emulator plugin (that one drives AVDs). Verify devices first; screenshot before you tap.
---

# Android Phone

Port of the AntiGem Android MCP preset ("Android: Tap, type & read this
phone", user_docs/09). Different from the `android-emulator` plugin,
which drives an AVD. This one drives a real device over `adb`.

Not a Termux fork. The phone runs stock Android; nothing from AntiGem
is required on the phone.

## Prerequisite check (always first)

```bash
python3 scripts/adb.py devices
```

- If adb is missing: script prints install instructions. Stop.
- If 0 devices: script prints wired (USB debugging) and wireless
  (Android 11+ Wireless debugging / `adb connect`) setup steps. Ask the
  user to connect, then re-run.
- If 1 device: proceed; no `--serial` needed.
- If more than 1: every command after must carry `--serial S`.

## Command recipe

Act in this order so the agent can see before it acts:

1. `screenshot --out /tmp/shot.png` then Read the PNG.
2. `uitree` (prints the `uiautomator` XML; gives resource-ids and
   bounds for taps).
3. `tap X Y` (center of the bounds you found in step 2).
4. Re-screenshot to confirm the effect.

Full script reference:

```bash
python3 scripts/adb.py devices
python3 scripts/adb.py shell -- "dumpsys window | grep mCurrentFocus"
python3 scripts/adb.py tap 540 1200 --serial S
python3 scripts/adb.py swipe 540 1800 540 600 300 --serial S
python3 scripts/adb.py text "hello" --serial S
python3 scripts/adb.py key HOME --serial S        # or BACK, ENTER, KEYCODE_APP_SWITCH
python3 scripts/adb.py screenshot --out /tmp/shot.png --serial S
python3 scripts/adb.py uitree --serial S
python3 scripts/adb.py install --apk /path/app.apk --yes
python3 scripts/adb.py packages --filter com.example
```

## Hard rules

1. One device, or an explicit `--serial`. Never guess between two
   devices.
2. `install` never runs without `--yes`. Confirm the apk path exists
   first.
3. `shell` never runs `rm` without `--yes`, and even then only for
   paths under `/sdcard/`.
4. Screenshot before every tap; the UI tree before any coordinate.
5. `uitree` cleans up `/sdcard/window_dump.xml` after printing.

## Output format

Action commands print one JSON line:
`{"ok": true, "action": "tap", "serial": "S", "x": 540, "y": 1200}`.
`screenshot` reports the byte count and path. `uitree` prints raw XML.

## Honest limits

- Coordinates come from the device's physical pixels; the uitree
  bounds are in the same space, so they match.
- `uiautomator dump` fails on some system-secure screens (login,
  banking apps marked secure). That shows up as an empty tree; say so.
- This plugin cannot see inside a closed app's memory; it only drives
  the UI.

Exit codes: 0 ok (an empty device list is still 0, with setup help),
1 bad args or refused-for-safety, 2 adb missing or no device.
