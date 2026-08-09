"""SPEC-CORRECTION item 4 — the two-level v2 bundle manifest (replaces the
circular single-hash design).

Work performed 05-08-2026, filed under the inherited 2026-08-05 package
folder. ADDITIVE, read-only, $0. Does not edit `amend_generate_masks.py`,
does not regenerate any PNG (masks encode grid wall/lake geometry only —
they are unaffected by which props are active, so the existing
`A6-staged-masks/*.png` bytes are the correct final art for the ZERO-PROP
authority; only the accounting around them changes).

THE CIRCULARITY THIS REPLACES: A18 §4.3's `combined_spec_hash_v2` folded
each mask PNG's own SHA-256 into a hash that was ALSO stamped as a tEXt
chunk INSIDE those same PNGs. Embedding a hash of a file inside that file
changes the file's bytes, which changes the file's own SHA-256, which was
one of the hash's inputs — unsolvable as literally specified (no fixed
point exists without an iterative embed-rehash-reembed loop this project
never specified a stop condition for).

THE FIX — two levels, no cycle:
  LEVEL 1 (`input_spec_hash`): every SPEC/CONFIG input that exists
  independently of any generated PNG's bytes — grid, boundary policy,
  active prop set, tile/source resolution, player radius, contact-band
  version, generator/schema version. Computable before a single pixel is
  generated. PNGs MAY embed this value as a tEXt chunk (their own bytes
  never feed back into it, so embedding it does not change it).
  LEVEL 2 (this file, the completed-bundle MANIFEST): a SEPARATE JSON
  artefact, not embedded in any PNG, recording input_spec_hash verbatim
  plus the FINAL SHA-256 of each finished PNG (computed AFTER generation,
  over the real on-disk bytes — an output of the process, never an input
  fed back into the PNGs themselves).
  `manifest_hash` = sha256 of this manifest's own JSON content with the
  `manifest_hash` field itself excluded — computed last, over everything
  else, never fed back into any upstream artefact.

RUNTIME VALIDATION (per the corrected loader spec, A18 v2): before boot
under `?blockout=1`, the loader must check ALL of: (a) input_spec_hash
recomputed from the grid/policy/props/config actually in memory matches
this manifest's stored input_spec_hash; (b) each mask PNG's freshly
computed SHA-256 matches this manifest's per-file record; (c) this
manifest's own content (minus manifest_hash) rehashes to the stored
manifest_hash. Any one mismatch fails closed (A18 §4.2) — the loader does
not attempt to partially trust a bundle that matches on most but not all
components.

THIS RUN is for the ZERO-PROP authority (A15/A16's adopted park-all-29
default), NOT the amendment's 22-prop authority `A6-staged-masks/
mask-manifest.json` was built for. That file + its `blockout_spec_hash`
are marked superseded (fields appended, not rewritten — its own content is
left as filed) by this run; it is never the implementation bundle's active
manifest going forward.

Run: python tools/speccorrection_v2_manifest.py
Output: <package folder>/A21-bundle-manifest-v2.json
        <package folder>/A6-staged-masks/mask-manifest.json (2 fields appended: superseded_by, superseded_note)
"""
from __future__ import annotations

import hashlib
import json

from amend_common import BOUNDARY_POLICY, PACKAGE_DIR, grid_hash, load_approved_grid, policy_hash

MASK_DIR = PACKAGE_DIR / "A6-staged-masks"
OLD_MANIFEST = MASK_DIR / "mask-manifest.json"

# ---- level-1 components that are NOT grid/policy (spec/config facts) ----
RESOLUTION = {"source_tile_px": 43, "cfg_tile_px": 64, "conversion": "43:64"}
PLAYER_RADIUS_FRACTION = 0.34   # CFG.playerRadius (game/src/config.js line 38), fraction of CFG.tile
# arena.js sourceMaskData(): `for (let sy = Math.max(y0, bottom - 6); sy <= bottom; sy++)` —
# a 7-source-pixel band (bottom-6..bottom inclusive). No version tag existed anywhere in the
# codebase before this pass; this is the first one, assigned here so a future change to the
# band-height constant has something to bump.
CONTACT_BAND_VERSION = "contact-band-v1-height6"
# No version string existed in amend_generate_masks.py before this pass either — same situation.
MASK_GENERATOR_VERSION = "mask-generator-v1-amend_generate_masks"
# The adopted final authority (A15-prop-plan-park-all-29.json): all 29 PARKED, 0 active.
ACTIVE_PROPS: list[dict] = []


def prop_set_hash(active_props: list[dict]) -> str:
    canonical = json.dumps(active_props, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def file_sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    grid = load_approved_grid()
    g_hash = grid_hash(grid)
    b_hash = policy_hash(BOUNDARY_POLICY)
    p_hash = prop_set_hash(ACTIVE_PROPS)

    # ---- LEVEL 1: input_spec_hash — spec/config only, no PNG bytes ----
    components_ordered = "|".join([
        f"grid={g_hash}",
        f"boundary_policy={b_hash}",
        f"props={p_hash}",
        f"resolution={RESOLUTION['source_tile_px']}:{RESOLUTION['cfg_tile_px']}",
        f"player_radius_fraction={PLAYER_RADIUS_FRACTION}",
        f"contact_band={CONTACT_BAND_VERSION}",
        f"mask_generator={MASK_GENERATOR_VERSION}",
    ])
    input_spec_hash = hashlib.sha256(components_ordered.encode("utf-8")).hexdigest()

    # ---- LEVEL 2: completed-bundle manifest — real on-disk PNG bytes, an OUTPUT not an input ----
    images = {}
    for role, fname in (("wall", "blockout-mask-wall.png"), ("lake", "blockout-mask-lake.png"), ("foliage", "blockout-mask-foliage.png")):
        path = MASK_DIR / fname
        images[role] = {"file": fname, "sha256": file_sha256(path)}

    manifest = {
        "schema_version": "v2",
        "work_date": "2026-08-05",
        "purpose": (
            "SPEC-CORRECTION item 4 — replaces the amendment/preflight's circular single-hash "
            "design (a mask PNG's own SHA-256 fed into a hash embedded inside that same PNG) "
            "with a two-level design: input_spec_hash (level 1, spec/config only, computable "
            "before any PNG exists) + this manifest (level 2, records the FINAL sha256 of each "
            "finished PNG as an output, never fed back into the PNGs)."
        ),
        "authority": "ZERO-PROP (A15-prop-plan-park-all-29.json's adopted park-all-29 default) — the FINAL authority, not the amendment's 22-prop set.",
        "input_spec_hash": input_spec_hash,
        "input_spec_hash_formula": (
            "sha256('grid=' + sha256(grid_ascii) + '|boundary_policy=' + sha256(canonical_policy_json) "
            "+ '|props=' + sha256(canonical_active_props_json) + '|resolution=43:64' "
            "+ '|player_radius_fraction=0.34' + '|contact_band=<version>' + '|mask_generator=<version>')"
        ),
        "components": {
            "grid": {"source_file": "01-exact-trace-50x27-PROPOSED-NOT-APPLIED.txt", "sha256": g_hash, "cell_count": 50 * 27},
            "boundary_policy": {**BOUNDARY_POLICY, "policy_hash": b_hash},
            "active_props": {"count": len(ACTIVE_PROPS), "props": ACTIVE_PROPS, "prop_set_hash": p_hash,
                              "note": "0 active — all 29 PARKED per A15. A future reintroduction (Pass 2) changes this list and therefore input_spec_hash."},
            "resolution": RESOLUTION,
            "player_radius_fraction_of_tile": PLAYER_RADIUS_FRACTION,
            "contact_band_version": CONTACT_BAND_VERSION,
            "mask_generator_version": MASK_GENERATOR_VERSION,
        },
        "images": images,
        "runtime_validation_sequence": [
            "1. Recompute input_spec_hash from the grid/policy/props/config actually selected "
            "synchronously before arena.js executes (see A18 v2 §4's corrected loader order) — "
            "must equal this manifest's input_spec_hash.",
            "2. Fetch each of the 3 mask PNGs' raw bytes and recompute SHA-256 fresh — must equal "
            "this manifest's per-file images.<role>.sha256, individually.",
            "3. Recompute this manifest's own content (every field except manifest_hash) and "
            "rehash — must equal manifest_hash below.",
            "Any ONE mismatch fails closed (A18 v2 §4.2) — boot STOPS with a full-screen staging "
            "error under ?blockout=1; it never partially trusts a bundle matching on some but not "
            "all components, and never silently falls back to the ordinary path.",
        ],
        "supersedes": {
            "file": "A6-staged-masks/mask-manifest.json",
            "old_field": "blockout_spec_hash (spec_hash_formula: sha256(sha256(grid_ascii)+'|'+boundary_policy['id']))",
            "reason": (
                "The old design only bound grid+boundary-policy-id, and separately asked PNGs to "
                "embed a hash that ALSO depended on those same PNGs' own bytes — circular, not just "
                "under-scoped. Superseded by this two-level design. The old manifest file and hash "
                "are marked superseded IN PLACE (two fields appended below, its own content left as "
                "filed) — never the implementation bundle itself, which does not exist yet."
            ),
        },
    }

    # manifest_hash: canonical JSON of everything above, manifest_hash field itself excluded,
    # computed LAST — an output of this file's own content, never fed back upstream.
    canonical_for_hash = json.dumps(manifest, sort_keys=True, separators=(",", ":"))
    manifest["manifest_hash"] = hashlib.sha256(canonical_for_hash.encode("utf-8")).hexdigest()
    manifest["manifest_hash_formula"] = "sha256(canonical_json(manifest_dict_excluding_manifest_hash_and_manifest_hash_formula_fields))"

    out_path = PACKAGE_DIR / "A21-bundle-manifest-v2.json"
    out_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # ---- mark the OLD (amendment-era, 22-prop-adjacent, circular-hash) manifest superseded ----
    # Fields APPENDED, not rewritten — every existing key in the old file is left exactly as
    # filed (append-not-rewrite convention, same as the record's own history).
    old = json.loads(OLD_MANIFEST.read_text(encoding="utf-8"))
    old["superseded_by"] = "A21-bundle-manifest-v2.json (SPEC-CORRECTION item 4, 05-08-2026) — this file's blockout_spec_hash and spec_hash_formula are superseded, not the mask PNGs themselves (byte-identical, still valid — masks encode grid wall/lake geometry only and are unaffected by which props are active)."
    old["superseded_reason"] = "Circular single-hash design (a PNG's own sha256 fed a hash embedded inside that same PNG) and amendment-era (22-prop) scope, not the ZERO-PROP final authority (A15/A16). See A21's own 'supersedes' field for the full correction."
    OLD_MANIFEST.write_text(json.dumps(old, indent=2), encoding="utf-8")

    print(f"input_spec_hash: {input_spec_hash}")
    print(f"manifest_hash: {manifest['manifest_hash']}")
    for role, info in images.items():
        print(f"{role}: {info['sha256']}")
    print(f"filed: {out_path}")
    print(f"superseded in place: {OLD_MANIFEST}")


if __name__ == "__main__":
    main()
