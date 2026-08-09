"""Amendment blocker 2 — deterministic TEMPORARY blockout-mask provider.

Work performed 04-08-2026, filed under the inherited 2026-08-05 package
folder. ADDITIVE. Writes ONLY into the package folder (never game/assets/) —
per the amendment's rejection of a separate grid-boolean collision fallback,
this generator produces images shaped exactly like the runtime's existing
collision inputs (`world_mask_wall`, `world_mask_lake`,
`world_d025_bush_foreground`) so that a future gated loader could feed them
into the UNCHANGED `sourceMaskData -> sourceHitCircle -> isPlayableBody` path
in game/src/arena.js — not a second collision representation. No source file
is edited this pass; that wiring is specified in
`AMENDMENT-staging-architecture.md`, not implemented here.

What "temporary" means concretely: every `#` cell is rendered as a FLAT,
FULLY-FILLED 43x43 solid block (not the eventual hand-painted silhouette).
Fed through the real algorithm (reproduced independently in
`amend_blockout_oracle.py`, not shared code with this generator), a flat
filled block still produces the correct SEVEN-SOURCE-PIXEL ground-contact
band at the bottom of the cell, because that algorithm scans each source
column for its bottommost non-foliage solid pixel and keeps a 7px band above
it — so the existing collision *behaviour* (thin ground-contact band, not a
full-tile block) is preserved even though the *art* is a placeholder. Every
`~` cell is filled solid for its full block (lakes are tested as a flat
boolean by the runtime, never banded) — this is the one deliberate
simplification versus real pool art: a temporary blockout draws the pool's
tile-grid footprint, not its future organic sub-tile silhouette. The foliage
mask is emitted fully transparent (no pixels are foliage-owned in this
placeholder set), so no wall pixels are carved out by foliage ownership.

Version binding: every PNG gets a `blockout-spec-hash` tEXt chunk AND the
same hash is written to `mask-manifest.json` (belt and braces — a future
loader can check either). The hash = sha256(grid ASCII + boundary-policy id)
via `amend_common.combined_spec_hash`. FAIL-CLOSED SPEC (not implemented in
this $0 analysis pass, since it requires editing game/src/arena.js): at load,
a gated `?blockout=1` code path would read the tEXt chunk (or the sidecar
manifest) and refuse to activate the staged masks — falling back to the
ordinary shipped `world_mask_wall`/`world_mask_lake` path and logging a
console error — if the stamped hash does not match a freshly computed
sha256 of the grid actually in play. The FINAL gate (the ordinary
player-facing build) never reads these staged masks at all; the flag only
stages them for review.

Run: python tools/amend_generate_masks.py
Output: <package folder>/A6-staged-masks/{blockout-mask-wall,blockout-mask-lake,blockout-mask-foliage}.png
         <package folder>/A6-staged-masks/mask-manifest.json
"""
from __future__ import annotations

import hashlib
import json

import numpy as np
from PIL import Image, PngImagePlugin

from amend_common import (
    BOUNDARY_POLICY, COLS, ROWS, SOURCE_TILE, PACKAGE_DIR,
    combined_spec_hash, grid_hash, load_approved_grid, policy_hash,
)

OUT_DIR = PACKAGE_DIR / "A6-staged-masks"
W = COLS * SOURCE_TILE
H = ROWS * SOURCE_TILE


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_mask(grid: list[str], tile_char: str) -> np.ndarray:
    arr = np.zeros((H, W), dtype=np.uint8)
    for r in range(ROWS):
        for c in range(COLS):
            if grid[r][c] == tile_char:
                arr[r * SOURCE_TILE:(r + 1) * SOURCE_TILE, c * SOURCE_TILE:(c + 1) * SOURCE_TILE] = 255
    return arr


def save_grayscale(arr: np.ndarray, path, spec_hash: str) -> str:
    img = Image.fromarray(arr, mode="L")
    meta = PngImagePlugin.PngInfo()
    meta.add_text("blockout-spec-hash", spec_hash)
    meta.add_text("blockout-purpose", "temporary blockout mask, Arena Blockout Package amendment, 04-08-2026")
    img.save(path, pnginfo=meta)
    return sha256_bytes(path.read_bytes())


def save_foliage(path, spec_hash: str) -> str:
    # RGBA, fully transparent — no pixel is foliage-owned in this placeholder
    # set. Matches world_d025_bush_foreground's role: only its ALPHA channel
    # is read by sourceMaskData(), so RGB content is irrelevant here.
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    img = Image.fromarray(arr, mode="RGBA")
    meta = PngImagePlugin.PngInfo()
    meta.add_text("blockout-spec-hash", spec_hash)
    meta.add_text("blockout-purpose", "temporary blockout foliage-ownership mask (empty), Arena Blockout Package amendment, 04-08-2026")
    img.save(path, pnginfo=meta)
    return sha256_bytes(path.read_bytes())


def main() -> None:
    grid = load_approved_grid()
    ghash = grid_hash(grid)
    phash = policy_hash()
    spec_hash = combined_spec_hash(grid)

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    wall_arr = make_mask(grid, "#")
    lake_arr = make_mask(grid, "~")
    wall_path = OUT_DIR / "blockout-mask-wall.png"
    lake_path = OUT_DIR / "blockout-mask-lake.png"
    foliage_path = OUT_DIR / "blockout-mask-foliage.png"

    wall_sha = save_grayscale(wall_arr, wall_path, spec_hash)
    lake_sha = save_grayscale(lake_arr, lake_path, spec_hash)
    foliage_sha = save_foliage(foliage_path, spec_hash)

    wall_cells = int(sum(row.count("#") for row in grid))
    lake_cells = int(sum(row.count("~") for row in grid))

    manifest = {
        "work_date": "2026-08-04",
        "filed_under": "Art/2026-08-05 - Arena Blockout Package/A6-staged-masks/ (inherited folder name)",
        "purpose": (
            "Amendment blocker 2 — deterministic temporary blockout-mask provider. Feeds the "
            "EXISTING sourceMaskData -> sourceHitCircle -> isPlayableBody path in game/src/arena.js "
            "unchanged (a future gated loader, specified but not implemented this pass — see "
            "AMENDMENT-staging-architecture.md). This is NOT the rejected grid-boolean collision "
            "fallback: it never bypasses the mask-sampling code path, it only supplies different "
            "source pixels to the SAME code."
        ),
        "resolution": {"source_tile_px": SOURCE_TILE, "width_px": W, "height_px": H, "cols": COLS, "rows": ROWS},
        "grid": {
            "source_file": str((PACKAGE_DIR / "01-exact-trace-50x27-PROPOSED-NOT-APPLIED.txt").relative_to(PACKAGE_DIR.parent.parent)).replace("\\", "/"),
            "sha256": ghash,
            "wall_cells": wall_cells, "lake_cells": lake_cells,
        },
        "boundary_policy": BOUNDARY_POLICY,
        "boundary_policy_hash": phash,
        "blockout_spec_hash": spec_hash,
        "spec_hash_formula": "sha256(sha256(grid_ascii_text) + '|' + boundary_policy['id'])",
        "fail_closed_spec": (
            "Every staged PNG carries this exact spec_hash as a tEXt chunk key "
            "'blockout-spec-hash' (also duplicated here in this sidecar manifest, belt and "
            "braces). A future ?blockout=1 loader in game/src/arena.js (not implemented this "
            "$0 pass) MUST read the tEXt chunk (or this manifest) at load, recompute "
            "combined_spec_hash() for the grid actually in memory, and refuse to activate the "
            "staged masks on any mismatch or missing stamp -- falling back to the ordinary "
            "shipped world_mask_wall/world_mask_lake path and logging a console error. The "
            "FINAL player-facing gate never reads these staged assets at all."
        ),
        "images": {
            "wall": {"file": wall_path.name, "sha256": wall_sha, "role": "world_mask_wall equivalent — bright pixel = wall/fence solid candidate, banded by the runtime's existing 7-source-pixel ground-contact algorithm"},
            "lake": {"file": lake_path.name, "sha256": lake_sha, "role": "world_mask_lake equivalent — bright pixel = solid water, tested as a flat boolean by the runtime (no banding)"},
            "foliage": {"file": foliage_path.name, "sha256": foliage_sha, "role": "world_d025_bush_foreground equivalent — ALPHA channel only; fully transparent here (no foliage ownership carved out of any wall cell in this placeholder set)"},
        },
        "preserved_semantics": [
            "seven-source-pixel wall/fence ground-contact band (algorithm untouched; a flat filled wall cell still bands correctly at its bottom edge)",
            "solid-water behaviour (lake pixels always block, tested first, never removed by foliage)",
            "foliage ownership subtraction (present as a code path; this placeholder set contributes zero ownership, which is the correct minimal representation for flat blockout art)",
            "complete-body collision via isPlayableBody's existing swept-circle sampling over these source pixels",
        ],
        "deliberate_simplification": (
            "Water is filled for its FULL tile-grid footprint (not the eventual organic "
            "sub-tile pool silhouette Pass 2 will hand-author) -- the blockout draws pool "
            "TOPOLOGY, not final pool ART. This is stated here, not hidden."
        ),
    }
    manifest_path = OUT_DIR / "mask-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"grid sha256: {ghash}")
    print(f"boundary policy hash: {phash}")
    print(f"blockout spec hash: {spec_hash}")
    print(f"wall cells: {wall_cells}  lake cells: {lake_cells}")
    print(f"filed: {wall_path}")
    print(f"filed: {lake_path}")
    print(f"filed: {foliage_path}")
    print(f"filed: {manifest_path}")


if __name__ == "__main__":
    main()
