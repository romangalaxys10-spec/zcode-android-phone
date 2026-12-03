#!/usr/bin/env python3
"""adb.py - control a REAL Android device over adb.

Stdlib-only wrapper around the `adb` binary (ANDROID_ADB or PATH).
Wraps: devices, shell, tap, swipe, text, key, screenshot, uitree,
install, packages. Never an emulator tool: this drives a real device.

Safety rails:
  - install refuses without --yes.
  - shell never runs rm/rm -rf without --yes; with --yes the command
    must target only paths under /sdcard.
  - if no device is attached, print wireless-debugging instructions
    instead of crashing.

Exit codes:
  0  ran ok (including an empty device list, which is reported)
  1  bad arguments or refused-for-safety
  2  adb missing, or no device attached
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

WIRED_HELP = """No device attached. To connect:

Wired (USB):
  1. Enable Developer options: Settings > About phone > tap Build number 7 times.
  2. Settings > Developer options > enable USB debugging.
  3. Plug in the USB cable, accept the RSA prompt on the phone.
  4. Re-run: python3 adb.py devices

Wireless (USB debugging via Wi-Fi / Wireless debugging, Android 11+):
  1. Developer options > Wireless debugging > enable.
  2. Pair a device > scan the QR code with the phone, enter the pairing code.
  3. Then: adb connect <ip>:<port>   (the port is shown next to the QR)
  4. Re-run: python3 adb.py devices
"""


def adb_bin():
    return os.environ.get("ANDROID_ADB") or "adb"


def run(args, timeout=60):
    """Run adb (or a direct system command), return (rc, stdout, stderr)."""
    exe = args[0]
    if shutil.which(exe) is None:
        return 127, "", f"{exe} not found on PATH"
    try:
        p = subprocess.run(
            args, capture_output=True, timeout=timeout,
        )
        return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return 124, "", f"{exe} timed out after {timeout}s"
    except FileNotFoundError:
        return 127, "", f"{exe} not found on PATH"


def adb(*args, timeout=60, _bin=None):
    exe = _bin or adb_bin()
    return run([exe, *args], timeout=timeout)


def check_adb(quiet=True):
    rc, out, err = adb("version")
    if rc == 127:
        print(f"ERROR: adb not found. Install Android platform-tools and put "
              f"'adb' on PATH, or set ANDROID_ADB=/path/to/adb.", file=sys.stderr)
        return False
    if rc != 0:
        print(f"ERROR: adb failed: {err.strip()}", file=sys.stderr)
        return False
    if not quiet:
        print(out.strip() or err.strip(), file=sys.stderr)
    return True


def one_device(serial):
    """Resolve which device to use. Returns (serial-or-None, exitcode-or-None)."""
    if serial:
        return serial, None
    rc, out, _ = adb("devices")
    dev = [ln.split()[0] for ln in out.splitlines()[1:]
           if ln.strip() and ln.endswith("device")]
    if not dev:
        print(WIRED_HELP)
        print("(adb is installed; it just sees no device.)", file=sys.stderr)
        return None, 2
    if len(dev) > 1:
        print("ERROR: more than one device attached. Pass --serial:", file=sys.stderr)
        for d in dev:
            print(f"  {d}", file=sys.stderr)
        return None, 1
    return dev[0], None


def cmd_devices(_args):
    rc, out, err = adb("devices")
    if rc == 127:
        print(err, file=sys.stderr)
        return 2
    print(out, end="" if out.endswith("\n") else "\n")
    if err.strip():
        print(err, file=sys.stderr, end="" if err.endswith("\n") else "\n")
    lines = [ln for ln in out.splitlines()[1:] if ln.strip()]
    online = [ln for ln in lines if ln.endswith("device")]
    if not online:
        print(f"\n{len(lines)} device entries, 0 online.")
        print(WIRED_HELP)
    else:
        print(f"\n{len(online)} online device(s):")
        for ln in online:
            print(f"  {ln.split()[0]}")
    return 0


def safe_shell_check(command, yes):
    """Refuse destructive shell commands unless --yes and path-safe."""
    low = command.lower()
    if re.search(r"\brm\b", low):
        if not yes:
            print("REFUSED: `adb shell rm` requires --yes and a path under /sdcard.", file=sys.stderr)
            return False
        for m in re.finditer(r"rm\s+(?:-[A-Za-z]+\s+)*(\S+)", low):
            p = m.group(1).lstrip("'\"")
            if not p.startswith("/sdcard/"):
                print(f"REFUSED: rm target {p!r} is not under /sdcard. Only /sdcard/** may be deleted.", file=sys.stderr)
                return False
    return True


def cmd_shell(args):
    command = " ".join(args.command)
    if not safe_shell_check(command, args.yes):
        return 1
    serial, err = one_device(args.serial)
    if err:
        return err
    adb_args = ["-s", serial, "shell"] if serial else ["shell"]
    rc, out, errout = adb(*adb_args, *command, timeout=args.timeout)
    if rc != 0:
        print(errout.strip() or f"adb shell failed (rc={rc})", file=sys.stderr)
        return rc
    if out.strip():
        print(out, end="" if out.endswith("\n") else "\n")
    return 0


def cmd_tap(args):
    serial, err = one_device(args.serial)
    if err:
        return err
    rc, out, errout = adb(*(["-s", serial] if serial else []),
                          "shell", "input", "tap", str(args.x), str(args.y))
    if rc != 0:
        print(f"tap failed: {errout.strip()}", file=sys.stderr)
        return rc
    print(json.dumps({"ok": True, "action": "tap", "serial": serial, "x": args.x, "y": args.y}))
    return 0


def cmd_swipe(args):
    serial, err = one_device(args.serial)
    if err:
        return err
    cmd = ["input", "swipe", str(args.x1), str(args.y1), str(args.x2), str(args.y2)]
    if args.ms:
        cmd.append(str(args.ms))
    rc, out, errout = adb(*(["-s", serial] if serial else []), "shell", *cmd)
    if rc != 0:
        print(f"swipe failed: {errout.strip()}", file=sys.stderr)
        return rc
    print(json.dumps({"ok": True, "action": "swipe", "serial": serial,
                      "from": [args.x1, args.y1], "to": [args.x2, args.y2], "ms": args.ms}))
    return 0


def cmd_text(args):
    serial, err = one_device(args.serial)
    if err:
        return err
    rc, out, errout = adb(*(["-s", serial] if serial else []),
                         "shell", "input", "text", args.value)
    if rc != 0:
        print(f"text failed: {errout.strip()}", file=sys.stderr)
        return rc
    print(json.dumps({"ok": True, "action": "text", "serial": serial, "typed": args.value}))
    return 0


def cmd_key(args):
    serial, err = one_device(args.serial)
    if err:
        return err
    rc, out, errout = adb(*(["-s", serial] if serial else []),
                          "shell", "input", "keyevent", args.keycode)
    if rc != 0:
        print(f"keyevent failed: {errout.strip()}", file=sys.stderr)
        return rc
    print(json.dumps({"ok": True, "action": "key", "serial": serial, "keycode": args.keycode}))
    return 0


def cmd_screenshot(args):
    serial, err = one_device(args.serial)
    if err:
        return err
    out_path = Path(args.out).expanduser()
    adb_args = ["exec-out", "screencap", "-p"]
    if serial:
        adb_args = ["-s", serial] + adb_args
    rc, data, errout = run([adb_bin(), *adb_args], timeout=120)
    if rc == 127:
        print(errout.strip(), file=sys.stderr)
        return 2
    if rc != 0 or not data:
        print(f"screenshot failed: {errout.strip() or 'empty capture'}", file=sys.stderr)
        return 1
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)
    print(json.dumps({"ok": True, "action": "screenshot", "serial": serial,
                      "path": str(out_path), "bytes": len(data)}))
    return 0


def cmd_uitree(args):
    serial, err = one_device(args.serial)
    if err:
        return err
    base = ["-s", serial] if serial else []
    rc, out, errout = adb(*base, "shell", "uiautomator", "dump", "/sdcard/window_dump.xml", timeout=90)
    if rc != 0:
        print(f"uiautomator dump failed: {errout.strip()}", file=sys.stderr)
        return 1
    rc2, xml, err2 = adb(*base, "exec-out", "cat", "/sdcard/window_dump.xml", timeout=60)
    if rc2 != 0:
        print(f"could not read window_dump.xml: {err2.strip()}", file=sys.stderr)
        return 1
    print(xml)
    rc3, _, _ = adb(*base, "shell", "rm", "/sdcard/window_dump.xml")
    return 0


def cmd_install(args):
    apk = Path(args.apk).expanduser()
    if not apk.is_file():
        print(f"ERROR: apk not found: {apk}", file=sys.stderr)
        return 1
    if not args.yes:
        print(f"REFUSED: installing {apk.name} requires --yes.", file=sys.stderr)
        print("Re-run with: install --apk <path> --yes", file=sys.stderr)
        return 1
    rc, out, errout = adb("install", "-t", str(apk), timeout=300)
    if rc == 127:
        print(errout.strip(), file=sys.stderr)
        return 2
    out_all = out + errout
    ok = "Success" in out_all
    print(out_all.strip())
    return 0 if ok else 1


def cmd_packages(args):
    serial, err = one_device(args.serial)
    if err:
        return err
    base = ["-s", serial] if serial else []
    if args.filter:
        rc, out, errout = adb(*base, "shell", "pm", "list", "packages",
                              "-f", args.filter, timeout=120)
    else:
        rc, out, errout = adb(*base, "shell", "pm", "list", "packages", "-3")
    if rc != 0:
        print(f"pm list failed: {errout.strip()}", file=sys.stderr)
        return rc
    print(out, end="" if out.endswith("\n") else "\n")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="adb.py",
        description="Control a REAL Android device over adb (not an AVD).",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("devices", help="list attached devices; print setup help if empty")

    sh = sub.add_parser("shell", help="run a command on the device")
    sh.add_argument("command", nargs="+", help='command, e.g.: shell -- "getprop ro.build.version.release"')
    sh.add_argument("--serial", help="device serial (required when >1 device)")
    sh.add_argument("--yes", action="store_true",
                   help="allow rm only for paths under /sdcard")
    sh.add_argument("--timeout", type=int, default=60, help="seconds (default 60)")

    t = sub.add_parser("tap", help="tap at X Y")
    t.add_argument("x", type=int)
    t.add_argument("y", type=int)
    t.add_argument("--serial", help="device serial")

    sw = sub.add_parser("swipe", help="swipe from X1 Y1 to X2 Y2")
    sw.add_argument("x1", type=int)
    sw.add_argument("y1", type=int)
    sw.add_argument("x2", type=int)
    sw.add_argument("y2", type=int)
    sw.add_argument("ms", type=int, nargs="?", default=None, help="duration in ms")
    sw.add_argument("--serial", help="device serial")

    tx = sub.add_parser("text", help="type text into the focused field")
    tx.add_argument("value")
    tx.add_argument("--serial", help="device serial")

    k = sub.add_parser("key", help="send a keyevent (HOME, BACK, ENTER, KEYCODE_*)")
    k.add_argument("keycode")
    k.add_argument("--serial", help="device serial")

    sc = sub.add_parser("screenshot", help="grab a PNG with screencap -p")
    sc.add_argument("--out", required=True, help="output .png path")
    sc.add_argument("--serial", help="device serial")

    ut = sub.add_parser("uitree", help="uiautomator dump + cat of window_dump.xml")
    ut.add_argument("--serial", help="device serial")

    in_ = sub.add_parser("install", help="install an APK (requires --yes)")
    in_.add_argument("--apk", required=True, help="path to the .apk")
    in_.add_argument("--yes", action="store_true", help="actually install")

    pk = sub.add_parser("packages", help="list packages (default: third-party)")
    pk.add_argument("--filter", default=None, help="substring / regex filter for pm list -f")
    pk.add_argument("--serial", help="device serial")

    args = p.parse_args(argv)
    if check_adb() is False and args.cmd not in ("devices",):
        return 2
    handlers = {
        "devices": cmd_devices,
        "shell": cmd_shell,
        "tap": cmd_tap,
        "swipe": cmd_swipe,
        "text": cmd_text,
        "key": cmd_key,
        "screenshot": cmd_screenshot,
        "uitree": cmd_uitree,
        "install": cmd_install,
        "packages": cmd_packages,
    }
    return handlers[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
