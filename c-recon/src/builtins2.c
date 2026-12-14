/* tier: host_authored
 * provenance: 重建实现，逐分支镜像 rust/crates/core/src/parts/host_impl.rs 的 call()；
 *             未实现的 builtin 走 c_gap（见文件内 unimplemented 路径），不假装通过。
 * original_gap: 原版 libyoyo 各 builtin 的实参求值/副作用顺序未逐指令取证。
 *
 * Engine builtins that do not need instance geometry.
 *
 * Every branch here mirrors an arm of `call()` in
 * rust/crates/core/src/parts/host_impl.rs; the comment above each group names the
 * Rust line range it was ported from. Anything not listed here stays a host
 * gap on purpose: `scripts/batch_diff.py` classifies a body that calls an
 * unimplemented builtin as `c_gap` instead of pretending the diff passed.
 *
 * Drawing records the same four command queues as the VM. It is command-stream
 * evidence, not a rasterizer or an original-framebuffer oracle.
 */
#include "gml.h"

#define GM_STRING_REF_BASE 1099511627776.0   /* code_vm.rs:96 */

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* ---------------------------------------------------------------- helpers */

static GmInst* self_of(GmVM* vm) { return vm_inst(vm, vm->cur); }

static double field_or(GmInst* in, const char* name, double dflt) {
    if (!in) return dflt;
    for (int i = 0; i < in->nfields; i++)
        if (strcmp(in->fields[i].name, name) == 0) return in->fields[i].value;
    return dflt;
}

static void set_field(GmInst* in, const char* name, double v) {
    if (!in) return;
    for (int i = 0; i < in->nfields; i++)
        if (strcmp(in->fields[i].name, name) == 0) { in->fields[i].value = v; return; }
    if (in->nfields >= MAX_FIELDS) return;
    snprintf(in->fields[in->nfields].name, NAME_LEN, "%s", name);
    in->fields[in->nfields].value = v;
    in->nfields++;
}

/* code_vm.rs pool_index/gm_real_text. Static references resolve to STRG bytes
 * emitted from game.droid; runtime strings occupy the immediately following
 * slots, exactly like Scene::dynamic_strings. */
static int string_pool_index(Val v, int64_t* index) {
    if (!isfinite(v) || v < GM_STRING_REF_BASE) return 0;
    double offset = v - GM_STRING_REF_BASE;
    if (offset != floor(offset) || offset > 9007199254740991.0) return 0;
    *index = (int64_t)offset;
    return 1;
}

static void real_text(Val v, char* out, size_t n) {
    if (!isfinite(v)) { snprintf(out, n, "0"); return; }
    if (v == floor(v) && fabs(v) < 9.0e15) snprintf(out, n, "%lld", (long long)v);
    else snprintf(out, n, "%.2f", v);
}

void gm_fmt_num(char* buf, size_t n, double v) {
    if (v != v) { snprintf(buf, n, "NaN"); return; }
    if (v > 1.7976931348623157e308) { snprintf(buf, n, "inf"); return; }
    if (v < -1.7976931348623157e308) { snprintf(buf, n, "-inf"); return; }
    if (v == 0.0) { snprintf(buf, n, "%s", signbit(v) ? "-0" : "0"); return; }
    for (int dec = 0; dec <= 40; dec++) {
        char tmp[512];
        snprintf(tmp, sizeof tmp, "%.*f", dec, v);
        if (strtod(tmp, NULL) == v) { snprintf(buf, n, "%s", tmp); return; }
    }
    for (int sig = 15; sig <= 17; sig++) {
        snprintf(buf, n, "%.*g", sig, v);
        if (strtod(buf, NULL) == v) return;
    }
}

static int32_t draw_i32(Val value) {
    if (isfinite(value) && value == floor(value) &&
        value >= (double)INT32_MIN && value <= (double)INT32_MAX) return (int32_t)value;
    char number[512], message[600];
    gm_fmt_num(number, sizeof number, value);
    snprintf(message, sizeof message, "expected i32, got %s", number);
    gm_fail_msg(message);
    return 0;
}

const char* gm_arg_text(GmVM* vm, Val value, char* number_buf, size_t buf_len) {
    int64_t index;
    if (string_pool_index(value, &index)) {
        if (index >= 0 && index < GM_STRING_TABLE_LEN) {
            const char* text = gm_static_string((int32_t)index);
            if (text) return text;
        }
        int64_t slot = index - GM_STRING_TABLE_LEN;
        if (slot >= 0 && slot < vm->ndyn_strings) return vm->dynamic_strings[slot];
    }
    real_text(value, number_buf, buf_len);
    return number_buf;
}

static Val alloc_string(GmVM* vm, const char* text) {
    if (vm->ndyn_strings == vm->dyn_strings_cap) {
        int new_cap = vm->dyn_strings_cap ? vm->dyn_strings_cap * 2 : 16;
        if (new_cap <= vm->dyn_strings_cap) {
            gm_fail_msg("dynamic string table size overflow");
            return 0.0;
        }
        char** slots = realloc(vm->dynamic_strings, (size_t)new_cap * sizeof(*slots));
        if (!slots) {
            gm_fail_msg("dynamic string table allocation failed");
            return 0.0;
        }
        vm->dynamic_strings = slots;
        vm->dyn_strings_cap = new_cap;
    }
    size_t len = strlen(text);
    char* copy = malloc(len + 1);
    if (!copy) {
        gm_fail_msg("dynamic string allocation failed");
        return 0.0;
    }
    memcpy(copy, text, len + 1);
    int slot = vm->ndyn_strings++;
    vm->dynamic_strings[slot] = copy;
    return GM_STRING_REF_BASE + (double)GM_STRING_TABLE_LEN + (double)slot;
}

void gm_strings_free(GmVM* vm) {
    for (int i = 0; i < vm->ndyn_strings; i++) free(vm->dynamic_strings[i]);
    free(vm->dynamic_strings);
    vm->dynamic_strings = NULL;
    vm->dyn_strings_cap = 0;
    vm->ndyn_strings = 0;
}

Val gm_add(GmVM* vm, Val lhs, Val rhs) {
    int64_t li, ri;
    if (!string_pool_index(lhs, &li) && !string_pool_index(rhs, &ri)) return lhs + rhs;
    char lb[512], rb[512];
    const char* ls = gm_arg_text(vm, lhs, lb, sizeof lb);
    const char* rs = gm_arg_text(vm, rhs, rb, sizeof rb);
    size_t ll = strlen(ls), rl = strlen(rs);
    char* joined = malloc(ll + rl + 1);
    if (!joined) {
        gm_fail_msg("string concatenation allocation failed");
        return 0.0;
    }
    memcpy(joined, ls, ll);
    memcpy(joined + ll, rs, rl + 1);
    Val out = alloc_string(vm, joined);
    free(joined);
    return out;
}

/* host.c owns next_rand; the LCG must be the same one. */
int32_t gm_resolve_sel(GmVM* vm, Val sel) { return vm_resolve(vm, sel); }

/* Rust float-to-usize casts saturate: NaN/negative => 0, overflow => usize::MAX. */
static uint64_t room_target_from_gm(Val value) {
    if (isnan(value) || value <= 0.0) return 0;
    if (value >= 18446744073709551615.0) return UINT64_MAX;
    return (uint64_t)value;
}

static void queue_room_target(GmVM* vm, Val value) {
    vm->target_room_warp = room_target_from_gm(value);
    vm->has_room_warp = 1;
}

/* ------------------------------------------------------------------ maps */

typedef struct { double key, val; } GmKv;

void gm_vm_init_ext(GmVM* vm) {
    vm->display_w = 1136.0;
    vm->display_h = 640.0;
    vm->current_room = 0.0;
    vm->target_room_warp = 0;
    vm->has_room_warp = 0;
    vm->view_visible[0] = 1;
    for (int i = 0; i < 8; i++) { vm->view_pos[i][0] = vm->view_pos[i][1] = 0.0;
        vm->view_port[i][0] = vm->display_w; vm->view_port[i][1] = vm->display_h; }
    vm->current_font = 0.0;
    vm->draw_color = -1;
    vm->draw_alpha = 1.0;
    vm->next_spawn_seq = 1;
    vm->site_code = 0;
    vm->site_offset = 0;
    vm->next_map_id = 1;
    vm->nmaps = 0;
    vm->nini = 0;
    vm->ini_open_file = 0.0;
    vm->next_part_type = 1.0;
    vm->next_part_system = 1.0;
    vm->npart_types = 0;
}

static int map_slot(GmVM* vm, int id, int create) {
    for (int i = 0; i < vm->nmaps; i++) if (vm->maps[i].id == id) return i;
    if (!create || vm->nmaps >= GM_MAX_MAPS) return -1;
    int i = vm->nmaps++;
    vm->maps[i].id = id;
    vm->maps[i].n = 0;
    return i;
}

static double map_get(GmVM* vm, int id, double key) {
    int i = map_slot(vm, id, 0);
    if (i < 0) return 0.0;
    for (int k = 0; k < vm->maps[i].n; k++)
        if (vm->maps[i].kv[k].key == key) return vm->maps[i].kv[k].val;
    return 0.0;
}

static void map_put(GmVM* vm, int id, double key, double val) {
    int i = map_slot(vm, id, 1);
    if (i < 0) return;
    for (int k = 0; k < vm->maps[i].n; k++)
        if (vm->maps[i].kv[k].key == key) { vm->maps[i].kv[k].val = val; return; }
    if (vm->maps[i].n >= GM_MAP_MAX) return;
    vm->maps[i].kv[vm->maps[i].n].key = key;
    vm->maps[i].kv[vm->maps[i].n].val = val;
    vm->maps[i].n++;
}

/* Liang-Barsky moved to collision.c (gm_seg_hits_box) so collision_line and the
 * unit tests share one geometry path; see gm_line_hits_instance there for the
 * broad-phase box. */

static void record_sprite(GmVM* vm, const Val* a) {
    int32_t sprite = draw_i32(a[0]);
    int32_t color = vm->fog_enabled ? vm->fog_color : draw_i32(a[7]);
    GmDrawCommand* c = gm_draw_push(vm, GM_DRAW_SPRITE);
    if (!c) return;
    c->u.sprite.sprite = sprite;
    c->u.sprite.frame = a[1];
    c->u.sprite.x = a[2];
    c->u.sprite.y = a[3];
    c->u.sprite.scale_x = a[4];
    c->u.sprite.scale_y = a[5];
    c->u.sprite.rotation = a[6];
    c->u.sprite.color = color;
    c->u.sprite.alpha = a[8];
    c->u.sprite.fog = vm->fog_enabled;
}

static void record_text(GmVM* vm, const Val* a, int colored) {
    int32_t color = colored ? draw_i32(a[3]) : vm->draw_color;
    GmDrawCommand* c = gm_draw_push(vm, GM_DRAW_TEXT);
    if (!c) return;
    c->u.text.x = a[0];
    c->u.text.y = a[1];
    c->u.text.text = a[2];
    c->u.text.color = color;
    c->u.text.alpha = colored ? a[7] : vm->draw_alpha;
    c->u.text.font = (int32_t)vm->current_font;
}

static void record_background(GmVM* vm, const Val* a, int extended) {
    int32_t background = draw_i32(a[0]);
    int32_t color = extended ? draw_i32(a[6]) : -1;
    GmDrawCommand* c = gm_draw_push(vm, GM_DRAW_BACKGROUND);
    if (!c) return;
    c->u.background.background = background;
    c->u.background.x = a[1];
    c->u.background.y = a[2];
    c->u.background.scale_x = extended ? a[3] : 1.0;
    c->u.background.scale_y = extended ? a[4] : 1.0;
    c->u.background.rotation = extended ? a[5] : 0.0;
    c->u.background.color = color;
    c->u.background.alpha = extended ? a[7] : vm->draw_alpha;
}

/* --------------------------------------------------------------- builtins */

int gm_call_ext(GmVM* vm, const char* name, int argc, const Val* a, Val* out) {
    *out = 0.0;

    /* host_impl.rs:314 window/display */
    if (!strcmp(name, "display_get_width") || !strcmp(name, "window_get_width")) { *out = vm->display_w; return 1; }
    if (!strcmp(name, "display_get_height") || !strcmp(name, "window_get_height")) { *out = vm->display_h; return 1; }

    /* host_impl.rs:534 point_direction */
    if (!strcmp(name, "point_direction")) {
        double dir = atan2(-(a[3] - a[1]), a[2] - a[0]) * 180.0 / M_PI;
        if (dir < 0.0) dir += 360.0;
        *out = dir;
        return 1;
    }

    /* host_impl.rs:332 irandom_range / 860 random / 328 randomize */
    if (!strcmp(name, "irandom_range")) {
        double lo = a[0] < a[1] ? a[0] : a[1];
        double hi = a[0] < a[1] ? a[1] : a[0];
        double span = (hi - lo + 1.0) > 1.0 ? (hi - lo + 1.0) : 1.0;
        double r = gm_next_rand(vm);
        double v = floor(lo + r * span);
        *out = v < hi ? v : hi;
        return 1;
    }
    if (!strcmp(name, "random")) { *out = gm_next_rand(vm) * a[0]; return 1; }
    if (!strcmp(name, "randomize")) { gm_rng_add(vm, 0x9e3779b97f4a7c15ULL); return 1; }

    /* host_impl.rs:856 object_exists */
    if (!strcmp(name, "object_exists")) { *out = gm_object_exists((int32_t)a[0]) ? 1.0 : 0.0; return 1; }

    /* host_impl.rs:506 motion_set / 518 move_towards_point */
    if (!strcmp(name, "motion_set") || !strcmp(name, "move_towards_point")) {
        double dir;
        double spd;
        if (!strcmp(name, "motion_set")) {
            dir = a[0];
            spd = a[1];
        } else {
            GmInst* in = self_of(vm);
            double ix = field_or(in, "x", 0.0);
            double iy = field_or(in, "y", 0.0);
            dir = atan2(-(a[1] - iy), a[0] - ix) * 180.0 / M_PI;
            if (dir < 0.0) dir += 360.0;
            spd = a[2];
        }
        double rad = dir * M_PI / 180.0;
        GmInst* in = self_of(vm);
        set_field(in, "direction", dir);
        set_field(in, "speed", spd);
        set_field(in, "hspeed", spd * cos(rad));
        set_field(in, "vspeed", -spd * sin(rad));
        return 1;
    }

    /* host_impl.rs:184 instance_activate_region — activate whatever falls in
     * the rectangle; the VM ignores the fifth argument and does not look at
     * the `inside` flag, so neither does this. */
    if (!strcmp(name, "instance_activate_region")) {
        double x0 = a[0], y0 = a[1];
        double x1 = x0 + a[2], y1 = y0 + a[3];
        for (int i = 0; i < vm->ninst; i++) {
            GmInst* in = &vm->inst[i];
            if (!in->alive) continue;
            double ix = field_or(in, "x", 0.0);
            double iy = field_or(in, "y", 0.0);
            if (ix >= x0 && ix <= x1 && iy >= y0 && iy <= y1) in->active = 1;
        }
        return 1;
    }
    /* host_impl.rs:201 instance_deactivate_region is a no-op in the VM — the
     * region test was never implemented there. Deactivating here would make
     * this host stricter than the interpreter and change every dependent
     * collision result. */
    if (!strcmp(name, "instance_deactivate_region")) return 1;

    /* host_impl.rs: room builtins queue a target for the client WARP boundary;
     * action_current_room reads the current id instead of acting as a no-op. */
    if (!strcmp(name, "action_current_room")) { *out = vm->current_room; return 1; }
    if (!strcmp(name, "room_goto")) { queue_room_target(vm, a[0]); return 1; }
    if (!strcmp(name, "room_restart")) { queue_room_target(vm, vm->current_room); return 1; }
    if (!strcmp(name, "game_restart")) { vm->target_room_warp = 0; vm->has_room_warp = 1; return 1; }

    /* host_impl.rs:375 file_exists / file_delete: no disk dir is configured for
     * a single body, so both reduce to the in-memory ini view. */
    if (!strcmp(name, "file_exists")) {
        for (int i = 0; i < vm->nini; i++)
            if (vm->ini[i].file == a[0]) { *out = 1.0; return 1; }
        return 1;
    }
    if (!strcmp(name, "file_delete")) return 1;

    /* host_impl.rs draw state + the four command queues. */
    if (!strcmp(name, "draw_set_font")) { vm->current_font = a[0]; return 1; }
    if (!strcmp(name, "draw_set_color")) { vm->draw_color = draw_i32(a[0]); return 1; }
    if (!strcmp(name, "draw_set_alpha")) { vm->draw_alpha = a[0]; return 1; }
    if (!strcmp(name, "draw_sprite_ext")) { record_sprite(vm, a); return 1; }
    if (!strcmp(name, "draw_sprite")) {
        Val args[9] = { a[0], a[1], a[2], a[3], 1.0, 1.0, 0.0, -1.0, vm->draw_alpha };
        record_sprite(vm, args);
        return 1;
    }
    if (!strcmp(name, "draw_self")) {
        static const char* fields[9] = {
            "sprite_index", "image_index", "x", "y", "image_xscale", "image_yscale",
            "image_angle", "image_blend", "image_alpha"
        };
        Val args[9];
        for (int k = 0; k < 9; k++) args[k] = GM_READ(vm, -1, fields[k]);
        record_sprite(vm, args);
        return 1;
    }
    if (!strcmp(name, "draw_text")) { record_text(vm, a, 0); return 1; }
    if (!strcmp(name, "draw_text_color")) { record_text(vm, a, 1); return 1; }
    if (!strcmp(name, "draw_healthbar")) {
        int32_t back = draw_i32(a[5]), min = draw_i32(a[6]), max = draw_i32(a[7]);
        GmDrawCommand* c = gm_draw_push(vm, GM_DRAW_HEALTHBAR);
        if (c) {
            c->u.healthbar.x1 = a[0]; c->u.healthbar.y1 = a[1];
            c->u.healthbar.x2 = a[2]; c->u.healthbar.y2 = a[3];
            c->u.healthbar.amount = a[4];
            c->u.healthbar.back_col = back;
            c->u.healthbar.min_col = min;
            c->u.healthbar.max_col = max;
        }
        return 1;
    }
    if (!strcmp(name, "draw_background")) { record_background(vm, a, 0); return 1; }
    if (!strcmp(name, "draw_background_ext")) { record_background(vm, a, 1); return 1; }

    /* host_impl.rs:609-640 ds_map */
    if (!strcmp(name, "ds_map_create")) { *out = (Val)vm->next_map_id++; map_slot(vm, (int)*out, 1); return 1; }
    if (!strcmp(name, "ds_map_destroy")) {
        int id = (int)a[0];
        for (int i = 0; i < vm->nmaps; i++)
            if (vm->maps[i].id == id) { vm->maps[i] = vm->maps[--vm->nmaps]; break; }
        return 1;
    }
    if (!strcmp(name, "ds_map_find_value")) { *out = map_get(vm, (int)a[0], a[1]); return 1; }
    if (!strcmp(name, "ds_map_replace") || !strcmp(name, "ds_map_add")) {
        map_put(vm, (int)a[0], a[1], a[2]);
        return 1;
    }
    if (!strcmp(name, "ds_map_secure_save")) return 1;

    /* host_impl.rs:392-460 ini: in-memory (key, section, file) triples keyed by
     * the string reference; a reference and its text are interchangeable while
     * every key comes from the same bytecode constants. */
    if (!strcmp(name, "ini_open")) { vm->ini_open_file = a[0]; return 1; }
    if (!strcmp(name, "ini_close")) return 1;
    if (!strcmp(name, "ini_read_real")) {
        for (int i = 0; i < vm->nini; i++)
            if (vm->ini[i].file == vm->ini_open_file && vm->ini[i].sec == a[0] && vm->ini[i].key == a[1]) {
                *out = vm->ini[i].val;
                return 1;
            }
        *out = a[2];
        return 1;
    }
    if (!strcmp(name, "ini_write_real")) {
        for (int i = 0; i < vm->nini; i++)
            if (vm->ini[i].file == vm->ini_open_file && vm->ini[i].sec == a[0] && vm->ini[i].key == a[1]) {
                vm->ini[i].val = a[2];
                return 1;
            }
        if (vm->nini < GM_INI_MAX) {
            vm->ini[vm->nini].file = vm->ini_open_file;
            vm->ini[vm->nini].sec = a[0];
            vm->ini[vm->nini].key = a[1];
            vm->ini[vm->nini].val = a[2];
            vm->nini++;
        }
        return 1;
    }

    /* host_impl.rs:650-690 particles: ids are handed out, setters are no-ops
     * because no dumped field can observe them. */
    if (!strcmp(name, "part_type_create")) { *out = vm->next_part_type; vm->next_part_type += 1.0; vm->npart_types++; return 1; }
    if (!strcmp(name, "part_system_create")) {
        /* host_impl.rs:644 — a fresh id per call, starting at 1 */
        *out = vm->next_part_system;
        if (vm->npart_systems < 64) vm->part_systems[vm->npart_systems++] = *out;
        vm->next_part_system += 1.0;
        return 1;
    }
    if (!strcmp(name, "part_particles_create")) {
        /* host_impl.rs:727 — the system must have been created first, and the
         * error text is the VM's. A live system would also spin the RNG once
         * per particle, which is not modelled: refuse loudly rather than let a
         * silently-diverging body diff as identical. */
        double sys = a[0];
        int found = 0;
        for (int i = 0; i < vm->npart_systems; i++)
            if (vm->part_systems[i] == sys) { found = 1; break; }
        if (!found) {
            char m[128];
            snprintf(m, sizeof m, "part_particles_create: unknown particle system %g", sys);
            gm_fail_msg(m);
            return 1;
        }
        gm_fail_msg("part_particles_create: live particle system not modelled");
        return 1;
    }
    if (!strncmp(name, "part_", 5)) return 1;

    /* host_impl.rs: platform stubs that must not stop a body */
    if (!strcmp(name, "iap_acquire") || !strcmp(name, "iap_purchase_details") ||
        !strcmp(name, "ads_disable") || !strcmp(name, "AdColony_Init") ||
        !strcmp(name, "AdColony_ShowVideo") || !strcmp(name, "shop_leave_rating") ||
        !strcmp(name, "application_surface_enable") ||
        !strcmp(name, "device_mouse_dbclick_enable") || !strcmp(name, "mouse_clear")) return 1;

    if (!strcmp(name, "device_mouse_x") || !strcmp(name, "device_mouse_y")) { *out = 0.0; return 1; }
    if (!strcmp(name, "device_mouse_check_button") ||
        !strcmp(name, "device_mouse_check_button_pressed") ||
        !strcmp(name, "device_mouse_check_button_released") ||
        !strcmp(name, "mouse_check_button_pressed")) { *out = 0.0; return 1; }

    /* host_impl.rs:264 collision_point — inclusive box test on the instance's
     * own box; with prec=1 the point must also land on a mask pixel. */
    if (!strcmp(name, "collision_point")) {
        double px = a[0], py = a[1];
        int32_t s = (int32_t)a[2];
        int prec = a[3] >= 0.5;
        int notme = a[4] >= 0.5;
        int32_t ids[MAX_ENV_SEL];
        int n = vm_select(vm, (Val)s, ids, MAX_ENV_SEL);
        for (int i = 0; i < n; i++) {
            if (notme && ids[i] == vm->cur) continue;
            double l, r, t, b;
            if (!gm_instance_box(vm, ids[i], &l, &r, &t, &b)) continue;
            if (!(px >= l && px <= r && py >= t && py <= b)) continue;
            if (prec && gm_mask_point_test(vm, ids[i], px, py) == 0) continue;
            *out = ids[i];
            return 1;
        }
        *out = -4.0;
        return 1;
    }

    /* Pooled strings retain both their reference numbering and their bytes:
     * draw_text resolves the same pool when the command stream is dumped. */
    if (!strcmp(name, "string")) {
        int64_t index;
        if (string_pool_index(a[0], &index)) { *out = a[0]; return 1; }
        char text[512];
        real_text(a[0], text, sizeof text);
        *out = alloc_string(vm, text);
        return 1;
    }
    if (!strcmp(name, "string_format")) {
        int tot = (int)a[1]; if (tot < 0) tot = 0;
        int dec = (int)a[2]; if (dec < 0) dec = 0;
        int64_t index;
        char number[512];
        const char* raw;
        if (string_pool_index(a[0], &index)) raw = gm_arg_text(vm, a[0], number, sizeof number);
        else {
            snprintf(number, sizeof number, "%.*f", dec, a[0]);
            raw = number;
        }
        size_t len = strlen(raw), pad = (size_t)tot > len ? (size_t)tot - len : 0;
        char* text = malloc(pad + len + 1);
        if (!text) { gm_fail_msg("string_format allocation failed"); return 1; }
        memset(text, '0', pad);
        memcpy(text + pad, raw, len + 1);
        *out = alloc_string(vm, text);
        free(text);
        return 1;
    }
    if (!strcmp(name, "string_digits")) {
        char number[512];
        const char* raw = gm_arg_text(vm, a[0], number, sizeof number);
        size_t len = strlen(raw), used = 0;
        char* text = malloc(len + 1);
        if (!text) { gm_fail_msg("string_digits allocation failed"); return 1; }
        for (size_t k = 0; k < len; k++)
            if (raw[k] >= '0' && raw[k] <= '9') text[used++] = raw[k];
        text[used] = '\0';
        *out = alloc_string(vm, text);
        free(text);
        return 1;
    }

    /* host_impl.rs collision_line: first instance whose box the segment
     * touches, -4 when none. With prec=1 the box is only the broad phase; the
     * segment then has to touch a mask pixel (gm_line_mask_test), and a target
     * with no mask data keeps the box verdict. */
    if (!strcmp(name, "collision_line")) {
        double x1 = a[0], y1 = a[1], x2 = a[2], y2 = a[3];
        int32_t s = (int32_t)a[4];
        int prec = a[5] >= 0.5;
        int notme = a[6] >= 0.5;
        int32_t ids[MAX_ENV_SEL];
        int n = vm_select(vm, (Val)s, ids, MAX_ENV_SEL);
        *out = -4.0;
        for (int i = 0; i < n; i++) {
            if (notme && ids[i] == vm->cur) continue;
            /* Broad phase: the runner's half-open box and Liang-Barsky live in
             * collision.c (gm_line_hits_instance) so the unit tests share the
             * exact path collision_line takes. */
            if (!gm_line_hits_instance(vm, ids[i], x1, y1, x2, y2)) continue;
            if (prec && gm_line_mask_test(vm, ids[i], x1, y1, x2, y2) == 0) continue;
            *out = ids[i];
            return 1;
        }
        return 1;
    }

    /* host_impl.rs:784 d3d_set_fog feeds the next sprite's color/flood flag. */
    if (!strcmp(name, "d3d_set_fog")) {
        vm->fog_enabled = a[0] >= 0.5;
        if (vm->fog_enabled) vm->fog_color = draw_i32(a[1]);
        return 1;
    }
    /* host_impl.rs:213 audio_sound_gain mutates the voice command, not state */
    if (!strcmp(name, "audio_sound_gain")) return 1;

    /* host_impl.rs:882 action_bounce flips the instance's velocity fields */
    if (!strcmp(name, "action_bounce") || !strcmp(name, "move_bounce_all") ||
        !strcmp(name, "move_bounce_solid")) {
        GmInst* in = self_of(vm);
        if (in) {
            for (int i = 0; i < in->nfields; i++) {
                if (!strcmp(in->fields[i].name, "hspeed") || !strcmp(in->fields[i].name, "vspeed"))
                    in->fields[i].value = -in->fields[i].value;
            }
        }
        return 1;
    }
    /* host_impl.rs:774 mp_potential_step: try 0, +-10, ... +-90 degrees and take
     * the first candidate whose box does not overlap a solid (par_wall = 34)
     * instance; it writes x/y/direction/speed and returns 1 when it reached
     * within one step of the target. Treating it as a no-op left CODE 152
     * stationary while the VM moved it. */
    if (!strcmp(name, "mp_potential_step")) {
        double tx = a[0], ty = a[1], step = a[2];
        int check_all = a[3] >= 0.5;
        GmInst* self = self_of(vm);
        double ix = field_or(self, "x", 0.0), iy = field_or(self, "y", 0.0);
        int32_t mask = (int32_t)field_or(self, "mask_index", -1.0);
        int32_t spr = (int32_t)field_or(self, "sprite_index", -1.0);
        double sx = field_or(self, "image_xscale", 1.0);
        double sy = field_or(self, "image_yscale", 1.0);
        double ang = field_or(self, "image_angle", 0.0);
        double base = atan2(-(ty - iy), tx - ix) * 180.0 / M_PI;
        if (base < 0.0) base += 360.0;
        int found = 0;
        double nx = 0.0, ny = 0.0, ndir = 0.0;
        for (int deg = 0; deg <= 9 && !found; deg++) {
            for (int sgn = 0; sgn < 2; sgn++) {
                double sign = (sgn == 0) ? 1.0 : -1.0;
                double cand = fmod(base + (double)deg * 10.0 * sign, 360.0);
                if (cand < 0.0) cand += 360.0;
                double rad = cand * M_PI / 180.0;
                double cx = ix + step * cos(rad);
                double cy = iy - step * sin(rad);
                double l, r, t, b;
                gm_box_at(mask, spr, cx, cy, sx, sy, ang, &l, &r, &t, &b);
                int collides = 0;
                for (int i = 0; i < vm->ninst && !collides; i++) {
                    GmInst* o = &vm->inst[i];
                    if (o->id == vm->cur || !o->alive || !o->active) continue;
                    int solid = check_all ? 1
                                          : (o->object == 34 || gm_object_is_a(o->object, 34));
                    if (!solid) continue;
                    double ol, orr, ot, ob;
                    if (!gm_instance_box(vm, o->id, &ol, &orr, &ot, &ob)) continue;
                    if (l <= orr && r >= ol && t <= ob && b >= ot) collides = 1;
                }
                if (!collides) { nx = cx; ny = cy; ndir = cand; found = 1; break; }
                if (deg == 0) break;   /* do not repeat delta = 0 for both signs */
            }
        }
        if (found) {
            set_field(self, "x", nx);
            set_field(self, "y", ny);
            set_field(self, "direction", ndir);
            set_field(self, "speed", step);
            double dx = nx - tx, dy = ny - ty;
            *out = (dx * dx + dy * dy <= step * step) ? 1.0 : 0.0;
        } else {
            set_field(self, "speed", 0.0);
            *out = 0.0;
        }
        return 1;
    }

    return 0;   /* not handled: caller falls through to the unimplemented path */
}
