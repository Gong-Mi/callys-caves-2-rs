//! Precise (prec=1) collision against the real SPRT masks (ledger T3).
//!
//! Binary attestation (2026-09-28 probe, `sprt_collision_masks.rs`): the
//! spike strip `spr_spikes` (32x32, origin 0,0) is transparent for rows
//! 0..=8 and solid for rows 9..=31; wall sprites are fully solid. The
//! original's ranged moulds gate fire with
//! `collision_line(x, y, obj_player.x, obj_player.y, par_wall, true, true)`
//! — with prec=1 the runner tests the mask, so a sight line crossing only
//! the empty top of a spike sprite is CLEAR, while the same line through a
//! wall is blocked. Before this feature the host answered both queries from
//! the bounding box, so spikes falsely suppressed volleys.

use callys_asset::GameDroidAsset;
use callys_core::code_vm::{load_bundle_from_file, Host};
use callys_core::ir_scene::{Scene, SpriteBounds};
use std::path::Path;

const SPR_SPIKES: i32 = 93;
const SPR_PLAYER: i32 = 29;
const OBJ_PLAYER: i32 = 0;
const OBJ_WALL: i32 = 4;
const OBJ_SPIKES: i32 = 8;

fn scene_with_masks() -> (callys_core::code_vm::Bundle, Scene) {
    let manifest_dir = env!("CARGO_MANIFEST_DIR");
    let asset_path = Path::new(manifest_dir).join("../../../assets/game.droid");
    let asset = GameDroidAsset::parse(&asset_path).expect("parse game.droid");
    let bundle_path = Path::new(manifest_dir).join("src/generated/full_ir.json");
    let mut bundle = load_bundle_from_file(&bundle_path).expect("load full_ir.json");
    bundle.string_table = asset.string_table.clone();

    let mut s = Scene::default();
    s.init_bundle(&bundle);
    for (sid, sp) in &asset.sprites {
        s.sprite_bounds.insert(
            *sid as i32,
            SpriteBounds {
                width: sp.width as f64,
                height: sp.height as f64,
                origin_x: sp.origin_x as f64,
                origin_y: sp.origin_y as f64,
                frames: sp.tpag_indices.len().max(1) as f64,
            },
        );
        if !sp.masks.is_empty() {
            s.sprite_masks.insert(*sid as i32, sp.masks.clone());
        }
    }
    (bundle, s)
}

/// Place one instance with a pinned sprite at (x, y).
fn place(
    s: &mut Scene,
    b: &callys_core::code_vm::Bundle,
    object: i32,
    spr: i32,
    x: f64,
    y: f64,
) -> i32 {
    let id = s.create(b, object, x, y).expect("create");
    s.write(id, -1, "sprite_index", None, spr as f64).unwrap();
    id
}

#[test]
fn prec_line_ignores_the_spikes_transparent_top_while_a_wall_still_blocks() {
    let (b, mut s) = scene_with_masks();
    // Bounding boxes: spikes x [200,232), y [100,132); wall x [300,332), y [100,132).
    let spikes = place(&mut s, &b, OBJ_SPIKES, SPR_SPIKES, 200.0, 100.0);
    let wall = place(&mut s, &b, OBJ_WALL, 5, 300.0, 100.0);

    // y=105 crosses both bboxes (mask rows 5). Spike mask rows 0..=8 are
    // transparent, wall mask is fully solid.
    let over_spikes = s
        .call(&b, wall, "collision_line", &[150.0, 105.0, 231.0, 105.0, OBJ_SPIKES as f64, 1.0, 1.0])
        .unwrap();
    assert_eq!(over_spikes, -4.0, "prec=1 line through the empty spike top must NOT hit (noone)");

    let over_wall = s
        .call(&b, spikes, "collision_line", &[250.0, 105.0, 310.0, 105.0, OBJ_WALL as f64, 1.0, 1.0])
        .unwrap();
    assert_eq!(over_wall, wall as f64, "prec=1 line through a solid wall must hit");

    // Same line answered from the bounding box (prec=0): the original's
    // Compute_BoundingBox is the RECORDED bbox — for spr_spikes (bbox_mode=0,
    // computed from the mask) that starts at the first solid row, so y=105
    // (row 5, above the recorded box) misses even with prec=0. A line down in
    // the solid body hits with prec=0 — that is the bbox answer.
    let bbox_miss = s
        .call(&b, wall, "collision_line", &[150.0, 105.0, 231.0, 105.0, OBJ_SPIKES as f64, 0.0, 1.0])
        .unwrap();
    assert_eq!(bbox_miss, -4.0, "prec=0 uses the recorded bbox: the empty top is outside it too");

    let bbox_hit = s
        .call(&b, wall, "collision_line", &[150.0, 120.0, 231.0, 120.0, OBJ_SPIKES as f64, 0.0, 1.0])
        .unwrap();
    assert_eq!(bbox_hit, spikes as f64, "prec=0 inside the recorded bbox hits");

    // A line into the solid body (row 20 -> room y=120) hits with prec=1.
    let solid_hit = s
        .call(&b, wall, "collision_line", &[150.0, 120.0, 231.0, 120.0, OBJ_SPIKES as f64, 1.0, 1.0])
        .unwrap();
    assert_eq!(solid_hit, spikes as f64, "prec=1 line into the spike body must hit");
}

#[test]
fn prec_point_test_respects_the_player_mask_transparent_corners() {
    let (b, mut s) = scene_with_masks();
    // spr_player: 32x34, origin (15,16); mask solid cols 9..=22, rows 4..=33.
    let player = place(&mut s, &b, OBJ_PLAYER, SPR_PLAYER, 200.0, 150.0);
    let observer = place(&mut s, &b, OBJ_WALL, 5, 400.0, 400.0);

    // Bounding box: x [185,217), y [134,168).
    // (200,145) -> texture pixel (15,11): inside the solid rect — hit.
    let on_body = s
        .call(&b, observer, "collision_point", &[200.0, 145.0, OBJ_PLAYER as f64, 1.0, 1.0])
        .unwrap();
    assert_eq!(on_body, player as f64, "solid pixel must hit with prec=1");

    // (185,134) -> texture pixel (0,0): transparent corner inside the bbox.
    let on_corner = s
        .call(&b, observer, "collision_point", &[185.0, 134.0, OBJ_PLAYER as f64, 1.0, 1.0])
        .unwrap();
    assert_eq!(on_corner, 0.0, "prec=1 must miss the transparent bbox corner");

    // Recorded bbox (spr_player bbox_mode=2, left/right/bottom/top = 9/22/33/4):
    // x [194,208), y [138,168). The old whole-sprite box was x [185,217),
    // y [134,168) — the corner below sat inside it, which was the seam the
    // broad-phase fix closes (original Compute_BoundingBox never saw it).
    let bbox_corner = s
        .call(&b, observer, "collision_point", &[185.0, 134.0, OBJ_PLAYER as f64, 0.0, 1.0])
        .unwrap();
    assert_eq!(bbox_corner, 0.0, "prec=0 uses the recorded bbox: the corner is outside it");

    // A point inside the recorded bbox answers hit from the bbox (prec=0) and
    // from the mask (prec=1) alike — the player's manual bbox tightly fits the
    // solid rect, so the two modes agree everywhere for this sprite.
    let bbox_body = s
        .call(&b, observer, "collision_point", &[200.0, 145.0, OBJ_PLAYER as f64, 0.0, 1.0])
        .unwrap();
    assert_eq!(bbox_body, player as f64, "prec=0 inside the recorded bbox hits");
}

#[test]
fn maskless_fixture_documents_the_point_box_fallback() {
    let manifest_dir = env!("CARGO_MANIFEST_DIR");
    let bundle = load_bundle_from_file(Path::new(manifest_dir).join("src/generated/full_ir.json"))
        .expect("load full_ir.json");
    let mut s = Scene::default();
    s.init_bundle(&bundle);
    // Fixture wiring: no sprite_bounds injected at all. The original runner
    // always has real bounds for a real sprite (Compute_BoundingBox); the new
    // shared box source has no 32x32 legacy default — a sprite it knows
    // nothing about boxes as the integer point at its origin. The query must
    // MISS (never a silent whole-room hit), and the wiring gap is the
    // fixture's, not the engine's.
    let target = s.create(&bundle, OBJ_SPIKES, 150.0, 100.0).expect("create");
    s.write(target, -1, "sprite_index", None, SPR_SPIKES as f64).unwrap();
    let hit = s
        .call(&bundle, target, "collision_line", &[150.0, 105.0, 170.0, 105.0, -1.0, 1.0, 0.0])
        .unwrap();
    assert_eq!(hit, -4.0, "a sprite with no injected bounds boxes as a point: no bbox hit");

    // With the sprite's real bounds injected (the supported wiring), the same
    // line through the recorded bbox body hits.
    let mut wired = Scene::default();
    wired.init_bundle(&bundle);
    let asset_path = Path::new(manifest_dir).join("../../../assets/game.droid");
    let asset = GameDroidAsset::parse(&asset_path).expect("parse game.droid");
    let sp = asset.sprites.get(&(SPR_SPIKES as usize)).expect("spikes sprite in asset");
    wired.sprite_bounds.insert(
        SPR_SPIKES,
        SpriteBounds {
            width: sp.width as f64,
            height: sp.height as f64,
            origin_x: sp.origin_x as f64,
            origin_y: sp.origin_y as f64,
            frames: sp.tpag_indices.len().max(1) as f64,
        },
    );
    if !sp.masks.is_empty() {
        wired.sprite_masks.insert(SPR_SPIKES, sp.masks.clone());
    }
    let target2 = wired.create(&bundle, OBJ_SPIKES, 150.0, 100.0).expect("create");
    wired.write(target2, -1, "sprite_index", None, SPR_SPIKES as f64).unwrap();
    let hit2 = wired
        .call(&bundle, target2, "collision_line", &[150.0, 120.0, 170.0, 120.0, -1.0, 1.0, 0.0])
        .unwrap();
    assert_eq!(hit2, target2 as f64, "with real bounds wired the recorded bbox answers");
}

#[test]
fn prec_point_rounds_the_centre_and_the_query_before_sampling() {
    let (b, mut s) = scene_with_masks();
    // Call-site rounding (CInstance::Collision_Point @0x1944b0 lrints x/y and
    // px/py; PreciseCollisionPoint then subtracts the ints). With origin (0,0)
    // the sampled column is exactly the rounded difference, so lrint(100.0) -
    // lrint(100.4) = 0 must land on pixel (0,0); the unrounded -0.4 becomes -0.2
    // after the scale-2 divide and floors to -1, which misses.
    let spr = origin_zero_mask_sprite(&s).expect("a sprite with origin (0,0) and mask pixel (0,0) set");
    let id = place(&mut s, &b, OBJ_WALL, spr, 100.4, 100.0);
    s.write(id, -1, "image_xscale", None, 2.0).unwrap();
    let hit = s
        .call(&b, id, "collision_point", &[100.0, 100.0, OBJ_WALL as f64, 1.0, 0.0])
        .unwrap();
    assert_eq!(hit, id as f64, "rounded difference 0 must sample mask pixel (0,0)");
}

/// First sprite whose origin is (0,0) and whose frame-0 mask has pixel (0,0)
/// set: with origin 0 the sampled column is exactly the difference the runner
/// computes, so a rounding change shows up as a different pixel.
fn origin_zero_mask_sprite(s: &Scene) -> Option<i32> {
    for (sid, masks) in s.sprite_masks.iter() {
        let bounds = match s.sprite_bounds.get(sid) { Some(b) => b, None => continue };
        if bounds.origin_x != 0.0 || bounds.origin_y != 0.0 { continue; }
        if masks.is_empty() || !masks[0].pixel(0, 0) { continue; }
        return Some(*sid);
    }
    None
}

#[test]
fn prec_line_rounds_the_centre_before_the_walk() {
    let (b, mut s) = scene_with_masks();
    // Collision_Line @0x194f28 lrints the centre and all four endpoints before
    // PreciseCollisionLine. With the centre at 100.4 the vertical segment at an
    // integer x is an exact sample: rounded, the difference is 0 and pixel (0,0)
    // is hit; unrounded it is -0.4 on every sample and floors to -1.
    let spr = origin_zero_mask_sprite(&s).expect("origin-0,0 mask sprite");
    let id = place(&mut s, &b, OBJ_WALL, spr, 100.4, 100.0);
    let hit = s
        .call(&b, id, "collision_line", &[100.0, 99.0, 100.0, 101.0, OBJ_WALL as f64, 1.0, 0.0])
        .unwrap();
    assert_eq!(hit, id as f64, "the rounded column must sample mask pixel (0,0)");
}

#[test]
fn prec_instance_rotation_matches_the_runner_table() {
    // Mirrors c-recon/tools/oracle/rotated_instance_probe.py: two 8x8 sprites
    // whose only solid pixel is (4,0), both at (0,0). The runner answers
    // angleB=0 -> hit and 45/90/180 -> miss (rotating moves the sampled pixel
    // off the solid one).
    let (b, mut s) = scene_with_masks();
    let mut bits = vec![0u8; 8]; // 8 rows, one byte per row (8 px wide)
    bits[0] = 0x08; // x = 4 -> 0x80 >> 4
    let mask = callys_asset::CollisionMask { width: 8, height: 8, bits };
    s.sprite_masks.insert(9001, vec![mask]);
    s.sprite_bounds.insert(9001, SpriteBounds {
        width: 8.0, height: 8.0, origin_x: 0.0, origin_y: 0.0, frames: 1.0,
    });
    let a = place(&mut s, &b, OBJ_WALL, 9001, 0.0, 0.0);
    let c = place(&mut s, &b, OBJ_WALL, 9001, 0.0, 0.0);
    assert!(s.precise_overlap(a, 0.0, 0.0, c), "unrotated must hit");
    for ang in [45.0, 90.0, 180.0] {
        s.write(c, -1, "image_angle", None, ang).unwrap();
        assert!(!s.precise_overlap(a, 0.0, 0.0, c), "angle {ang} must miss");
    }
}
