"""BS-013 spawn pads: data-driven pad selection and round-seeded spread smoke test.

Oracle = tools/bs013-spawn-pads.json (independent of runtime spawn code).
The test confirms:
  - every actor (player + dummies + initial seeker) starts on a unique oracle pad,
  - seed usage is deterministic,
  - spawn spread is significantly wider than the prior top-left cluster pattern.
"""
from __future__ import annotations

import itertools
import json
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _harness import game, Tally  # noqa: E402


ROOT = pathlib.Path(__file__).resolve().parent
ORACLE = ROOT / "bs013-spawn-pads.json"

# Empirical top-left cluster baseline from legacy (pre-BS-013) starts.
TOPLEFT_MEAN_PAIRWISE = 1.6064
MIN_SPREAD_MULTIPLIER = 3.0


def load_oracle() -> set[tuple[int, int]]:
    data = json.loads(ORACLE.read_text(encoding="utf-8"))
    pads = data.get("pads", [])
    out: set[tuple[int, int]] = set()
    for pad in pads:
        cell = pad.get("snapped_cell")
        if (
            isinstance(cell, list)
            and len(cell) == 2
            and all(isinstance(v, int) for v in cell)
        ):
            out.add((cell[0], cell[1]))
    return out


def actor_cells(pg) -> list[tuple[int, int]]:
    cells = pg.evaluate(
        """(() => {
      const toCell = (x, y) => [Math.floor(x / CFG.tile), Math.floor(y / CFG.tile)];
      const out = [toCell(Player.x, Player.y)];
      for (const d of Hiders.list) out.push(toCell(d.x, d.y));
      for (const s of Seekers.list) out.push(toCell(s.x, s.y));
      return out;
    })()"""
    )
    return [tuple(c) for c in cells]


def mean_pairwise_distance(points: list[tuple[int, int]]) -> float:
    if len(points) < 2:
        return 0.0
    total = 0.0
    count = 0
    for (a, b) in itertools.combinations(points, 2):
        total += math.hypot(a[0] - b[0], a[1] - b[1])
        count += 1
    return total / count


def reset_and_read(pg, seed: int) -> list[tuple[int, int]]:
    pg.evaluate(f"Round.reset({int(seed)});")
    pg.wait_for_timeout(10)
    return actor_cells(pg)


def main():
    oracle = load_oracle()
    t = Tally()
    t.check("oracle pad count is 10", len(oracle) == 10)

    with game(width=844, height=390) as (pg, errs):
        a1 = reset_and_read(pg, 1729)
        a2 = reset_and_read(pg, 1729)
        t.check("same seed produces identical starts", a1 == a2)
        t.check("actor count is 10", len(a1) == len(oracle))
        t.check("all starts are derived from oracle pads", all(c in oracle for c in a1))
        t.check("starts are all distinct", len(set(a1)) == len(a1))

        a3 = reset_and_read(pg, 1730)
        t.check("different seed produces a different ordering/pattern", a1 != a3)

        spread = mean_pairwise_distance(a1)
        t.check(
            f"spawn spread is >{MIN_SPREAD_MULTIPLIER}x baseline top-left cluster",
            spread > TOPLEFT_MEAN_PAIRWISE * MIN_SPREAD_MULTIPLIER,
        )
        t.check("legacy top-left cluster spread regression gate", spread > 3.0)

        t.finish("spawn pad regression", errs)


if __name__ == "__main__":
    main()
