# ESP32-S3 setup and earlier games

**Working on a computer only?** Follow the [Unix instructions](tutorial.md#on-a-computer). Everything below in this section is for ESP32-S3 displays.

## Before building for ESP32-S3

At the board’s MicroPython prompt (`>>>`), try `import s3raycast, s3lcd`. If both modules load and the firmware was built with direct display support, skip to [display profiles](#display-profiles).

For a new build, start with these three directories side by side.

```text
projects/
    micropython/    MicroPython source
    s3lcd/          display driver and board definitions
    s3raycast/      this project
```

Use [MicroPython v1.29.0](https://github.com/micropython/micropython/tree/v1.29.0) and [s3lcd v0.12.0](https://github.com/russhughes/s3lcd/tree/v0.12.0). The Xbox driver is needed only for the controller examples.

From the `s3raycast` directory, clone any missing dependencies. Skip a clone command if you already have the matching checkout.

```sh
git clone --branch v1.29.0 --depth 1 https://github.com/micropython/micropython.git ../micropython
git clone --branch v0.12.0 --depth 1 https://github.com/russhughes/s3lcd.git ../s3lcd
```

Activate ESP-IDF 5.5.1, then run `make -C ../micropython/ports/esp32 submodules`. Leave the ESP-IDF component manager enabled so the build can resolve TinyUSB and mDNS.

In a shell on your computer, open the `s3raycast` directory and run **one** of the following builds. Both use `guition.cmake` to include the two native modules and omit optional s3lcd fonts and artwork. The board settings select the hardware. Use a fresh build directory when changing boards or frozen modules. These commands only build files on your computer.

## Guition ESP32-4848S040C_I

```sh
ROOT="$PWD"
MP="$ROOT/../micropython"
make -C "$MP/mpy-cross"
make -C "$MP/ports/esp32" all \
  BOARD=ESP32_4848S040C_I \
  BOARD_DIR="$ROOT/../s3lcd/boards/ESP32_4848S040C_I" \
  USER_C_MODULES="$ROOT/guition.cmake" \
  BUILD="$ROOT/NOTES/builds/ESP32_4848S040C_I"
```

## LilyGO T-Embed and T-Display-S3 LCD

Use this build only for the 16 MiB flash models with octal PSRAM.

```sh
ROOT="$PWD"
MP="$ROOT/../micropython"
BUILD="$ROOT/NOTES/builds/release-oct16"
make -C "$MP/mpy-cross"
mkdir -p "$BUILD"
test -e "$BUILD/sdkconfig" || printf 'CONFIG_ESPTOOLPY_FLASHSIZE_16MB=y\n' > "$BUILD/sdkconfig"
make -C "$MP/ports/esp32" all BOARD=ESP32_GENERIC_S3 BOARD_VARIANT=SPIRAM_OCT \
  USER_C_MODULES="$ROOT/guition.cmake" BUILD="$BUILD"
grep -E '^(CONFIG_ESPTOOLPY_FLASHSIZE=|CONFIG_SPIRAM_MODE_OCT=)' "$BUILD/sdkconfig"
```

For the LilyGO build, expect `16MB` and octal mode `y`.

## Install the firmware

Both builds put their images in the directory specified by `BUILD`. Save your board files before flashing. Verify the image layout against the device before using the board’s MicroPython installation procedure. The combined `firmware.bin` includes the bootloader and partition table. The application-only `micropython.bin` requires a compatible existing layout.

## Display profiles

Copy the files for your board from `s3lcd/examples/configs/` to the device root. Save any customized files before replacing them.

| Board | Profile directory | Files |
|---|---|---|
| Guition ESP32-4848S040C_I | `esp32-4848s040c_i` | `tft_config.py` and `tft_touch.py` for Tap to Pair |
| LilyGO T-Embed | `t-embed` | `tft_config.py` (40 MHz SPI) |
| LilyGO T-Display-S3 LCD | `t-display-s3` | `tft_config.py` (20 MHz I80) |

Restart the board and check `import s3raycast, s3lcd, tft_config` at the REPL. For a first display test, run [Crystal Run](tutorial.md#on-an-esp32-s3).

The adapter uses the sibling driver's C struct and dirty-tile helpers. Rebuild both modules together after driver changes. The standalone build requires neither the driver nor ESP-IDF on Unix.

## Earlier examples

These two shorter Guition demos have their own controls and objectives. For the three-floor game, use [The Sunless Vault player guide](sunless-vault.md).

## Xbox dungeon walkthrough

The Guition demo uses the existing s3raycast firmware, s3lcd, the Guition tft_config.py and the single-file s3pad v0.2 BLE driver. The tested board already has the driver and display configuration. For another board, install those dependencies first. The Xbox driver expects 16-byte BLE reports.

For a fresh installation, run these commands from the project root. The first command creates a new directory. Stop if it already exists and check its contents before copying.

```sh
mpremote connect /dev/ttyUSB0 exec 'import os; os.mkdir("s3raycast_demo")'
mpremote connect /dev/ttyUSB0 cp raycast_examples/__init__.py raycast_examples/player.py raycast_examples/guition.py raycast_examples/sprites.py raycast_examples/dungeon.py :s3raycast_demo/
```

To play on a board with the demo installed, run

```sh
mpremote connect /dev/ttyUSB0 exec --no-follow 'from s3raycast_demo import dungeon; dungeon.main()'
```

Or run `from s3raycast_demo import dungeon` and then `dungeon.main()` at the board REPL. The demo does not run automatically on boot.

Turn on the remembered controller normally. For first-time pairing on a board with no saved bond, hold Pair until the Xbox logo flashes rapidly. Move a stick and release all controls to supply a neutral report. The game pauses movement on disconnect and s3pad attempts to reconnect.

| Control | Action |
|---|---|
| Left stick or D-pad | Walk forward or backward and strafe |
| Right stick horizontal | Turn left or right |
| Right trigger | Accelerate from 2.2 to 4 cells per second |
| Menu | Exit and release BLE and the display |

The player has a radius of 0.2 cells. Walls and map edges block movement. Separate axis checks allow sliding along walls. Movement uses elapsed time capped at 100 ms and checks small steps during sprints. Knights and wizards have a collision radius of 0.26 cells and slimes have a radius of 0.20 cells. Potions remain passable. These footprints use the static positions in the interactive scene. The example runs at 240 × 240 scaled to 480 × 480 with an 8 MHz panel clock.

## The Amber Seal

This separate RPG example uses the same Guition firmware, controller and demo package as the walkthrough. On a fresh installation add the two RPG modules after installing the walkthrough. Skip the copy step if they are already installed.

```sh
mpremote connect /dev/ttyUSB0 cp raycast_examples/quest.py raycast_examples/rpg.py :s3raycast_demo/
```

Start the game from a MicroPython REPL with the following commands.

```python
from s3raycast_demo import rpg
rpg.main()
```

You start facing Mira. Talk to her, then find the guard or head southwest toward the first slime. Compass directions are relative to the map. The player starts facing east.

| Control | Action |
|---|---|
| Left stick or D-pad | Walk and strafe |
| Right stick | Turn |
| Right trigger | Sprint |
| A | Talk, pick up loot, disarm spikes or open the chest |
| X | Swing the sword. Hold to repeat every 0.38 seconds |
| Y | Drink one potion to recover up to four HP |
| B | Start another run after victory or defeat |
| Menu | Exit |

Face a target within 1.25 cells to interact. Potions and keys can also be collected directly underfoot. The status bar shows health, potion count, quest item and heading. The lower strip shows prompts. When a slime turns orange, retreat out of reach within 0.7 seconds to avoid losing two HP. Three strikes defeat a slime. A triggered spike trap costs three HP and disappears. Disarm it before stepping onto it.

The first defeated slime drops the brass key. Take it to the chest near the south wall, then bring the Amber Seal back to Mira. The other slime drops a potion. Enemies defend fixed positions. Disconnecting pauses the game. Inventory and progression last for one run.

The [rules](../raycast_examples/quest.py) own the object types, rewards, interactions and combat. The [Xbox demo](../raycast_examples/rpg.py) handles input, the HUD and drawing. Kenney Tiny Dungeon tiles 0090 and 0091 depict the chest. The key and spike icons are drawn from small pixel patterns in the demo. No changes to the firmware or boot scripts are required.
