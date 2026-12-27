#pragma once
#include <stdint.h>

typedef struct {
    uint16_t width, height;
    uint16_t pixels[];
} ray_texture_t;

typedef struct {
    union { float depth; uint32_t qdepth; };
    uint16_t top, bottom, color, light;
    const uint16_t *texels;
    uint32_t v0, dv;
    uint16_t stride;
} ray_column_t;

// One projected scanline shared by floor and ceiling, in Q16 tile units.
typedef struct {
    uint32_t x, y, dx, dy, light;
} ray_plane_row_t;

typedef struct {
    uint16_t pixels[64 * 64];
    ray_plane_row_t rows[];
} ray_stone_t;

typedef struct {
    float x, y, height;
    uint8_t texture;
    // Scratch fields keep the original list order stable for movement updates.
    union { float depth; uint32_t qdepth; };
    uint16_t order;
} ray_sprite_t;

// The compact queue only handles views up to 255 x 255 at 2x scale.
enum { RAY_BAND = 8, RAY_RECTS = 512 };
typedef struct {
    uint8_t x0, x1, y0, y1;
    uint16_t color;
} ray_rect_t;

typedef struct {
    int count;
    ray_rect_t rects[RAY_RECTS];
    uint16_t *buffers[2];
    void *context;
    void (*submit)(void *context, uint16_t *dst, uint16_t *src, unsigned bytes);
} ray_batch_t;

// Project a taller scene and sample only the visible rows. This preserves
// near-wall texture coordinates without allocating an oversized framebuffer.
// Stone callers reserve height rows for offsets up to +/- height / 2.
static inline int projection_height(int height, int look) {
    return height + 2 * (look < 0 ? -look : look);
}

// Caller validates dimensions, camera and output size. One byte per cell.
void ray_draw(const uint8_t *map, int cols, int rows, float x, float y, float angle,
    ray_column_t *rays, int width, int height, uint16_t *pixels, int scale,
    ray_texture_t *const *textures, float fade, ray_stone_t *stone,
    ray_sprite_t *sprites, int count, uint16_t key, ray_batch_t *batch, int look);

// Separate green from red/blue so a single 5-bit multiply scales all channels.
static inline uint16_t shade(uint16_t pixel, unsigned light) {
    uint32_t packed = (pixel & 0xf81fu) | ((pixel & 0x07e0u) << 16);
    packed = ((packed * light) >> 5) & 0x07e0f81fu;
    return (uint16_t)(packed | (packed >> 16));
}

void ray_paint(const ray_column_t *rays, int width, int height, uint16_t *pixels,
    int scale, const ray_stone_t *stone, int look);

void ray_fixed(const uint8_t *map, int cols, int rows, float x, float y, float angle,
    ray_column_t *rays, int width, int height, uint16_t *pixels, int scale,
    ray_texture_t *const *textures, float fade, ray_stone_t *stone,
    ray_sprite_t *sprites, int count, uint16_t key, int look);
