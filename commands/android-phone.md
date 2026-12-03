---
description: Drive a real Android phone over adb (devices, tap, screenshot, uitree, install)
allowed-tools: Bash, Read, Grep
argument-hint: devices | tap X Y | swipe X1 Y1 X2 Y2 [MS] | text "..." | key KEY | screenshot --out P | uitree | install --apk P [--yes] | packages [--filter F]  (all accept --serial S)
---

Invoke the `android-phone` skill with this input: **$ARGUMENTS**

Empty args: run `devices` first; if none is attached, show the setup
help and stop. `install` without `--yes` is refused; `shell rm` without
`--yes` and a `/sdcard` path is refused.
