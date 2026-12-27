"""Start the campaign using its own Xbox driver on the T-Display-S3."""
from . import s3pad, vault

vault.s3pad = s3pad
main = vault.main
