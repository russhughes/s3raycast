"""Launch The Sunless Vault with the desktop SDL2 build from the project root."""
import os
import sys

# Keep desktop/ first so board drivers in the project root cannot shadow it.
sys.path.insert(1, ".")
from raycast_examples import vault

home = os.getenv("USERPROFILE" if sys.platform == "win32" else "HOME") or "."
vault.SAVE = home + "/.s3raycast-vault"
vault.main(scale=1)
