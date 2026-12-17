"""
MIDI Captain boot.py

Runs once at device power-on/reset, before code.py.

CRITICAL: Autoreload is DISABLED for rock-solid live performance.
The device must NEVER reset unexpectedly during a gig. File changes
on the USB drive will not trigger reloads.

USB DRIVE — two modes, controlled by config.json:

  Performance Mode (default, dev_mode: false):
    Drive is hidden unless Switch 1 is held during boot.
    - Hold switch 1 (top-left) while powering on → USB drive appears
    - Release switch and reboot normally → USB hidden again

  Development Mode (dev_mode: true):
    Drive always mounts on boot — no switch needed.
    Convenient when iterating on firmware locally.

To reload after config/code changes:
- Send Ctrl+D over serial console
- Or power-cycle the device
"""

import board
import digitalio
import microcontroller
import storage
import supervisor
import time


def _dbg(msg):
    """Best-effort debug logger for serial console during boot."""
    try:
        print("[BOOT DBG] " + str(msg))
    except Exception:
        pass


_dbg("boot.py start")

# NVM byte 0 — "boot in progress" flag. Set to 1 here; code.py clears it
# to 0 once init reaches steady state (just before the main loop). If we
# read 1 on entry, the previous boot didn't complete — diagnose by
# compile-checking code.py below.
_BOOT_FLAG_BYTE = 0
_prev_boot_crashed = microcontroller.nvm[_BOOT_FLAG_BYTE] == 1
microcontroller.nvm[_BOOT_FLAG_BYTE] = 1

# DISABLED for live performance stability - no unexpected resets
# CP 7.x uses supervisor.disable_autoreload(), not runtime.autoreload
supervisor.disable_autoreload()

# Load config settings needed at boot time (drive name, dev mode, HID enable).
# boot.py runs before normal module search paths are established,
# so we add /core to sys.path explicitly.
usb_drive_name = "MIDICAPTAIN"  # Default fallback
dev_mode = False                # Default: performance mode
hid_enabled = False             # Default: HID not enabled
try:
    import sys
    sys.path.insert(0, "/core")
    from config import load_config, get_usb_drive_name, get_dev_mode

    cfg = load_config("/config.json")
    dev_mode = get_dev_mode(cfg)
    usb_drive_name = get_usb_drive_name(cfg)

    # Enable USB HID only if at least one button uses type="hid".
    # This keeps the USB descriptor clean for MIDI-only setups.
    hid_enabled = any(btn.get("type") == "hid" for btn in cfg.get("buttons", []))
    if "usb_hid_enabled" in cfg:
        hid_enabled = bool(cfg.get("usb_hid_enabled"))
    _dbg("config loaded: dev_mode=" + str(dev_mode) + ", hid_enabled=" + str(hid_enabled))
except Exception as e:
    # If config fails to load, use safe defaults (performance mode, no HID)
    _dbg("config load failed: " + str(e))
    pass

# Performance mode: replace _dbg with a no-op to eliminate string-building cost.
if not dev_mode:
    def _dbg(msg):  # noqa: F811
        pass

# Compile-check code.py — only when the previous boot didn't complete.
# Healthy boots skip this entirely (compile() of ~1300-line code.py costs
# hundreds of ms). A SyntaxError in code.py leaves the device with a
# blank screen and no obvious failure signal — silent brick. On the
# *next* boot after such a crash, we land here, leave USB drive at
# CircuitPython's default (enabled, since we haven't called
# disable_usb_drive yet), and blink red SOS on NeoPixel 0 forever. User
# reads the error over serial, edits code.py via USB drive, power-cycles.
# Some CircuitPython builds do not expose compile(); in that case, skip
# this optional syntax check to keep boot robust.
_can_compile = True
try:
    compile
except NameError:
    _can_compile = False

try:
    if _prev_boot_crashed and _can_compile:
        with open("/code.py") as _f:
            compile(_f.read(), "code.py", "exec")
except SyntaxError as _e:
    print(f"💀 code.py SyntaxError: {_e}")
    print("   USB drive enabled. Fix code.py via the drive and power-cycle.")
    import neopixel
    _pixels = neopixel.NeoPixel(board.GP7, 1, brightness=0.3, auto_write=True)
    _SHORT = 0.2
    _LONG = 0.6
    _GAP = 0.2
    _MSG_GAP = 1.5
    _RED = (255, 0, 0)
    _OFF = (0, 0, 0)
    # SOS = ... --- ... (3 short, 3 long, 3 short)
    _PATTERN = (_SHORT, _SHORT, _SHORT, _LONG, _LONG, _LONG, _SHORT, _SHORT, _SHORT)
    while True:
        for _dur in _PATTERN:
            _pixels[0] = _RED
            time.sleep(_dur)
            _pixels[0] = _OFF
            time.sleep(_GAP)
        time.sleep(_MSG_GAP)

# Configure USB CDC profile before USB is initialized.
try:
    import usb_cdc
    if hasattr(usb_cdc, "enable"):
        usb_cdc.enable(console=True, data=False)
        if dev_mode:
            print("🧭 USB CDC configured (console=True, data=False)")
except Exception as e:
    print(f"⚠️  USB CDC config failed: {e}")

# Enable/disable USB HID before USB is initialized.
try:
    import usb_hid
    if hid_enabled:
        usb_hid.enable((usb_hid.Device.KEYBOARD, usb_hid.Device.MOUSE))
        if dev_mode:
            print("🎹 USB HID enabled (keyboard + mouse)")
    else:
        if hasattr(usb_hid, "disable"):
            usb_hid.disable()
except Exception as e:
    print(f"⚠️  USB HID config failed: {e}")

# Ensure USB MIDI interface is visible to the host.
try:
    import usb_midi
    _midi_enable_called = False
    if hasattr(usb_midi, "enable"):
        try:
            usb_midi.enable()
            _midi_enable_called = True
        except Exception as _e:
            print(f"⚠️  USB MIDI enable failed: {_e}")

    _ports = getattr(usb_midi, "ports", ())
    if len(_ports) < 2:
        print("⚠️  USB MIDI ports unavailable (no MIDI endpoint)")
    elif dev_mode:
        print("🎵 USB MIDI enabled" if _midi_enable_called else "🎵 USB MIDI ports detected")
except Exception as e:
    print(f"⚠️  USB MIDI init failed: {e}")

# LCD stack diagnostics and file checks — dev mode only.
# Skipped in performance mode to avoid unnecessary imports and file I/O.
if dev_mode:
    try:
        import displayio
        _dbg("displayio import OK")
    except Exception as e:
        _dbg("displayio import FAIL: " + str(e))

    try:
        import busio
        _dbg("busio import OK")
    except Exception as e:
        _dbg("busio import FAIL: " + str(e))

    try:
        import adafruit_st7789
        _dbg("adafruit_st7789 import OK")
    except Exception as e:
        _dbg("adafruit_st7789 import FAIL: " + str(e))

    for _p in (
        "/lib/adafruit_st7789.mpy",
        "/fonts/PTSans-Regular-20.pcf",
        "/fonts/PTSans-NarrowBold-54.pcf",
        "/wallpaper/wp1.bmp",
    ):
        try:
            with open(_p, "rb"):
                _dbg("file exists: " + _p)
        except Exception:
            _dbg("file missing: " + _p)

# Check if user is holding a switch during boot.
# DUO2/ONE1 use GP11 (KEY0) because GP1 is a DIP switch on those devices.
# All other devices use GP1 (switch 1).
# With pull-up: LOW (False) = pressed, HIGH (True) = not pressed.
boot_switch_pin = board.GP1
try:
    _device = cfg.get("device", "") if cfg else ""
    if _device in ("duo2", "one1"):
        boot_switch_pin = board.GP11
except Exception:
    pass

switch_1 = digitalio.DigitalInOut(boot_switch_pin)
switch_1.direction = digitalio.Direction.INPUT
switch_1.pull = digitalio.Pull.UP
time.sleep(0.05)  # Allow pull-up to stabilize before reading

switch_held = not switch_1.value          # True when switch is pressed
enable_usb_drive = dev_mode or switch_held  # dev_mode overrides switch gate
_dbg("switch held=" + str(switch_held) + ", enable_usb_drive=" + str(enable_usb_drive))


# Sanity-check critical runtime files so partial copy mistakes are visible.
# If anything essential is missing, force USB drive on so files can be fixed.
_required_files = (
    "/boot.py",
    "/code.py",
    "/config.json",
    "/core/boot_logic.py",
    "/core/firmware.py",
    "/core/config.py",
    "/core/button.py",
    "/core/colors.py",
    "/core/hid.py",
    "/devices/std10.py",
    "/devices/mini6.py",
    "/devices/nano4.py",
    "/devices/duo2.py",
    "/devices/one1.py",
    "/lib/adafruit_midi/__init__.mpy",
)


def _file_exists(path):
    # Check both .py and .mpy
    paths = [path]
    if path.endswith(".py"):
        paths.append(path.replace(".py", ".mpy"))
    
    for p in paths:
        try:
            with open(p, "rb"):
                return True
        except Exception:
            pass
    return False


_missing = []
if dev_mode:
    _missing = [p for p in _required_files if not _file_exists(p)]
    if _missing:
        print("⚠️  Incomplete firmware copy detected. Missing:")
        for _p in _missing:
            print(f"   - {_p}")
        print("   USB drive forced ON for recovery copy.")
        enable_usb_drive = True


# CRITICAL: disable_usb_drive() must be called BEFORE any USB initialization.
# Always check the disable condition first; remount() would initialize USB.
if not enable_usb_drive:
    try:
        storage.disable_usb_drive()
        # Only print in dev_mode; serial not useful in performance mode
        if dev_mode:
            print("🔒 USB drive disabled (hold switch 1 during boot to enable)")
    except Exception as e:
        print(f"⚠️  USB disable failed: {e}")

# If USB is enabled, apply the custom drive label.
# This runs AFTER the disable check so USB only initializes when needed.
if enable_usb_drive:
    mode_label = "DEV MODE" if dev_mode else "switch held"
    print(f"🔓 USB DRIVE ENABLED as '{usb_drive_name}' ({mode_label})")
    if not dev_mode:
        print("   Release switch and reboot to hide drive")
    try:
        # readonly=True: CircuitPython is read-only, USB host has write access
        # (needed so the host can edit config files on the device)
        storage.remount("/", readonly=True, label=usb_drive_name)
    except TypeError:
        # CircuitPython 7.x doesn't support label=; skip remount so the USB
        # host retains default write access
        pass
    except Exception as e:
        print(f"⚠️  Drive label warning: {e}")

# Clean up - switch will be available again in code.py
switch_1.deinit()
_dbg("boot.py end")
