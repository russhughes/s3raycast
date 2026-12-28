"""Compact Xbox symbols derived from the campaign's Kenney button masks."""
from . import vaultbuttons

WIDTH = HEIGHT = 16
FIRST, LAST = vaultbuttons.FIRST, vaultbuttons.LAST


def compact():
    """Reduce the 32-pixel button font to half size by sampling 2x2 blocks.

    Returns:
        Packed 16-pixel glyph rows for s3lcd.
    """
    src = vaultbuttons.FONT
    out = bytearray()
    for i in range(0, len(src), 8):
        row = 0
        for x in range(0, 32, 2):
            a = (src[i + x // 8] >> (6 - x % 8)) & 3
            b = (src[i + x // 8 + 4] >> (6 - x % 8)) & 3
            count = (a & 1) + (a >> 1) + (b & 1) + (b >> 1)
            row = row * 2 + (count >= 3)
        out.extend(bytes((row >> 8, row & 255)))
    return out


FONT = compact()
