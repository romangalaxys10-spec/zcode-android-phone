# Android Phone

Drive a real Android phone over `adb`: tap, type, read the screen, install.

> **Attribution**: ports the AntiGem "Android: Tap, type & read this
> phone" MCP preset (user_docs/09). Not a Termux fork, and AntiGem is
> not required on the phone; this works with any Android device over
> USB or Wireless debugging. Different from the `android-emulator`
> plugin, which drives an AVD.

## Why

Agents can test their own apps on a real device but only if they can
touch it. The usual path is copy-pasting raw `adb shell input tap`
lines, guessing coordinates, and reinstalling APKs by hand. This
plugin wraps the whole loop behind one stdlib script with safety rails
(installs and deletions are refused until `--yes`, rm only under
`/sdcard`), so the agent can see the screen, find the element, tap it,
and confirm.

## How it works

| Piece | What it does |
|-------|--------------|
| `devices` | list attached devices; print USB/Wireless-debugging setup steps when empty |
| `shell` | run a command; refuses `rm` without `--yes` and any rm outside `/sdcard` |
| `tap` / `swipe` / `text` / `key` | `input tap`, `input swipe`, `input text`, `input keyevent` |
| `screenshot` | `exec-out screencap -p` to a local PNG |
| `uitree` | `uiautomator dump` + `cat window_dump.xml`; prints the XML, cleans up |
| `install` | `adb install -t`, always requires `--yes` |
| `packages` | `pm list packages` (third-party by default, or `--filter` with `-f`) |

Workflow baked into the skill: `screenshot` to see, `uitree` to find
element bounds, `tap` the center, re-screenshot to confirm.

## Install

Option A, self-installable marketplace:

1. This folder is already under `~/.zcode/workspace/default/plugins/android-phone`.
2. Plugin Marketplace, Add, Add Plugin Marketplace, paste that folder path, Install.

Option B, manual: copy the folder into your ZCode `plugins/` directory.

## Try it

```bash
/android-phone devices
/android-phone tap 540 1200
/android-phone screenshot --out /tmp/phone.png
```

Expected: a device list (with setup help if empty), then a JSON
`{"ok": true, "action": "tap", ...}`, then a PNG at `/tmp/phone.png`.

## Requirements

- `adb` on PATH, or set `ANDROID_ADB=/path/to/adb`
- One device: USB debugging, or Wireless debugging (`adb connect ip:port`)
- Python 3 (stdlib only)

## Limits

- `uiautomator` returns an empty tree on secure screens (login, banks).
- Coordinates are in device pixels, same space as the UI tree bounds.
- Refuses `install` and `rm` until `--yes`; rm is only allowed under `/sdcard`.

---

<p align="center">
  <a href="https://z.ai/subscribe?ic=R0K78RJKNW"><img alt="z.ai coding plans - 10% OFF coupon" src="https://img.shields.io/badge/z.ai%20coding%20plans-10%25%20OFF%20coupon-blueviolet" /></a>
  <a href="https://zcode.z.ai/invite/ALWM9JUA"><img alt="Try ZCode free" src="https://img.shields.io/badge/Try%20ZCode-free%20invite-0969da" /></a>
</p>

## License

MIT. See LICENSE.
