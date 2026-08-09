"""PREFLIGHT-CORRECTION item 1 — builds the visual evidence needed to
adjudicate (a) the 53 LAYOUT-CONFIRMED cells where amend_trace_reproduce.py's
independent classifier disagrees with the approved trace, and (b) real
per-cell REASONS for the 33-cell UNRESOLVED table (currently choices +
percentages only, no rationale).

Work performed 04-08-2026 (real date), filed under the inherited 2026-08-05
package folder. ADDITIVE, read-only, $0 — no source file under game/src/,
game/data/, game/assets/, index.html or css is touched.

This script does NOT adjudicate anything itself. It renders, for every one
of the 60 unique cells in the union of {53 CLASSIFIER-DISPUTED} and
{33 UNRESOLVED}, a per-cell visual record — upsampled 3x3-context source
crop with the target cell outlined, the approved vs. classifier tile
swatches, and the real per-pixel vote shares — into contact sheets a human
(sighted builder) then actually looks at with the Read tool, per this
project's standing sighted rule, before writing the final adjudicated
decision + rationale in preflight_53_33_adjudication.py. Splitting render
from adjudicate keeps "look at the image" and "write the verdict" as two
honestly separate steps, not one script asserting both.

Run: python tools/preflight_53_33_contact_sheets.py
Output: <package folder>/preflight-contact-sheets/sheet-XX.png (7 sheets)
        <package folder>/preflight-cell-data.json (raw per-cell data, no verdicts yet)
"""
from __future__ import annotations

import json

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from preflight_common import (
    A2B_VOTES, A2_MANIFEST, APPROVED_TRACE, CHAR_TILE, COLS, MAP_TILES,
    PACKAGE_DIR, ROWS, SOURCE_IMAGE, context_3x3, load_approved_grid,
    load_unresolved_coords,
)

SHEET_DIR = PACKAGE_DIR / "preflight-contact-sheets"
CELLS_PER_SHEET = 8
CROP_UPSCALE = 14           # 15.246px cell * 3 (context) * 14 ≈ 640px crop
TILE_LABEL = {"#": "wall", "~": "water", "b": "bush", ".": "floor"}
TILE_COLOUR_SWATCH = {"#": (146, 148, 175), "~": (49, 158, 219), "b": (52, 128, 62), ".": (94, 84, 122)}


def main() -> None:
    grid = load_approved_grid()
    manifest = json.loads(A2_MANIFEST.read_text(encoding="utf-8"))
    votes = json.loads(A2B_VOTES.read_text(encoding="utf-8"))
    unresolved = set(load_unresolved_coords())

    # The 53 CLASSIFIER-DISPUTED cells: A2's disagreements minus the ones
    # already inside the approved trace's own UNRESOLVED (33) or
    # OBSCURED-RECOVERABLE (96) sets — i.e. exactly manifest's
    # disagreement_breakdown.in_confirmed_set, reconstructed here from the
    # raw disagreement list + the same coordinate sets A2 itself computed,
    # so this script does not just trust the pre-computed count blindly.
    txt = APPROVED_TRACE.read_text(encoding="utf-8")
    import re as _re
    m_un = _re.search(r"UNRESOLVED cells.*?:\n(.*?)\n\n", txt, _re.S)
    m_ob = _re.search(r"OBSCURED-RECOVERABLE cells.*?:\n(.*?)\n\n", txt, _re.S)
    unresolved_coords = {(int(a), int(b)) for a, b in _re.findall(r"\((\d+),(\d+)\)", m_un.group(1))}
    obscured_coords = {(int(a), int(b)) for a, b in _re.findall(r"\((\d+),(\d+)\)", m_ob.group(1))}
    assert unresolved_coords == unresolved

    disputed_53 = []
    for d in manifest["disagreements"]:
        key = (d["col"], d["row"])
        if key in unresolved_coords or key in obscured_coords:
            continue
        disputed_53.append(d)
    assert len(disputed_53) == 53, f"expected 53 CLASSIFIER-DISPUTED cells, got {len(disputed_53)}"
    disputed_coords = {(d["col"], d["row"]) for d in disputed_53}

    # union of both sets, each cell tagged with its membership(s)
    all_coords = sorted(disputed_coords | unresolved_coords)
    membership = {}
    for key in all_coords:
        tags = []
        if key in disputed_coords:
            tags.append("CLASSIFIER-DISPUTED")
        if key in unresolved_coords:
            tags.append("UNRESOLVED")
        membership[key] = tags

    img = Image.open(SOURCE_IMAGE).convert("RGB")
    arr = np.asarray(img)
    h, w = arr.shape[:2]
    pitch = w / MAP_TILES

    cells = []
    for (c, r) in all_coords:
        vkey = f"{c},{r}"
        v = votes[vkey]
        approved_tile_char = grid[r][c]
        approved_tile = CHAR_TILE[approved_tile_char]
        classifier_tile = v["classifier_selected"]
        ctx3 = context_3x3(grid, c, r)

        # crop the 3x3 context in SOURCE pixel space, clamped to image bounds
        x0 = max(0, round((c - 1) * pitch)); x1 = min(w, round((c + 2) * pitch))
        y0 = max(0, round((r - 1) * pitch)); y1 = min(h, round((r + 2) * pitch))
        crop = img.crop((x0, y0, x1, y1))
        crop_up = crop.resize((crop.width * CROP_UPSCALE, crop.height * CROP_UPSCALE), Image.LANCZOS)

        cells.append({
            "col": c, "row": r, "coordinate": f"({c},{r})",
            "membership": membership[(c, r)],
            "approved_tile": approved_tile,
            "classifier_tile": classifier_tile,
            "classifier_second_choice": v["classifier_second_choice"],
            "vote_shares_pct": {k: round(val * 100, 1) for k, val in v["shares"].items()},
            "icon_coverage_pct": round(v["icon_coverage"] * 100, 1),
            "classifier_margin_pts": round(v["classifier_margin"] * 100, 1),
            "context_3x3": ctx3,
            "_crop_img": crop_up,
        })

    SHEET_DIR.mkdir(parents=True, exist_ok=True)
    try:
        font = ImageFont.truetype("consola.ttf", 15)
        font_sm = ImageFont.truetype("consola.ttf", 12)
        font_lg = ImageFont.truetype("consola.ttf", 20)
    except Exception:
        font = font_sm = font_lg = ImageFont.load_default()

    ROW_H = 190
    CROP_W = 300
    SHEET_W = 1500
    n_sheets = 0
    for page_start in range(0, len(cells), CELLS_PER_SHEET):
        page = cells[page_start:page_start + CELLS_PER_SHEET]
        sheet = Image.new("RGB", (SHEET_W, ROW_H * len(page) + 60), (18, 18, 26))
        draw = ImageDraw.Draw(sheet)
        draw.text((14, 12), f"PREFLIGHT contact sheet {n_sheets+1} — cells {page_start+1}-{page_start+len(page)} of {len(cells)}"
                             f" (53 CLASSIFIER-DISPUTED ∪ 33 UNRESOLVED, 60 unique)", fill=(240, 240, 245), font=font)
        y = 50
        for cell in page:
            crop_im = cell["_crop_img"]
            cw, ch = crop_im.size
            scale = min(CROP_W / cw, (ROW_H - 20) / ch)
            crop_disp = crop_im.resize((int(cw * scale), int(ch * scale)), Image.LANCZOS)
            sheet.paste(crop_disp, (14, y))
            # outline the CENTRE cell (middle third) on the crop
            cx0 = 14 + crop_disp.width // 3; cx1 = 14 + 2 * crop_disp.width // 3
            cy0 = y + crop_disp.height // 3; cy1 = y + 2 * crop_disp.height // 3
            draw.rectangle([cx0, cy0, cx1, cy1], outline=(255, 79, 160), width=3)

            tx = 14 + CROP_W + 20
            draw.text((tx, y), f"{cell['coordinate']}   [{' + '.join(cell['membership'])}]", fill=(255, 200, 0), font=font_lg)
            draw.text((tx, y + 28), f"approved: {cell['approved_tile']}   classifier: {cell['classifier_tile']} "
                                     f"(2nd: {cell['classifier_second_choice']})", fill=(240, 240, 245), font=font)
            shares_txt = "  ".join(f"{k}={v}%" for k, v in sorted(cell["vote_shares_pct"].items(), key=lambda kv: -kv[1]))
            draw.text((tx, y + 52), f"votes: {shares_txt}", fill=(200, 220, 255), font=font_sm)
            draw.text((tx, y + 72), f"icon coverage: {cell['icon_coverage_pct']}%   margin: {cell['classifier_margin_pts']}pts", fill=(200, 200, 200), font=font_sm)
            # 3x3 context mini-grid as text
            ctx_lines = []
            for row3 in cell["context_3x3"]:
                ctx_lines.append(" ".join((ch if ch is not None else "?") for ch in row3))
            draw.text((tx, y + 96), "3x3 context (N-S / W-E, centre=this cell):", fill=(170, 170, 180), font=font_sm)
            for i, line in enumerate(ctx_lines):
                draw.text((tx, y + 114 + i * 18), line, fill=(255, 255, 255) if i == 1 else (170, 170, 180), font=font)
            y += ROW_H
        sheet_path = SHEET_DIR / f"sheet-{n_sheets+1:02d}.png"
        sheet.save(sheet_path)
        print(f"filed: {sheet_path}  ({len(page)} cells)")
        n_sheets += 1

    # raw per-cell data (no verdicts) for the adjudication script to consume
    out_cells = []
    for cell in cells:
        c2 = {k: v for k, v in cell.items() if k != "_crop_img"}
        out_cells.append(c2)
    data_path = PACKAGE_DIR / "preflight-cell-data.json"
    data_path.write_text(json.dumps({
        "work_date": "2026-08-04",
        "purpose": "Raw per-cell visual/vote data for the 53 CLASSIFIER-DISPUTED + 33 UNRESOLVED cells (union, 60 unique) — NOT yet adjudicated. See preflight_53_33_adjudication.py for the actual look-and-decide pass.",
        "counts": {
            "classifier_disputed_53": len(disputed_coords),
            "unresolved_33": len(unresolved_coords),
            "union_unique": len(all_coords),
            "overlap_both_sets": len(disputed_coords & unresolved_coords),
        },
        "cells": out_cells,
    }, indent=2), encoding="utf-8")
    print(f"filed: {data_path}")
    print(f"53 disputed, 33 unresolved, overlap={len(disputed_coords & unresolved_coords)}, union={len(all_coords)}")
    print(f"{n_sheets} contact sheets written to {SHEET_DIR}")


if __name__ == "__main__":
    main()
