/* GmVM host interface for IR lowered to C (see scripts/ir_to_c.py).
 *
 * The generated functions are the shipped control flow; this header only
 * supplies the primitives they call. Keep it small and auditable: every macro
 * below exists because a bytecode opcode needs it.
 */
#ifndef GML_H
#define GML_H

#include <stddef.h>
#include <stdint.h>
#include <setjmp.h>

typedef double Val;
typedef struct GmVM GmVM;

/* GML reals. String references keep the VM's encoding: pool refs live at or
 * above 2^40 so they can never collide with gameplay numbers. */
#define VAL(x)        ((Val)(x))
#define STR_REF(id)   (1099511627776.0 + (double)(id))
#define TRUTH(v)      ((v) >= 0.5)
#define BOOL(v)       (((v) >= 0.5) ? 1.0 : 0.0)
#define NOT(v)        (((v) >= 0.5) ? 0.0 : 1.0)
#define NUMBOOL(c)    ((c) ? 1.0 : 0.0)
#define TO_INT(v)     ((double)(int64_t)(v))
#define BAND(a, b)    ((double)((int32_t)(int64_t)(a) & (int32_t)(int64_t)(b)))
/* Division reports a zero divisor the way the VM does instead of silently
 * yielding 0 — eight bodies in the corpus divide by a zero-initialised field
 * and the interpreter refuses them. */
Val  gm_div(Val a, Val b);
Val  gm_add(GmVM* vm, Val a, Val b);
#define GM_DIV(a, b)  gm_div((a), (b))
#define GM_ADD(a, b)  gm_add((vm), (a), (b))

#define MAX_INST      2048  /* largest shipped room: 1472 placements + spawns */
#define MAX_FIELDS    256
#define MAX_ARRAYS    256
#define MAX_GLOBALS   512
#define MAX_ENV        32
#define MAX_ENV_SEL    MAX_INST
#define GM_MAX_DRAWS   8192
#define NAME_LEN       48

typedef struct { char name[NAME_LEN]; Val value; } GmField;
typedef struct { char name[NAME_LEN]; int32_t index; Val value; } GmArraySlot;

typedef struct {
    int32_t id;
    int32_t object;
    int alive;
    int active;
    uint64_t spawn_seq;
    GmField fields[MAX_FIELDS];
    int nfields;
    GmArraySlot arrays[MAX_ARRAYS];
    int narrays;
    int32_t alarms[12];
} GmInst;

typedef struct { char name[NAME_LEN]; Val value; } GmGlobal;
typedef struct { int32_t object, type, subtype, code; } GmEventRow;
typedef struct {
    int32_t instance_id, object_id, creation_code_id;
    int32_t x, y;
    double scale_x, scale_y, angle;
} GmRoomPlacement;
typedef struct { int32_t instance_id, object_id, code_id; } GmRoomBinding;
typedef struct { int visible; double xview, yview, wport, hport; } GmRoomView;
typedef struct {
    int32_t width, height, speed;
    const GmRoomPlacement* objects; int nobjects;
    const GmRoomBinding* bindings; int nbindings;
    const GmRoomView* views; int nviews;
} GmRoom;
extern const GmRoom GM_ROOMS[];
extern const int GM_ROOM_COUNT;

#define GM_MAX_MAPS 8
#define GM_MAP_MAX 32
#define GM_INI_MAX 64

typedef enum {
    GM_DRAW_SPRITE = 0,
    GM_DRAW_TEXT = 1,
    GM_DRAW_HEALTHBAR = 2,
    GM_DRAW_BACKGROUND = 3,
} GmDrawKind;

typedef struct {
    GmDrawKind kind;
    int32_t code, instance, view, phase;
    int64_t offset;
    double depth;
    int emit_order;
    union {
        struct {
            int32_t sprite, color;
            double frame, x, y, scale_x, scale_y, rotation, alpha;
            int fog;
        } sprite;
        struct {
            Val text;
            double x, y, alpha;
            int32_t color, font;
        } text;
        struct {
            double x1, y1, x2, y2, amount;
            int32_t back_col, min_col, max_col;
        } healthbar;
        struct {
            int32_t background, color;
            double x, y, scale_x, scale_y, rotation, alpha;
        } background;
    } u;
} GmDrawCommand;

struct GmVM {
    int32_t cur;                 /* current self */
    int32_t other;               /* `other` for collision dispatch, -1 when unset */
    /* pseudo-fields the VM answers for selector -1 (Scene::read special cases) */
    double  score;
    int32_t view;
    double  room_width, room_height;
    /* state the ext builtins own (c-recon/src/builtins2.c) */
    double  display_w, display_h, current_room;
    uint64_t target_room_warp;
    int     has_room_warp;       /* independent of target 0 / negative GML cast */
    int     view_visible[8];
    double  view_pos[8][2];      /* view_xview / view_yview */
    double  view_port[8][2];     /* view_wport / view_hport */
    int     view_port_set[8];
    double  current_font;
    int32_t draw_color;
    double  draw_alpha;
    int32_t site_code;
    int64_t site_offset;
    int     fog_enabled;
    int32_t fog_color;
    int     draw_phase;           /* 0 = room, 1 = Draw GUI */
    int     has_draw_depth;
    double  draw_depth;
    GmDrawCommand draws[GM_MAX_DRAWS];
    int     ndraws;
    char**  dynamic_strings;
    int     dyn_strings_cap;
    uint64_t next_spawn_seq;
    struct { int32_t id; int n; struct { double key, val; } kv[GM_MAP_MAX]; } maps[GM_MAX_MAPS];
    int     nmaps;
    int32_t next_map_id;
    struct { double file, sec, key, val; } ini[GM_INI_MAX];
    int     nini;
    double  ini_open_file;
    double  next_part_type;
    double  next_part_system;
    double  part_systems[64];
    int     npart_systems;
    int     ndyn_strings;        /* dynamic pool slots handed out */
    int     npart_types;
    GmInst inst[MAX_INST];
    int ninst;
    GmGlobal globals[MAX_GLOBALS];
    int nglobals;
    uint64_t rng;
    /* with-environment frames: selector results and cursor */
    struct { int32_t ids[MAX_ENV_SEL]; int n; int pos; int32_t prev; } env[MAX_ENV];
    int nenv;
};

/* Error channel: the VM aborts a body on a bad receiver or a zero divisor and
 * reports why. Returning 0 instead made the C side silently succeed where the
 * interpreter refused, which no differential can call equivalent. */
extern jmp_buf gm_error_jmp;
extern int gm_error_active;
void gm_fail(const char* what, int32_t selector);
void gm_fail_msg(const char* msg);
extern char gm_error_msg[128];

/* lifecycle */
void  vm_init(GmVM* vm, int32_t self);
void  gm_vm_init_ext(GmVM* vm);
double gm_next_rand(GmVM* vm);
void   gm_rng_add(GmVM* vm, uint64_t delta);
int    gm_call_ext(GmVM* vm, const char* name, int argc, const Val* a, Val* out);
GmInst* vm_inst(GmVM* vm, int32_t id);
GmInst* vm_add(GmVM* vm, int32_t id, int32_t object);
int32_t vm_first_of_object(GmVM* vm, int32_t object);   /* -1 when none */
int     vm_select(GmVM* vm, Val selector, int32_t* out, int max);

/* selector resolution: -1 current, -5 global sentinel, -2 other, >=0 object */
int32_t vm_resolve(GmVM* vm, Val selector);

/* field / array access used by generated code */
Val   GM_READ(GmVM* vm, int32_t selector, const char* name);
void  GM_WRITE(GmVM* vm, int32_t selector, const char* name, Val value);
#define GM_SITE(vm, code, offset) do { (vm)->site_code = (code); (vm)->site_offset = (offset); } while (0)
/* fixture helpers: address one instance by id, bypassing selector semantics */
void  vm_set_field(GmVM* vm, int32_t id, const char* name, Val value);
void  vm_set_array(GmVM* vm, int32_t id, const char* name, int32_t index, Val value);
Val   GM_READ_ARR(GmVM* vm, Val target, const char* name, Val index);
void  GM_WRITE_ARR(GmVM* vm, Val target, const char* name, Val index, Val value);

/* builtin dispatch; argc is the shipped arity */
Val   GM_CALL(GmVM* vm, const char* name, int argc, ...);

/* GML draw command recording and the real Draw/Draw GUI scheduler. Text is
 * resolved at dump time so pooled string identity and payload share one pool. */
void  gm_draw_clear(GmVM* vm);
int   gm_draw_view(GmVM* vm, int32_t view);
GmDrawCommand* gm_draw_push(GmVM* vm, GmDrawKind kind);
const char* gm_arg_text(GmVM* vm, Val value, char* number_buf, size_t buf_len);
void  gm_fmt_num(char* buf, size_t buf_len, double value);
void  gm_strings_free(GmVM* vm);

/* geometry: emitted by rust/crates/asset/examples/dump_sprites_c.rs */
typedef struct {
    int32_t id, width, height, origin_x, origin_y;
    int32_t has_bbox, l, r, t, b;   /* recorded manual SPRT box when has_bbox */
    int32_t frames;
} GmSprite;
extern const GmSprite GM_SPRITES[];
extern const int GM_SPRITE_COUNT;

/* Collision mask bitmaps, emitted from the same SPRT records. Rows are padded
 * to whole bytes and bit 0x80 is the leftmost pixel, exactly like
 * `CollisionMask::pixel` in the asset crate. A sprite with no mask data keeps
 * the bounding-box behaviour; `gm_mask_frame` reports the difference instead of
 * returning an empty mask. */
typedef struct {
    int32_t width, height;
    const unsigned char* bits;
} GmMaskFrame;
typedef struct {
    int32_t sprite;
    const GmMaskFrame* frames;
    int32_t nframes;
} GmMaskSprite;
extern const GmMaskSprite GM_SPRITE_MASKS[];
extern const int GM_SPRITE_MASK_COUNT;

/* collision (c-recon/src/collision.c) */
int32_t gm_instance_place(GmVM* vm, int32_t self, Val x, Val y, int32_t obj);
int     gm_place_meeting(GmVM* vm, int32_t self, Val x, Val y, int32_t obj);
/* Mask lookup and the collision_line(prec=1) walk. `gm_line_mask_test` returns
 * -1 when the target has no mask data (caller keeps the bbox verdict), 0 when
 * the segment touches no mask pixel, 1 when it does. */
int     gm_mask_frame(int32_t sprite, int32_t frame,
                      const unsigned char** bits, int32_t* w, int32_t* h);
int     gm_line_mask_test(GmVM* vm, int32_t tid,
                          double x1, double y1, double x2, double y2);
int     gm_mask_point_test(GmVM* vm, int32_t tid, double px, double py);

/* object creation + Create dispatch (c-recon/src/objects.c) */
int32_t gm_instance_create(GmVM* vm, int32_t self, Val x, Val y, int32_t obj);
int32_t gm_instance_create_placed(GmVM* vm, int32_t id, int32_t obj, Val x, Val y);
int     gm_dispatch_create(GmVM* vm, int32_t id);
int     gm_dispatch_body(GmVM* vm, int32_t id, int code);
int     gm_dispatch_event(GmVM* vm, int32_t id, int type, int subtype);
/* Field helpers objects.c shares with the tick integration. */
double  gm_field_or(GmInst* in, const char* name, double dflt);
GmField* gm_find_field(GmInst* in, const char* name);
void    gm_set_field(GmInst* in, const char* name, double v);
/* One scheduler tick: alarm decrement/dispatch (event 2), Step (3,0), then the
 * standard motion integration. */
int     gm_tick(GmVM* vm);
extern int gm_missing_body_code;
extern int gm_dispatch_code;
/* object table accessors (c-recon/gen/objects_data.c, generated) */
int32_t gm_object_sprite(int32_t id);
double  gm_object_depth(int32_t id);
int     gm_object_create_code(int32_t id);
int     gm_object_parent_count(int32_t id);
int32_t gm_object_parent(int32_t id, int index);
int     gm_object_exists(int32_t id);
int     gm_object_persistent(int32_t id);
int32_t gm_object_id_at(int index);
const char* gm_object_name(int32_t id);
/* event table: own event first, then the first ancestor carrying one */
int     gm_event_code(int32_t object, int32_t type, int32_t subtype);
int     gm_event_code_chain(int32_t object, int32_t type, int32_t subtype);
/* register every declared object's parent chain into the collision graph */
void    gm_objects_register_parents(void);
extern const int GM_OBJECT_COUNT;
extern const int GM_STRING_TABLE_LEN;
const char* gm_static_string(int32_t index);
/* audio voices (c-recon/src/objects.c) */
double  gm_audio_play(Val sound, Val priority, int looping);
int     gm_audio_is_playing(Val sound);
void    gm_audio_stop_sound(Val sound);
void    gm_audio_stop_all(void);
void    gm_audio_pause_all(void);
void    gm_audio_resume_all(void);

/* object inheritance (c-recon/src/collision.c) */
int     gm_object_is_a(int32_t object, int32_t sel);
int     gm_sprite_frames(int32_t sprite);
int     gm_instance_box(GmVM* vm, int32_t id, double* l, double* r, double* t, double* b);
/* PreciseCollision on two instances, without the broad-phase box. */
int     gm_precise_overlap(GmVM* vm, int32_t a, double ax, double ay, int32_t b);
/* Rect-injecting variant: rect_* are {left, right, top, bottom}, as the runner's
 * PreciseCollision receives them. */
int     gm_precise_rects(GmVM* vm, int32_t a, const double* rect_a, int32_t b,
                         const double* rect_b);
int     gm_box_at(int32_t mask, int32_t sprite, double x, double y,
                  double sx, double sy, double angle,
                  double* l, double* r, double* t, double* b);
/* collision_line broad phase (half-open box on the inclusive integer edges) and
 * the shared Liang-Barsky slab test it runs. */
int     gm_seg_hits_box(double x1, double y1, double x2, double y2,
                        double l, double r, double t, double b);
int     gm_line_hits_instance(GmVM* vm, int32_t id, double x1, double y1,
                              double x2, double y2);

/* collision parent graph (c-recon/src/collision.c) */
void    gm_collision_add_parent(int32_t child, int32_t parent);
void    gm_collision_clear_parents(void);
Val     gm_distance_to_object(GmVM* vm, int32_t self, Val obj);

/* room transition lifecycle (c-recon/src/rooms.c) */
int     gm_room_transition(GmVM* vm, uint64_t room_id);
int     gm_room_consume_warp(GmVM* vm);

/* with-environment (pushenv/popenv) */
int   GM_PUSHENV(GmVM* vm, Val selector);
int   GM_POPENV_NEXT(GmVM* vm);

/* generated bodies (one per CODE id) */
void gml_0000(GmVM* vm);
void gml_0012(GmVM* vm);
void gml_0792(GmVM* vm);

#endif
