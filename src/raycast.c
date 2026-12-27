#include "raycast.h"
#include <math.h>
#include <stdbool.h>
#include <string.h>

// Tangent of half the horizontal field of view.
#define CAMERA_PLANE 0.6494076f

static unsigned brightness(float depth, float fade) {
    if (fade <= 0) {
        return 32;
    }
    float fraction = depth / fade;
    return fraction >= 1 ? 8 : 32 - (unsigned)(24 * fraction);
}

static ray_column_t cast(const uint8_t *map, int cols, int rows, float x, float y,
    float dx, float dy, float focal, int height, ray_texture_t *const *textures, float fade) {
    int ix = (int)x, iy = (int)y;
    int sx = dx < 0 ? -1 : 1, sy = dy < 0 ? -1 : 1;
    float step_x = dx == 0 ? INFINITY : fabsf(1 / dx);
    float step_y = dy == 0 ? INFINITY : fabsf(1 / dy);
    float tx = (dx < 0 ? x - ix : ix + 1 - x) * step_x;
    float ty = (dy < 0 ? y - iy : iy + 1 - y) * step_y;
    for (;;) {
        int side = ty < tx;
        float depth = side ? ty : tx;
        if (side) {
            iy += sy;
            ty += step_y;
        } else {
            ix += sx;
            tx += step_x;
        }
        if (ix < 0 || ix >= cols || iy < 0 || iy >= rows) {
            return (ray_column_t){.depth = INFINITY, .top = height / 2, .bottom = height / 2};
        }
        uint8_t tile = map[iy * cols + ix];
        if (tile) {
            float projected = depth > 0 ? focal / depth : INFINITY;
            int size = projected >= height ? height : (int)projected;
            if (!size) {
                size = 1;
            }
            int top = (height - size) / 2;
            uint16_t color = tile == 1 ? 0xfca8 : 0x46bb;
            unsigned light = brightness(depth, fade);
            if (side) {
                light >>= 1;
            }
            ray_column_t ray = {
                .depth = depth, .top = top, .bottom = top + size,
                .light = light, .color = shade(color, light),
            };
            const ray_texture_t *tex = textures[tile];
            if (tex) {
                float hit = side ? x + depth * dx : y + depth * dy;
                int u = (int)((hit - floorf(hit)) * tex->width);
                if (u >= tex->width) {
                    u = tex->width - 1;
                }
                // Face coordinates increase left to right when facing the wall.
                if (side ? dy > 0 : dx < 0) {
                    u = tex->width - 1 - u;
                }
                ray.texels = tex->pixels + u;
                ray.stride = tex->width;
                // Sample at pixel centers. Crop near walls instead of squeezing them.
                uint32_t span = (uint32_t)tex->height << 16;
                ray.dv = projected > height ? (uint32_t)(span * (depth / focal)) : span / size;
                if (ray.dv > span / size) {
                    ray.dv = span / size;
                }
                ray.v0 = (span - (size - 1) * ray.dv) / 2;
            }
            return ray;
        }
    }
}

void ray_paint(const ray_column_t *rays, int width, int height, uint16_t *pixels,
    int scale, const ray_stone_t *stone, int look) {
    // Work on a cache-line-wide strip at a time. Keep active rays on the
    // stack so display writes and texture fetches don't evict them from PSRAM cache.
    const int full = projection_height(height, look);
    const int crop = look > 0 ? 2 * look : 0;
    enum { STRIP = 16 };
    ray_column_t active[STRIP];
    int stride = width * scale;
    for (int left = 0; left < width; left += STRIP) {
        int count = width - left < STRIP ? width - left : STRIP;
        memcpy(active, rays + left, count * sizeof(*active));
        for (int j = 0; j < height; ++j) {
            uint16_t *dst = pixels + (j * stride + left) * scale;
            ray_plane_row_t row = {0};
            int sy = j + crop;
            if (stone) {
                bool above = sy < full / 2;
                row = stone->rows[above ? sy : full - 1 - sy];
                row.x += left * row.dx;
                row.y += left * row.dy;
                if (above) {
                    row.light >>= 2;
                    row.x += 0x8000u;
                }
            }
            for (int i = 0; i < count; ++i) {
                const ray_column_t *r = &active[i];
                uint16_t pixel;
                if (sy < r->top || sy >= r->bottom) {
                    if (stone) {
                        unsigned u = ((row.x + i * row.dx) >> 10) & 63;
                        unsigned v = ((row.y + i * row.dy) >> 10) & 63;
                        pixel = shade(stone->pixels[(v << 6) | u], row.light);
                    } else {
                        pixel = sy < r->top ? 0x22af : 0x3186;
                    }
                } else if (r->texels) {
                    unsigned v = (r->v0 + (sy - r->top) * r->dv) >> 16;
                    pixel = shade(r->texels[v * r->stride], r->light);
                } else {
                    pixel = r->color;
                }
                if (scale == 2) {
                    // Write both rows without reading the framebuffer back.
                    #ifdef __GNUC__
                    if (((uintptr_t)dst & 3) == 0) {
                        typedef uint32_t __attribute__((may_alias)) pixel_pair_t;
                        uint32_t pair = pixel * 0x10001u;
                        *(pixel_pair_t *)dst = pair;
                        *(pixel_pair_t *)(dst + stride) = pair;
                    } else
                    #endif
                    {
                        dst[0] = dst[1] = pixel;
                        dst[stride] = dst[stride + 1] = pixel;
                    }
                    dst += 2;
                } else {
                    *dst++ = pixel;
                }
            }
        }
    }
}

// First sample whose pixel center lies at or beyond the projected edge.
static int edge(float position, int limit) {
    if (position <= 0) {
        return 0;
    }
    return position >= limit ? limit : (int)ceilf(position - 0.5f);
}

static bool billboards(ray_sprite_t *sprites, int count, uint16_t key,
    float x, float y, float angle, const ray_column_t *rays,
    int width, int height, uint16_t *pixels, int scale,
    ray_texture_t *const *textures, float fade, ray_batch_t *batch, int look) {
    float dx = cosf(angle), dy = sinf(angle);
    float focal = width / (2 * CAMERA_PLANE);
    int visible = 0;
    for (int i = 0; i < count; ++i) {
        ray_sprite_t *s = &sprites[i];
        s->depth = (s->x - x) * dx + (s->y - y) * dy;
        if (s->depth < 0.01f || !textures[s->texture]) {
            continue;
        }
        // Stable far-to-near order lets holes reveal more distant sprites.
        int k = visible++;
        while (k && sprites[sprites[k - 1].order].depth < s->depth) {
            sprites[k].order = sprites[k - 1].order;
            --k;
        }
        sprites[k].order = i;
    }
    int stride = width * scale;
    for (int k = 0; k < visible; ++k) {
        const ray_sprite_t *s = &sprites[sprites[k].order];
        const ray_texture_t *tex = textures[s->texture];
        float unit = focal / s->depth;
        float center = width * 0.5f + ((s->y - y) * dx - (s->x - x) * dy) * unit;
        float bottom = (height + unit) * 0.5f - look;
        float size = unit * s->height;
        float left = center - size * (0.5f * tex->width / tex->height);
        float top = bottom - size;
        int x0 = edge(left, width), x1 = edge(center + (center - left), width);
        int y0 = edge(top, height), y1 = edge(bottom, height);
        if (x0 >= x1 || y0 >= y1) {
            continue;
        }
        float step = tex->height / size;
        unsigned light = brightness(s->depth, fade);
        // Find unoccluded spans once, then draw each enlarged texel as a
        // contiguous rectangle. This avoids striding down the PSRAM buffer.
        float pitch = size / tex->height;
        int start = x0;
        while (start < x1) {
            if (s->depth >= rays[start].depth) {
                ++start;
                continue;
            }
            int stop = start + 1;
            while (stop < x1 && s->depth < rays[stop].depth) {
                ++stop;
            }
            for (int j = y0; j < y1; ) {
                int v = (int)((j + 0.5f - top) * step);
                if (v >= tex->height) {
                    v = tex->height - 1;
                }
                int end = edge(top + (v + 1) * pitch, y1);
                if (end <= j) {
                    end = j + 1;
                }
                const uint16_t *row = tex->pixels + v * tex->width;
                for (int i = start; i < stop; ) {
                    int u = (int)((i + 0.5f - left) * step);
                    if (u >= tex->width) {
                        u = tex->width - 1;
                    }
                    int right = edge(left + (u + 1) * pitch, stop);
                    if (right <= i) {
                        right = i + 1;
                    }
                    if (row[u] != key) {
                        uint16_t color = shade(row[u], light);
                        if (batch) {
                            if (batch->count == RAY_RECTS) {
                                return false;
                            }
                            batch->rects[batch->count++] = (ray_rect_t){i, right, j, end, color};
                            i = right;
                            continue;
                        }
                        for (int r = j * scale; r < end * scale; ++r) {
                            uint16_t *line = pixels + r * stride;
                            for (int col = i * scale; col < right * scale; ++col) {
                                line[col] = color;
                            }
                        }
                    }
                    i = right;
                }
                j = end;
            }
            start = stop;
        }
    }
    return true;
}

// Expand eight logical rows in internal RAM. Submit each finished band
// while rendering the next. Sprites never cause extra framebuffer writes.
typedef uint32_t __attribute__((may_alias)) pair_t;

static void paint_scaled(const ray_column_t *rays, int width, int height,
    uint16_t *pixels, const ray_stone_t *stone, ray_batch_t *batch, int look) {
    const int full = projection_height(height, look);
    const int crop = look > 0 ? 2 * look : 0;
    for (int y = 0; y < height; y += RAY_BAND) {
        int rows = height - y < RAY_BAND ? height - y : RAY_BAND;
        uint16_t *buf = batch->buffers[(y / RAY_BAND) & 1];
        pair_t *pairs = (pair_t *)buf;
        for (int j = y; j < y + rows; ++j) {
            pair_t *dst = pairs + (j - y) * width * 2;
            ray_plane_row_t p = {0};
            int sy = j + crop;
            if (stone) {
                bool above = sy < full / 2;
                p = stone->rows[above ? sy : full - 1 - sy];
                if (above) {
                    p.light >>= 2;
                    p.x += 0x8000u;
                }
            }
            for (int x = 0; x < width; ++x) {
                const ray_column_t *r = &rays[x];
                uint16_t color;
                if (sy < r->top || sy >= r->bottom) {
                    if (stone) {
                        unsigned u = ((p.x + x * p.dx) >> 10) & 63;
                        unsigned v = ((p.y + x * p.dy) >> 10) & 63;
                        color = shade(stone->pixels[v * 64 + u], p.light);
                    } else {
                        color = sy < r->top ? 0x22af : 0x3186;
                    }
                } else if (r->texels) {
                    unsigned v = (r->v0 + (sy - r->top) * r->dv) >> 16;
                    color = shade(r->texels[v * r->stride], r->light);
                } else {
                    color = r->color;
                }
                dst[x] = dst[x + width] = color * 0x10001u;
            }
        }
        for (int k = 0; k < batch->count; ++k) {
            const ray_rect_t *rect = &batch->rects[k];
            int from = rect->y0 - y, to = rect->y1 - y;
            if (to <= 0 || from >= rows) {
                continue;
            }
            if (from < 0) {
                from = 0;
            }
            if (to > rows) {
                to = rows;
            }
            pair_t color = rect->color * 0x10001u;
            for (int j = from; j < to; ++j) {
                pair_t *dst = pairs + j * width * 2;
                for (int x = rect->x0; x < rect->x1; ++x) {
                    dst[x] = dst[x + width] = color;
                }
            }
        }
        batch->submit(batch->context, pixels + 4 * width * y, buf, 8 * width * rows);
    }
}

void ray_draw(const uint8_t *map, int cols, int rows, float x, float y, float angle,
    ray_column_t *rays, int width, int height, uint16_t *pixels, int scale,
    ray_texture_t *const *textures, float fade, ray_stone_t *stone,
    ray_sprite_t *sprites, int count, uint16_t key, ray_batch_t *batch, int look) {
    float dx = cosf(angle), dy = sinf(angle);
    int full = projection_height(height, look);
    // A 66 degree horizontal field of view. Unnormalized rays give camera-space depth.
    const float plane = CAMERA_PLANE;
    float focal = width / (2 * plane);
    for (int i = 0; i < width; ++i) {
        float u = (2 * i + 1 - width) * (plane / width);
        rays[i] = cast(map, cols, rows, x, y, dx - dy * u, dy + dx * u, focal, full, textures, fade);
    }
    if (stone) {
        // At half-cell eye height both planes intersect a row at the same
        // depth. One 64x64 tile covers two cells. Wrap using unsigned math.
        for (int j = 0; j < (full + 1) / 2; ++j) {
            int span = full - 1 - 2 * j;
            ray_plane_row_t *row = &stone->rows[j];
            if (!span) {
                *row = (ray_plane_row_t){0};
                continue;
            }
            float z = focal / span;
            float step = 32768.0f / span;
            float start = (1 - width) * .5f * step;
            row->x = (int32_t)((x + z * dx) * 32768.0f - dy * start);
            row->y = (int32_t)((y + z * dy) * 32768.0f + dx * start);
            row->dx = (int32_t)roundf(-dy * step);
            row->dy = (int32_t)roundf(dx * step);
            row->light = brightness(z, fade);
        }
    }
    if (batch && scale == 2 && width <= 255 && height <= 255 &&
        ((uintptr_t)pixels & 3) == 0) {
        batch->count = 0;
        if (!count || billboards(sprites, count, key, x, y, angle, rays,
            width, height, pixels, scale, textures, fade, batch, look)) {
            paint_scaled(rays, width, height, pixels, stone, batch, look);
            return;
        }
        // Too many rectangles. Nothing has been written to the display yet.
    }
    ray_paint(rays, width, height, pixels, scale, stone, look);
    if (count) {
        billboards(sprites, count, key, x, y, angle, rays, width, height,
            pixels, scale, textures, fade, NULL, look);
    }
}
