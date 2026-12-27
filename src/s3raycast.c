#include <math.h>
#include <string.h>
#include "py/runtime.h"
#include "raycast.h"

#if S3RAYCAST_LCD
#include "driver/gpio.h"
#include "esp_lcd_panel_ops.h"
#include "s3lcd.h"
#if S3LCD_HAS_RGB
#include "s3lcd_dirty.h"
#endif
extern const mp_obj_type_t s3lcd_type;
#endif

typedef struct {
    mp_obj_base_t base;
    mp_obj_t map;
    int width, height, cols, rows;
    bool rendered, fixed, last_fixed;
    int transfers, look;
    float fade;
    ray_batch_t *batch;
    ray_stone_t *stone;
    ray_sprite_t *sprites;
    int count;
    uint16_t key;
    ray_texture_t *textures[256];
    ray_column_t rays[];
} camera_t;

static int dimension(mp_obj_t value) {
    mp_int_t n = mp_obj_get_int(value);
    if (n < 1 || n > 4096) {
        mp_raise_ValueError(MP_ERROR_TEXT("dimension outside 1..4096"));
    }
    return n;
}

static mp_obj_t camera_new(const mp_obj_type_t *type, size_t n, size_t kw, const mp_obj_t *args) {
    mp_arg_check_num(n, kw, 2, 2, false);
    int w = dimension(args[0]), h = dimension(args[1]);
    camera_t *self = mp_obj_malloc_var(camera_t, rays, ray_column_t, w, type);
    memset(self->textures, 0, sizeof(self->textures));
    self->look = 0;
    self->batch = NULL;
    self->transfers = 0;
    self->fixed = self->last_fixed = false;
    self->stone = NULL;
    self->fade = 0;
    self->sprites = NULL;
    self->count = 0;
    self->width = w;
    self->height = h;
    self->map = MP_OBJ_NULL;
    self->rendered = false;
    return MP_OBJ_FROM_PTR(self);
}

static mp_obj_t camera_map(size_t n, const mp_obj_t *args) {
    camera_t *self = MP_OBJ_TO_PTR(args[0]);
    int cols = dimension(args[2]), rows = dimension(args[3]);
    mp_buffer_info_t data;
    mp_get_buffer_raise(args[1], &data, MP_BUFFER_READ);
    if (data.len != (size_t)cols * rows) {
        mp_raise_ValueError(MP_ERROR_TEXT("expected one byte per cell"));
    }
    self->map = mp_obj_new_bytes(data.buf, data.len);
    self->cols = cols;
    self->rows = rows;
    self->rendered = false;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(camera_map_obj, 4, 4, camera_map);

static mp_obj_t camera_texture(size_t n, const mp_obj_t *args) {
    camera_t *self = MP_OBJ_TO_PTR(args[0]);
    mp_int_t tile = mp_obj_get_int(args[1]);
    if (tile < 1 || tile > 255) {
        mp_raise_ValueError(MP_ERROR_TEXT("tile outside 1..255"));
    }
    if (n == 3 && args[2] == mp_const_none) {
        self->textures[tile] = NULL;
        return mp_const_none;
    }
    if (n != 5) {
        mp_raise_TypeError(MP_ERROR_TEXT("expected tile, buffer, width, height"));
    }
    int w = dimension(args[3]), h = dimension(args[4]);
    mp_buffer_info_t data;
    mp_get_buffer_raise(args[2], &data, MP_BUFFER_READ);
    if (data.len != (size_t)w * h * 2) {
        mp_raise_ValueError(MP_ERROR_TEXT("wrong RGB565 texture size"));
    }
    // The camera owns a GC-managed aligned snapshot, even for mutable input.
    ray_texture_t *tex = m_malloc(sizeof(*tex) + data.len);
    tex->width = w;
    tex->height = h;
    memcpy(tex->pixels, data.buf, data.len);
    self->textures[tile] = tex;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(camera_texture_obj, 3, 5, camera_texture);

static mp_obj_t camera_stone(mp_obj_t obj, mp_obj_t data) {
    camera_t *self = MP_OBJ_TO_PTR(obj);
    if (data == mp_const_none) {
        self->stone = NULL;
        return mp_const_none;
    }
    mp_buffer_info_t buf;
    mp_get_buffer_raise(data, &buf, MP_BUFFER_READ);
    if (buf.len != sizeof(self->stone->pixels)) {
        mp_raise_ValueError(MP_ERROR_TEXT("expected 64x64 RGB565 stone"));
    }
    if (!self->stone) {
        self->stone = m_malloc(sizeof(ray_stone_t)
            + self->height * sizeof(ray_plane_row_t));
    }
    memcpy(self->stone->pixels, buf.buf, buf.len);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_2(camera_stone_obj, camera_stone);

static mp_obj_t camera_shading(mp_obj_t obj, mp_obj_t distance) {
    camera_t *self = MP_OBJ_TO_PTR(obj);
    float fade = (float)mp_obj_get_float(distance);
    if (!isfinite(fade) || fade < 0) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid shading distance"));
    }
    self->fade = fade;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_2(camera_shading_obj, camera_shading);

static float coordinate(mp_obj_t value) {
    float v = (float)mp_obj_get_float(value);
    if (!(v >= 0 && v < 4096)) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid sprite coordinate"));
    }
    return v;
}

static mp_obj_t camera_sprites(size_t n, const mp_obj_t *args) {
    camera_t *self = MP_OBJ_TO_PTR(args[0]);
    mp_int_t key = n == 3 ? mp_obj_get_int(args[2]) : 0xf81f;
    size_t count;
    mp_obj_t *items;
    mp_obj_get_array(args[1], &count, &items);
    if (key < 0 || key > 65535 || count > 256) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid key or more than 256 sprites"));
    }
    ray_sprite_t *list = count ? m_new(ray_sprite_t, count) : NULL;
    for (size_t i = 0; i < count; ++i) {
        mp_obj_t *fields;
        mp_obj_get_array_fixed_n(items[i], 4, &fields);
        mp_int_t id = mp_obj_get_int(fields[0]);
        float height = (float)mp_obj_get_float(fields[3]);
        if (id < 1 || id > 255 || !self->textures[id] || !(height > 0 && height <= 1)) {
            mp_raise_ValueError(MP_ERROR_TEXT("check sprite texture and height"));
        }
        list[i] = (ray_sprite_t){.x = coordinate(fields[1]), .y = coordinate(fields[2]),
            .height = height, .texture = id};
    }
    self->sprites = list;
    self->count = count;
    self->key = key;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(camera_sprites_obj, 2, 3, camera_sprites);

static mp_obj_t camera_move(size_t n, const mp_obj_t *args) {
    camera_t *self = MP_OBJ_TO_PTR(args[0]);
    mp_int_t index = mp_obj_get_int(args[1]);
    float x = coordinate(args[2]), y = coordinate(args[3]);
    if (index < 0 || index >= self->count) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid sprite index"));
    }
    self->sprites[index].x = x;
    self->sprites[index].y = y;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(camera_move_obj, 4, 4, camera_move);

static uint16_t *destination(mp_obj_t target, int width, int height) {
    size_t bytes = (size_t)width * height * 2;
    #if S3RAYCAST_LCD
    if (mp_obj_is_type(target, &s3lcd_type)) {
        // show() can swap buffers. Never retain this pointer across calls.
        s3lcd_obj_t *lcd = MP_OBJ_TO_PTR(target);
        if (!lcd->frame_buffer || lcd->width != width || lcd->height != height
            || lcd->frame_buffer_size < bytes) {
            mp_raise_ValueError(MP_ERROR_TEXT("LCD unavailable or wrong size"));
        }
        #if S3LCD_HAS_RGB
        dirty_mark(lcd->dirty_tiles, width, height, 0, 0, width, height);
        #endif
        return lcd->frame_buffer;
    }
    #endif
    mp_buffer_info_t buf;
    mp_get_buffer_raise(target, &buf, MP_BUFFER_WRITE);
    if (buf.len < bytes || ((uintptr_t)buf.buf & 1)) {
        mp_raise_ValueError(MP_ERROR_TEXT("short or unaligned RGB565 buffer"));
    }
    return buf.buf;
}

// Offset in logical rows. Positive looks down. Keep the horizon on screen.
static mp_obj_t camera_look(mp_obj_t obj, mp_obj_t rows) {
    camera_t *self = MP_OBJ_TO_PTR(obj);
    mp_int_t look = mp_obj_get_int(rows);
    if (look < -(self->height / 2) || look > self->height / 2) {
        mp_raise_ValueError(MP_ERROR_TEXT("look exceeds half the view height"));
    }
    self->look = look;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_2(camera_look_obj, camera_look);

static mp_obj_t camera_fixed(mp_obj_t obj, mp_obj_t enabled) {
    camera_t *self = MP_OBJ_TO_PTR(obj);
    self->fixed = mp_obj_is_true(enabled);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_2(camera_fixed_obj, camera_fixed);

#if S3LCD_GDMA && S3LCD_HAS_RGB
#include "esp_heap_caps.h"
#include "esp_attr.h"

// Use the display's copy channel so deinit releases it on soft reset.
// No Python calls or exceptions are allowed while a transfer is in flight.
typedef struct {
    s3lcd_copy_t *engine;
    bool pending, failed;
    int submitted;
    uint8_t *allocation;
} band_transfer_t;

static bool IRAM_ATTR band_done(async_memcpy_handle_t handle, async_memcpy_event_t *event, void *arg) {
    BaseType_t wake = pdFALSE;
    xSemaphoreGiveFromISR((SemaphoreHandle_t)arg, &wake);
    return wake == pdTRUE;
}

static void wait_band(band_transfer_t *t) {
    if (!t->pending) {
        return;
    }
    t->pending = false;
    if (xSemaphoreTake(t->engine->copy_done, pdMS_TO_TICKS(1500)) != pdTRUE) {
        // Do not release the two buffers until the channel is idle.
        t->failed = true;
        while (s3lcd_copy_deinit(t->engine) != ESP_OK) {
            if (xSemaphoreTake(t->engine->copy_done, pdMS_TO_TICKS(100))) {
                break;
            }
        }
    }
}

static void submit_band(void *context, uint16_t *dst, uint16_t *src, unsigned bytes) {
    band_transfer_t *t = context;
    wait_band(t);
    if (t->failed) {
        return;
    }
    // The LCD may return a different cache-line offset on alternate frames.
    // Transfer only whole 64-byte bursts. Both endpoints have the same offset.
    unsigned head = (-(uintptr_t)dst) & 63;
    unsigned bulk = (bytes - head) & ~63u;
    unsigned end = head + bulk;
    uint8_t *out = (uint8_t *)dst, *in = (uint8_t *)src;
    if (!bulk) {
        memcpy(dst, src, bytes);
        return;
    }
    esp_err_t err = esp_async_memcpy(t->engine->copier, out + head, in + head, bulk,
        band_done, t->engine->copy_done);
    if (err == ESP_OK) {
        t->pending = true;
        ++t->submitted;
        if (head) {
            memcpy(out, in, head);
            memcpy(out + end, in + end, bytes - end);
        }
    } else {
        // A rejected submission did not take ownership of either buffer.
        memcpy(dst, src, bytes);
    }
}

static ray_batch_t *prepare_bands(camera_t *self, mp_obj_t target, uint16_t *dst,
    int scale, band_transfer_t *transfer) {
    if (self->fixed || scale != 2 || self->width > 255 || self->height > 255 ||
        (self->width % 8) || ((uintptr_t)dst & 3) || !mp_obj_is_type(target, &s3lcd_type)) {
        return NULL;
    }
    s3lcd_obj_t *lcd = MP_OBJ_TO_PTR(target);
    if (!mp_obj_is_type(lcd->bus, &s3lcd_rgb_bus_type) ||
        !((s3lcd_rgb_bus_obj_t *)MP_OBJ_TO_PTR(lcd->bus))->zero_copy) {
        return NULL;
    }
    if (!self->batch) {
        self->batch = m_new_maybe(ray_batch_t, 1);
    }
    if (!self->batch || !s3lcd_copy_prepare(&lcd->copy, dst, lcd->frame_buffer_size)) {
        return NULL;
    }
    size_t bytes = 8 * self->width * RAY_BAND;
    transfer->allocation = heap_caps_aligned_alloc(64, 2 * bytes + 64,
        MALLOC_CAP_INTERNAL | MALLOC_CAP_DMA);
    if (!transfer->allocation) {
        return NULL;
    }
    transfer->engine = &lcd->copy;
    uint16_t *buf = (uint16_t *)(transfer->allocation + ((uintptr_t)dst & 63));
    self->batch->buffers[0] = buf;
    self->batch->buffers[1] = buf + bytes / 2;
    self->batch->submit = submit_band;
    self->batch->context = transfer;
    return self->batch;
}
#endif

static mp_obj_t camera_render(size_t n, const mp_obj_t *args) {
    camera_t *self = MP_OBJ_TO_PTR(args[0]);
    float x = (float)mp_obj_get_float(args[2]), y = (float)mp_obj_get_float(args[3]);
    float angle = (float)mp_obj_get_float(args[4]);
    int scale = n == 6 ? dimension(args[5]) : 1;
    if (scale > 2 || self->map == MP_OBJ_NULL || !isfinite(angle)
        || !(x >= 0 && x < self->cols && y >= 0 && y < self->rows)) {
        mp_raise_ValueError(MP_ERROR_TEXT("check map, camera and scale"));
    }
    mp_buffer_info_t map;
    mp_get_buffer_raise(self->map, &map, MP_BUFFER_READ);
    if (((const uint8_t *)map.buf)[(int)y * self->cols + (int)x]) {
        mp_raise_ValueError(MP_ERROR_TEXT("camera inside wall"));
    }
    uint16_t *pixels = destination(args[1], self->width * scale, self->height * scale);
    self->transfers = 0;
    if (self->fixed) {
        ray_fixed(map.buf, self->cols, self->rows, x, y, angle, self->rays,
            self->width, self->height, pixels, scale, self->textures, self->fade, self->stone,
            self->sprites, self->count, self->key, self->look);
    } else {
        ray_batch_t *batch = NULL;
        #if S3LCD_GDMA && S3LCD_HAS_RGB
        band_transfer_t transfer = {0};
        batch = prepare_bands(self, args[1], pixels, scale, &transfer);
        #endif
        ray_draw(map.buf, self->cols, self->rows, x, y, angle, self->rays,
            self->width, self->height, pixels, scale, self->textures, self->fade, self->stone,
            self->sprites, self->count, self->key, batch, self->look);
        #if S3LCD_GDMA && S3LCD_HAS_RGB
        if (batch) {
            wait_band(&transfer);
            heap_caps_free(transfer.allocation);
            batch->buffers[0] = batch->buffers[1] = NULL;
            batch->context = NULL;
            if (transfer.failed) {
                mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("render DMA timeout"));
            }
            self->transfers = transfer.submitted;
        }
        #endif
    }
    self->last_fixed = self->fixed;
    self->rendered = true;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(camera_render_obj, 5, 6, camera_render);

static mp_obj_t camera_depth(mp_obj_t obj, mp_obj_t index) {
    camera_t *self = MP_OBJ_TO_PTR(obj);
    mp_int_t i = mp_obj_get_int(index);
    if (!self->rendered || i < 0 || i >= self->width) {
        mp_raise_ValueError(MP_ERROR_TEXT("no rendered column"));
    }
    if (self->last_fixed) {
        uint32_t z = self->rays[i].qdepth;
        return mp_obj_new_float(z == UINT32_MAX ? INFINITY : z / 65536.0f);
    }
    return mp_obj_new_float(self->rays[i].depth);
}
static MP_DEFINE_CONST_FUN_OBJ_2(camera_depth_obj, camera_depth);

static mp_obj_t camera_transfers(mp_obj_t obj) {
    camera_t *self = MP_OBJ_TO_PTR(obj);
    return MP_OBJ_NEW_SMALL_INT(self->transfers);
}
static MP_DEFINE_CONST_FUN_OBJ_1(camera_transfers_obj, camera_transfers);

static const mp_rom_map_elem_t methods[] = {
    {MP_ROM_QSTR(MP_QSTR_sprites), MP_ROM_PTR(&camera_sprites_obj)},
    {MP_ROM_QSTR(MP_QSTR_move), MP_ROM_PTR(&camera_move_obj)},
    {MP_ROM_QSTR(MP_QSTR_texture), MP_ROM_PTR(&camera_texture_obj)},
    {MP_ROM_QSTR(MP_QSTR_transfers), MP_ROM_PTR(&camera_transfers_obj)},
    {MP_ROM_QSTR(MP_QSTR_look), MP_ROM_PTR(&camera_look_obj)},
    {MP_ROM_QSTR(MP_QSTR_fixed), MP_ROM_PTR(&camera_fixed_obj)},
    {MP_ROM_QSTR(MP_QSTR_stone), MP_ROM_PTR(&camera_stone_obj)},
    {MP_ROM_QSTR(MP_QSTR_shading), MP_ROM_PTR(&camera_shading_obj)},
    {MP_ROM_QSTR(MP_QSTR_map), MP_ROM_PTR(&camera_map_obj)},
    {MP_ROM_QSTR(MP_QSTR_render), MP_ROM_PTR(&camera_render_obj)},
    {MP_ROM_QSTR(MP_QSTR_depth), MP_ROM_PTR(&camera_depth_obj)},
};
static MP_DEFINE_CONST_DICT(camera_dict, methods);
static MP_DEFINE_CONST_OBJ_TYPE(camera_type, MP_QSTR_Raycaster, MP_TYPE_FLAG_NONE,
    make_new, camera_new, locals_dict, &camera_dict);

static const mp_rom_map_elem_t globals[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_s3raycast)},
    {MP_ROM_QSTR(MP_QSTR_Raycaster), MP_ROM_PTR(&camera_type)},
};
static MP_DEFINE_CONST_DICT(module_dict, globals);
const mp_obj_module_t s3raycast_module = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *)&module_dict,
};
MP_REGISTER_MODULE(MP_QSTR_s3raycast, s3raycast_module);
