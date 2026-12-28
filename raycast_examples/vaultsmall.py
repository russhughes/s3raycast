"""Eight-pixel fixed-width font for compact Sunless Vault panels."""
from . import vaultart

WIDTH = HEIGHT = 8
FIRST, LAST = vaultart.FIRST, vaultart.LAST


def compact():
    """Recover one bit per original pixel from the doubled campaign font.

    Returns:
        Packed eight-pixel rows for the s3lcd bitmap font API.
    """
    src = vaultart.FONT
    out = bytearray()
    for i in range(0, len(src), 4):
        bits = (src[i] << 8) | src[i + 1]
        row = 0
        for shift in range(15, 0, -2):
            row = row * 2 + ((bits >> shift) & 1)
        out.append(row)
    return out


FONT = compact()
