"""
Color utilities for MIDI Captain firmware.

Provides color conversion functions for LEDs and display.
Colors are always specified as hex strings (#RRGGBB, 0xRRGGBB, RRGGBB)
or the special keyword "off". Named color strings are no longer supported.
"""

# Special sentinel tuples (kept as module-level constants for callers)
_WHITE = (255, 255, 255)
_OFF   = (0, 0, 0)

DEFAULT_DIM_FACTOR = 0.15
_dim_factor = DEFAULT_DIM_FACTOR


def _normalize_dim_factor(factor):
    """Normalize dim factor to a safe float in [0.0, 1.0]."""
    try:
        value = float(factor)
    except (TypeError, ValueError):
        return DEFAULT_DIM_FACTOR
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return value


def set_dim_factor(factor):
    """Set global dim factor used by dim_color() when factor is omitted."""
    global _dim_factor
    _dim_factor = _normalize_dim_factor(factor)


def get_dim_factor():
    """Return the currently configured global dim factor."""
    return _dim_factor


def parse_hex_color(value):
    """Parse #RRGGBB / 0xRRGGBB / RRGGBB into an RGB tuple.

    Returns:
        (r, g, b) tuple, or None when the value is not a valid 6-digit hex color.
    """
    if not isinstance(value, str):
        return None

    s = value.strip()
    if s.startswith("#"):
        s = s[1:]
    elif s[:2].lower() == "0x":
        s = s[2:]

    if len(s) != 6:
        return None

    try:
        n = int(s, 16)
    except ValueError:
        return None

    return ((n >> 16) & 0xFF, (n >> 8) & 0xFF, n & 0xFF)


def get_color(value):
    """Get RGB tuple from a hex color string, with fallback to white.

    Args:
        value: Hex color string (#RRGGBB, 0xRRGGBB, RRGGBB) or "off"

    Returns:
        RGB tuple (r, g, b) with values 0-255
    """
    if not isinstance(value, str):
        return _WHITE

    if value.lower() == "off":
        return _OFF

    parsed = parse_hex_color(value)
    return parsed if parsed is not None else _WHITE


def dim_color(rgb, factor=None):
    """Return a dimmed version of an RGB color.

    Args:
        rgb: RGB tuple (r, g, b)
        factor: Brightness factor (0.0-1.0), default global dim factor

    Returns:
        Dimmed RGB tuple
    """
    if factor is None:
        factor = _dim_factor
    else:
        factor = _normalize_dim_factor(factor)
    return tuple(int(c * factor) for c in rgb)


def rgb_to_hex(rgb):
    """Convert RGB tuple to hex integer for display.

    Args:
        rgb: RGB tuple (r, g, b)

    Returns:
        Integer in 0xRRGGBB format
    """
    return (rgb[0] << 16) | (rgb[1] << 8) | rgb[2]


def get_off_color(color_rgb, off_mode="dim", dim_factor=None):
    """Get the color to use when button is off.

    Args:
        color_rgb: The button's on-state RGB color
        off_mode: "dim" for dimmed color, "off" for completely off
        dim_factor: Optional per-call dim factor override

    Returns:
        RGB tuple for the off state
    """
    if off_mode == "off":
        return _OFF
    return dim_color(color_rgb, dim_factor)


def get_off_color_for_display(color_rgb, off_mode="dim", dim_factor=None):
    """Get the color to use for display labels when button is off.

    Labels should always be visible regardless of off_mode setting.

    Args:
        color_rgb: The button's on-state RGB color
        off_mode: Ignored - labels always show dim for visibility
        dim_factor: Optional per-call dim factor override

    Returns:
        RGB tuple for the off state (always dimmed for visibility)
    """
    # Always return dim color to keep labels visible on display
    return dim_color(color_rgb, dim_factor)


def compute_keytimes_led_color(short_color, short_dim, long_color, long_dim, button_color=None, dim_factor=None):
    """Resolve the LED color for a mode: "keytimes" button per the two-layer render rule.

    Render rule:
      - short_color == "off"         -> LED off (short is a kill switch)
      - long_color set (not "off")   -> LED = long_color (decoration over primary)
      - short_color set              -> LED = short_color
      - button_color set             -> LED = button_color (fallback when all entries inherit)
      - else                         -> LED off

    The 'dim' flag on whichever layer wins applies via dim_color() (15% brightness).

    Args:
        short_color: hex color string from short cycle layer, or None if unset
        short_dim: True to render short layer at reduced brightness
        long_color: hex color string from long cycle layer, or None if unset
        long_dim: True to render long layer at reduced brightness
        button_color: button-level hex color string used as fallback
        dim_factor: Optional brightness override

    Returns:
        RGB tuple (r, g, b) with values 0-255
    """
    if short_color == "off":
        return _OFF
    if long_color and long_color != "off":
        rgb = get_color(long_color)
        if long_dim:
            rgb = dim_color(rgb, dim_factor)
        return rgb
    if short_color:
        rgb = get_color(short_color)
        if short_dim:
            rgb = dim_color(rgb, dim_factor)
        return rgb
    if button_color:
        rgb = get_color(button_color)
        if short_dim or long_dim:
            rgb = dim_color(rgb, dim_factor)
        return rgb
    return _OFF
