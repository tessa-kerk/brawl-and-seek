"""Amendment blocker 3 support script — border-hedge footage scan (04-08-2026
work date, filed under the inherited 2026-08-05 package folder).

ADDITIVE, read-only. Samples Tessa's own Acid Lakes bot-match recording at a
regular interval and tiles the frames into one contact sheet so the top
border (row 0 in the traced grid) can be inspected for hedge/solid behaviour
per amendment blocker 3. Does not touch game/src/, game/data/, game/assets/.

Run: python tools/amend_border_footage_scan.py
Output: <package folder>/A1-border-footage-contact-sheet.png
"""
from __future__ import annotations

import pathlib

import cv2
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
VIDEO = ROOT.parent / "Art" / "2026-07-20 - Tessa's own recording - Acid Lakes bot match.mp4"
OUT_DIR = ROOT.parent / "Art" / "2026-08-05 - Arena Blockout Package"
OUT = OUT_DIR / "A1-border-footage-contact-sheet.png"

SAMPLE_EVERY_S = 4.0
TILE_W, TILE_H = 320, 144
COLS = 6


def main() -> None:
    cap = cv2.VideoCapture(str(VIDEO))
    fps = cap.get(cv2.CAP_PROP_FPS)
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = n_frames / fps if fps else 0
    print(f"source: {VIDEO.name}  fps={fps:.3f}  frames={n_frames}  duration={duration:.1f}s")

    timestamps = np.arange(0, duration, SAMPLE_EVERY_S)
    tiles = []
    kept_ts = []
    for t in timestamps:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, frame = cap.read()
        if not ok:
            continue
        tile = cv2.resize(frame, (TILE_W, TILE_H))
        cv2.putText(tile, f"t={t:.1f}s", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                    (0, 255, 255), 1, cv2.LINE_AA)
        tiles.append(tile)
        kept_ts.append(t)
    cap.release()

    rows = (len(tiles) + COLS - 1) // COLS
    sheet = np.zeros((rows * TILE_H, COLS * TILE_W, 3), dtype=np.uint8)
    for i, tile in enumerate(tiles):
        r, c = divmod(i, COLS)
        sheet[r * TILE_H:(r + 1) * TILE_H, c * TILE_W:(c + 1) * TILE_W] = tile

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUT), sheet)
    print(f"filed: {OUT}  ({len(tiles)} frames, {rows}x{COLS} grid, {SAMPLE_EVERY_S}s interval)")
    print(f"timestamps: {[round(float(t),1) for t in kept_ts]}")


if __name__ == "__main__":
    main()
