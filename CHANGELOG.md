# Changelog

## v0.2.0

- Pair this release with s3lcd_sdl2 v0.2.0. The desktop package file list lives in `desktop/package.txt`.
- Vault waits for held buttons or keys to be released after an interruption. Reconnecting a controller cannot resume play with a held button.
- Desktop display and input adapters take precedence over board drivers in the project root.

- Run the shared Windows and Linux launcher with `desktop/play.py`. The game sources are in `raycast_examples/`.
- Vault now loads `sprites.py` directly. Copy it when updating a board. The Guition benchmark and earlier games are optional for Vault.
- See [ESP32-S3 setup](docs/boards.md) for board builds and the earlier games.

## v0.1.0 — 2026-12-26

Initial release of s3raycast.

- Render textured walls, floors, ceilings and depth-tested sprites from MicroPython.
- Draw to an RGB565 buffer or directly to an s3lcd display. Compare floating-point and fixed-point projection.
- Play Crystal Run on the Unix port or an ESP32-S3 and follow the tutorial to build it from scratch.
- Explore The Sunless Vault with an Xbox controller, three dungeon floors, quests, combat, shops and checkpoints.
- Read the library reference, tutorials, player guide and hardware benchmarks in the offline handbook.
