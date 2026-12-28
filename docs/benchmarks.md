# Guition ESP32-4848S040C_I benchmarks

The ESP32-S3 ran MicroPython 1.29.0 with s3lcd and s3raycast. Each row covers 100 frames of the same scripted camera orbit from raycast_examples/guition.py. All passes fill the 480 × 480 display directly. A 240 × 240 render uses nearest-neighbor 2× scaling. The two 64 × 64 RGB565 textures use 16 KiB of pixel data and are prepared before timing.

Distance shading reaches minimum brightness at six cells. Directional shading stays on in every pass. FPS includes Python camera updates, rendering and display.show(). These are measured loop rates, not an independent measurement of panel refresh or visual quality.

| Display mode | Render size | Textures | Distance shading | Render ms | Show ms | FPS |
|---|---:|---|---|---:|---:|---:|
| Zero-copy 9 MHz | 240 × 240 | No | No | 22.26 | 6.86 | 34.23 |
| Zero-copy 9 MHz | 240 × 240 | No | Yes | 22.37 | 6.75 | 34.23 |
| Zero-copy 9 MHz | 240 × 240 | Yes | No | 24.86 | 4.89 | 33.50 |
| Zero-copy 9 MHz | 240 × 240 | Yes | Yes | 24.95 | 4.84 | 33.47 |
| Zero-copy 9 MHz | 480 × 480 | No | No | 29.16 | 29.19 | 17.11 |
| Zero-copy 9 MHz | 480 × 480 | No | Yes | 29.33 | 29.03 | 17.11 |
| Zero-copy 9 MHz | 480 × 480 | Yes | No | 36.53 | 21.84 | 17.10 |
| Zero-copy 9 MHz | 480 × 480 | Yes | Yes | 36.70 | 21.74 | 17.08 |
| Zero-copy default | 240 × 240 | No | No | 22.75 | 3.71 | 37.66 |
| Zero-copy default | 240 × 240 | No | Yes | 22.79 | 3.66 | 37.66 |
| Zero-copy default | 240 × 240 | Yes | No | 25.48 | 26.86 | 19.07 |
| Zero-copy default | 240 × 240 | Yes | Yes | 25.56 | 26.80 | 19.06 |
| Zero-copy default | 480 × 480 | No | No | 29.81 | 22.68 | 19.01 |
| Zero-copy default | 480 × 480 | No | Yes | 30.01 | 22.50 | 19.01 |
| Zero-copy default | 480 × 480 | Yes | No | 36.91 | 15.66 | 18.99 |
| Zero-copy default | 480 × 480 | Yes | Yes | 37.11 | 15.51 | 18.97 |
| Standard default | 240 × 240 | No | No | 22.70 | 16.57 | 25.37 |
| Standard default | 240 × 240 | No | Yes | 22.79 | 16.59 | 25.30 |
| Standard default | 240 × 240 | Yes | No | 25.39 | 16.54 | 23.76 |
| Standard default | 240 × 240 | Yes | Yes | 25.49 | 16.47 | 23.75 |
| Standard default | 480 × 480 | No | No | 29.92 | 16.07 | 21.67 |
| Standard default | 480 × 480 | No | Yes | 30.13 | 16.05 | 21.59 |
| Standard default | 480 × 480 | Yes | No | 37.03 | 16.04 | 18.79 |
| Standard default | 480 × 480 | Yes | Yes | 37.18 | 16.04 | 18.74 |

To repeat the wall benchmark, set SPRITE_DEMO to False in the [Guition example](../raycast_examples/guition.py) and set PANEL_HZ to 9_000_000. For the board default, set PANEL_HZ to None and run once with ZERO_COPY set to True and once with it set to False. Each pass is a single sample. Display synchronization can cause a small rendering cost to produce a large step in FPS.

## Tiny Dungeon sprite pass

The sprite demo uses the same 100-frame orbit, zero-copy display, textured walls and six-cell shading distance. Eight billboards share four 16 × 16 textures. One knight moves on every frame. The number visible varies with the camera. Timing includes the Python movement update. All settings are requested panel clock rates.

| Clock | Logical resolution | FPS without sprites | FPS with sprites | Render time with sprites |
|---|---|---:|---:|---:|
| 8 MHz | 240 × 240 | 30.14 | 29.36 | 26.23 ms |
| 8.3 MHz | 240 × 240 | 31.36 | 26.02 | 26.42 ms |
| 9 MHz | 240 × 240 | 33.52 | 20.40 | 26.85 ms |
| 8 MHz | 480 × 480 | 15.21 | 15.17 | 38.04 ms |
| 9 MHz | 480 × 480 | 17.09 | 17.06 | 38.70 ms |

The example selects 8 MHz for both passes to favor scaled output. A separate 8 MHz scaled run reached 29.08 FPS with sprites. At 9 MHz the scaled sprite pass spent 22.08 ms per frame waiting in show(), compared with 7.73 ms at 8 MHz. Set SPRITE_DEMO to True and change PANEL_HZ to repeat the clock comparison.

## Sunless Vault stone surfaces

Guition ESP32-S3, 240 × 240 scaled to 480 × 480, 5.6 MHz zero-copy display, seed 1234. Each pair used the same firmware and 120 frames per mode. The flat run disabled stone after loading each floor. The script rotated the camera on the first two floors and guarded against a nearby Ash King on the third. Each simulation step used 48 ms to match poses across modes. FPS uses elapsed wall time including logic, drawing and display presentation. Bluetooth was polling without a connected controller.

| Scene | Flat FPS | Stone FPS | Flat draw | Stone draw |
|---|---:|---:|---:|---:|
| Copper Cells | 20.51 | 18.73 | 33.18 ms | 36.99 ms |
| Glass Catacombs | 21.22 | 18.74 | 32.95 ms | 36.89 ms |
| Ash King at close range | 12.88 | 10.99 | 40.11 ms | 46.32 ms |

Median exploration frames took 46.9 ms in both modes. The 95th percentile rose from 46.9 to 93.9 ms with stone. The close encounter had a 93.9 ms median in both modes. These samples describe this route and display clock. The camera holds 8,192 bytes of tile data and 2,400 bytes of projection scratch at this resolution.

## Fixed-point projection on the Guition

The ESP32-S3 reported 240 MHz in all 12 runs. Both modes used the same firmware, 5.6 MHz display clock, 240 × 240 renderer, 2× scaling, textured stone surfaces and HUD. Each scene ran twice per renderer for 120 frames per run, reversing the order on the second pass. Seed 1234 and 48 ms simulation steps matched camera poses. Movement was scripted with Bluetooth polling and no connected controller. The Ash King was placed at (3.45, 2.5) while the player guarded at the entrance.

| Scene | Default FPS | Fixed FPS | Default draw | Fixed draw |
|---|---:|---:|---:|---:|
| Copper Cells | 18.62 | 18.69 | 37.04 ms | 36.96 ms |
| Glass Catacombs | 18.69 | 18.69 | 36.91 ms | 36.88 ms |
| Ash King | 10.93 | 10.93 | 46.29 ms | 46.18 ms |
| All 1,440 frames | 15.10 | 15.11 | 40.08 ms | 40.01 ms |

FPS uses total frames divided by elapsed time, including simulation and presentation. Draw time includes the HUD and excludes display presentation. The small Copper Cells gap disappeared on the second pass. In combat both paths spent roughly 44 ms per frame in show(). The campaign retains the original renderer by default.

The fixed renderer uses integer projection, grid traversal and sprite placement after converting camera and sprite inputs. Both paths use floating-point camera trigonometry and the same wall and plane pixel loop. On the device, 508 of 518,400 RGB565 pixels differed across nine paired views. No tested depth differed by over 0.001 cells on the board. Across 120 host views, 3,837 of 6,912,000 pixels differed and one depth exceeded that tolerance.

## Campaign display timing

The Guition ran the default renderer at 240 MHz with all stone textures, sprites and HUD enabled. Both framebuffers stayed active with zero-copy drawing and guarded VSYNC swaps. The lines column gives the number of rows in each internal staging buffer. Zero means the panel DMA reads PSRAM directly. Clock values are requested pixel clocks.

Each row covers 120 timed frames per scene. The game rotated the camera on the first two floors and guarded against the Ash King starting at (3.45, 2.5) on the third. Seed 1234 and a fixed 48 ms simulation step matched poses. The Xbox receiver polled without an active controller. FPS includes game logic, rendering and presentation. Combat wait is mean time in show(). Combat p95 is the 95th percentile of full frame time.

| Clock | Lines | Copper FPS | Glass FPS | Boss FPS | Combat wait | Combat p95 |
|---|---:|---:|---:|---:|---:|---:|
| 5.6 MHz | 10 | 18.51 | 18.37 | 10.96 | 43.66 ms | 93.94 ms |
| 4.95 MHz | 6 | 18.35 | 18.35 | 17.63 | 10.77 ms | 106.28 ms |
| 5.4 MHz | 0 | 20.02 | 20.02 | 20.18 | 7.66 ms | 48.71 ms |
| 5.5 MHz | 0 | 20.39 | 20.39 | 19.75 | 8.67 ms | 95.66 ms |

At 5.6 MHz, a refresh takes about 47 ms. During combat, drawing and logic together averaged 47.53 ms. The driver also reserves time for DMA prefetch, so the previous framebuffer often became available only at the following refresh. With direct scanout at 5.4 MHz, logic and drawing averaged 41.85 ms against a 48.7 ms refresh interval. The 5.5 MHz option was slightly faster in exploration but missed more refreshes in combat.

Before the DMA update, the campaign used 5.4 MHz. Occasional 97 ms frames still occurred. Timing data cannot detect visual drift. The optional 4.95 MHz profile uses two six-line staging buffers to reduce sensitivity to PSRAM contention.

## Banded DMA rendering

The Guition ran the same seed, camera rotation, close-range boss, HUD and 48 ms simulation step as the previous display test. The default floating-point renderer drew 240 × 240 views scaled to 480 × 480. The ESP32-S3 ran at 240 MHz. Each entry covers 120 frames in each of three scenes. Bluetooth polled without a connected controller. Frame rates include game logic, drawing and the full guarded display swap.

| Renderer and requested clock | Copper FPS | Glass FPS | Boss FPS | Boss draw | Boss show | Boss frame p95 |
|---|---:|---:|---:|---:|---:|---:|
| Previous, 5.4 MHz | 20.02 | 20.02 | 20.18 | 40.78 ms | 7.66 ms | 48.71 ms |
| DMA, 5.4 MHz | 20.35 | 20.52 | 20.52 | 22.52 ms | 25.01 ms | 48.69 ms |
| DMA, 9 MHz | 33.37 | 33.37 | 33.37 | 23.11 ms | 5.86 ms | 29.20 ms |
| DMA, 9.5 MHz | 35.22 | 35.22 | 32.82 | 23.18 ms | 6.28 ms | 55.35 ms |
| DMA, 7.2 MHz with six-line scanout buffers | 26.69 | 26.69 | 26.69 | 28.01 ms | 7.99 ms | 36.49 ms |

The first two rows isolate the drawing improvement. Faster drawing at the old clock increased time spent waiting for refresh. The 9 MHz setting uses the extra time for more frames and has steadier combat timing than 9.5 MHz. At 9 MHz occasional frames took 58.44 ms. The physical Guition showed severe sideways drift at 9 MHz with direct scanout. Buffered 7.2 MHz scanout is now the default. Visual stability must be checked on the panel itself.

The renderer composes sprite rectangles over the background in two alternating bands of internal RAM. While DMA moves one band into the idle display buffer the CPU draws the next. The display still waits for a safe swap. All 1,440 timed frames used 30 transfers each. The application image grew by 1,968 bytes. The scratch buffers require 30,784 bytes of internal RAM during each frame, in addition to the queue and driver overhead.

The host comparison matched 500 frames against the previous renderer, including dense scenes that fell back to CPU drawing. Six full-width 20-row captures on the Guition crossed band boundaries and matched reference images drawn by the CPU. These checks verify framebuffer contents. They cannot detect physical scanout drift.

## Vault dependency cleanup

The campaign now imports [shared sprites](../raycast_examples/sprites.py)
directly. A standard board install needs 11 files totaling 239,957 bytes,
down from 14 files totaling 261,104 bytes. Both counts include the two
binary texture files and exclude the board profile and gamepad driver.

| Guition ESP32-S3 measurement | Before | After |
|---|---:|---:|
| Python heap added by importing Vault | 76,256 B | 65,632 B |
| Largest sampled game heap increase after GC | 172,448 B | 161,824 B |
| Mean render time | 27.644 ms | 27.628 ms |
| Presented frames per second | 27.112 | 27.086 |
| Application image | 1,814,928 B | 1,814,928 B |

Both runs used the same 240 MHz board and MicroPython 1.29.0. The test
loaded each set of source files from a RAM filesystem, then measured heap
growth relative to the staged baseline after garbage collection. The game
samples include the display, scene and active run. They exclude the staging
filesystem and do not measure transient peaks or ESP-IDF allocations.

Each version ran 540 timed frames, three passes of 60 frames on each of
three floors at seed 1234. A 240 × 240 camera rendered at 2× on a 480 × 480
panel using double buffering, six bounce-buffer lines and a 7.2 MHz pixel
clock. Fixed 48 ms simulation steps used the same turns and guarded combat
on the last floor. Frame rate includes simulation, drawing and presentation.
Controller polling and initial floor loading were outside the timed loop.
The small frame-rate difference was under 0.1%. The firmware images matched
byte for byte because the examples are loaded from files.
