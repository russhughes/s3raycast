// Alternative projection path. Map and screen positions are Q16, directions Q20.
// Floats are confined to converting the public camera and sprite inputs.
#include "raycast.h"
#include <math.h>
#include <stdlib.h>

enum { ONE = 65536, DIR = 1048576, PLANE = 680953 };

static unsigned light_at(uint32_t z, uint32_t fade) {
    if (!fade) {
        return 32;
    }
    return z >= fade ? 8 : 32 - (uint64_t)24 * z / fade;
}

static ray_column_t column(const uint8_t *map, int cols, int rows, int x, int y,
    int dx, int dy, int focal, int height, ray_texture_t *const *textures, uint32_t fade) {
    int ix = x >> 16, iy = y >> 16;
    int sx = dx < 0 ? -1 : 1, sy = dy < 0 ? -1 : 1;
    int ax = abs(dx), ay = abs(dy);
    int tx = sx < 0 ? x & 65535 : ONE - (x & 65535);
    int ty = sy < 0 ? y & 65535 : ONE - (y & 65535);
    // Compare crossing times by cross multiplication, dividing only at a hit.
    int64_t error = (int64_t)tx * ay - (int64_t)ty * ax;
    for (;;) {
        int side = !ax || (ay && error > 0);
        if (side) {
            iy += sy;
        } else {
            ix += sx;
        }
        if (ix < 0 || ix >= cols || iy < 0 || iy >= rows) {
            return (ray_column_t){.qdepth = UINT32_MAX, .top = height / 2, .bottom = height / 2};
        }
        int tile = map[iy * cols + ix];
        if (!tile) {
            if (side) {
                ty += ONE;
                error -= (int64_t)ax * ONE;
            } else {
                tx += ONE;
                error += (int64_t)ay * ONE;
            }
            continue;
        }
        uint32_t z = (uint64_t)(side ? ty : tx) * DIR / (side ? ay : ax);
        int size = !z ? height : (int)(focal / z);
        if (size < 1) {
            size = 1;
        } else if (size > height) {
            size = height;
        }
        int top = (height - size) / 2;
        unsigned light = light_at(z, fade) >> side;
        ray_column_t r = {.qdepth = z, .top = top, .bottom = top + size,
            .color = shade(tile == 1 ? 0xfca8 : 0x46bb, light), .light = light};
        const ray_texture_t *t = textures[tile];
        if (t) {
            int hit = (side ? x : y) + (((int64_t)z * (side ? dx : dy)) >> 20);
            int u = ((hit & 65535) * t->width) >> 16;
            if (side ? dy > 0 : dx < 0) {
                u = t->width - 1 - u;
            }
            r.texels = t->pixels + u;
            r.stride = t->width;
            uint32_t span = (uint32_t)t->height << 16;
            r.dv = (uint64_t)height * z < (unsigned)focal ? (uint64_t)span * z / focal : span / size;
            r.v0 = (span - (size - 1) * r.dv) / 2;
        }
        return r;
    }
}

// Clamp before narrowing. Close, very wide sprites can project far off screen.
static int clip(int64_t pos, int limit) {
    return pos <= 0 ? 0 : pos >= limit * ONE ? limit : (pos + ONE / 2 - 1) >> 16;
}

// Compute the texel under this sample and the end of its on-screen run.
static int sample(int at, int64_t origin, int64_t size, int n, int limit, int *next) {
    int index = ((at * ONE + ONE / 2 - origin) * n) / size;
    if (index >= n) {
        index = n - 1;
    }
    int end = clip(origin + (index + 1) * size / n, limit);
    *next = end > at ? end : at + 1;
    return index;
}

static void billboards(ray_sprite_t *sprites, int count, uint16_t key, int x, int y,
    int dx, int dy, int focal, const ray_column_t *rays, int width, int height,
    uint16_t *pixels, int scale, ray_texture_t *const *textures, uint32_t fade, int look) {
    int visible = 0;
    for (int i = 0; i < count; ++i) {
        ray_sprite_t *s = sprites + i;
        int rx = (int)(s->x * ONE) - x, ry = (int)(s->y * ONE) - y;
        int z = ((int64_t)rx * dx + (int64_t)ry * dy) >> 20;
        if (z < 655 || !textures[s->texture]) {
            continue;
        }
        s->qdepth = z;
        int k = visible++;
        while (k && sprites[sprites[k - 1].order].qdepth < s->qdepth) {
            sprites[k].order = sprites[k - 1].order;
            --k;
        }
        sprites[k].order = i;
    }
    for (int k = 0; k < visible; ++k) {
        const ray_sprite_t *s = sprites + sprites[k].order;
        const ray_texture_t *t = textures[s->texture];
        int rx = (int)(s->x * ONE) - x, ry = (int)(s->y * ONE) - y;
        int lateral = ((int64_t)ry * dx - (int64_t)rx * dy) >> 20;
        int64_t unit = (int64_t)focal * ONE / s->qdepth;
        int64_t center = width * (ONE / 2) + (int64_t)lateral * focal / s->qdepth;
        int64_t bottom = (height * ONE + unit) / 2 - look * ONE;
        int64_t size = unit * (int)(s->height * ONE) >> 16;
        int64_t span = size * t->width / t->height;
        int64_t left = center - span / 2, top = bottom - size;
        int x0 = clip(left, width), x1 = clip(left + span, width);
        int y0 = clip(top, height), y1 = clip(bottom, height);
        if (x0 >= x1 || y0 >= y1) {
            continue;
        }
        unsigned light = light_at(s->qdepth, fade);
        for (int start = x0; start < x1; ) {
            if (s->qdepth >= rays[start].qdepth) {
                ++start;
                continue;
            }
            int stop = start + 1;
            while (stop < x1 && s->qdepth < rays[stop].qdepth) {
                ++stop;
            }
            for (int j = y0, end; j < y1; j = end) {
                int v = sample(j, top, size, t->height, y1, &end);
                for (int i = start, right; i < stop; i = right) {
                    int u = sample(i, left, span, t->width, stop, &right);
                    uint16_t pixel = t->pixels[v * t->width + u];
                    if (pixel != key) {
                        uint16_t color = shade(pixel, light);
                        for (int r = j * scale; r < end * scale; ++r) {
                            uint16_t *line = pixels + r * width * scale;
                            for (int col = i * scale; col < right * scale; ++col) {
                                line[col] = color;
                            }
                        }
                    }
                }
            }
            start = stop;
        }
    }
}

// Round a signed projected step to the nearest Q16 tile increment.
static int step_at(int direction, int span) {
    int denominator = span * 32;
    int step = (abs(direction) + denominator / 2) / denominator;
    return direction < 0 ? -step : step;
}

void ray_fixed(const uint8_t *map, int cols, int rows, float fx, float fy, float angle,
    ray_column_t *rays, int width, int height, uint16_t *pixels, int scale,
    ray_texture_t *const *textures, float distance, ray_stone_t *stone,
    ray_sprite_t *sprites, int count, uint16_t key, int look) {
    int full = projection_height(height, look);
    int x = (int)(fx * ONE), y = (int)(fy * ONE);
    int dx = (int)roundf(cosf(angle) * DIR), dy = (int)roundf(sinf(angle) * DIR);
    uint32_t fade = distance >= 65536 ? UINT32_MAX : (uint32_t)(distance * ONE);
    if (distance > 0 && !fade) {
        fade = 1;
    }
    int focal = (int64_t)width * ONE * DIR / (2 * PLANE);
    for (int i = 0; i < width; ++i) {
        int u = (int64_t)(2 * i + 1 - width) * PLANE / width;
        int vx = dx - ((int64_t)dy * u >> 20);
        int vy = dy + ((int64_t)dx * u >> 20);
        rays[i] = column(map, cols, rows, x, y, vx, vy, focal, full, textures, fade);
    }
    if (stone) {
        for (int j = 0; j < (full + 1) / 2; ++j) {
            int span = full - 1 - 2 * j;
            ray_plane_row_t *r = stone->rows + j;
            if (!span) {
                *r = (ray_plane_row_t){0};
                continue;
            }
            int z = focal / span;
            int side = (1 - width) * (ONE / 2) / span;
            r->x = (x + (((int64_t)z * dx - (int64_t)side * dy) >> 20)) / 2;
            r->y = (y + (((int64_t)z * dy + (int64_t)side * dx) >> 20)) / 2;
            r->dx = step_at(-dy, span);
            r->dy = step_at(dx, span);
            r->light = light_at(z, fade);
        }
    }
    ray_paint(rays, width, height, pixels, scale, stone, look);
    if (count) {
        billboards(sprites, count, key, x, y, dx, dy, focal, rays, width, height,
            pixels, scale, textures, fade, look);
    }
}
