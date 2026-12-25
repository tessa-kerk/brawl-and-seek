"""Mechanics-test allowlist (Gate 0 item 4, `../Plan - Reboot 04-08-2026.md` rail 9).

Runs an EXPLICIT NAMED LIST of test files (no glob — `run_all.py` and its
glob-everything behaviour are untouched and still exist for full regressions).
Each entry gets a per-test timeout, default 120s, overridable per entry.

Coverage chosen from the active suites under `tools/test_*.py`:
  movement/collision   -> test_movement.py, test_collision.py, test_props.py
  round/scoring canon   -> test_canon.py, test_endstates.py
  Tag projectile        -> test_tag.py
  touch input           -> test_touch.py
  orientation/device     -> test_desktop_orientation.py, test_device008.py, test_rotate.py
  Map Maker toggles      -> test_maker.py
  build stamp             -> test_build_stamp.py
  bot bounds (bounded)    -> test_bot_bounds_bounded.py (new, Gate 0 — see that
                             file's docstring; the original
                             test_directive022_bot_bounds.py is untouched and
                             deliberately excluded here because its 10-seed x
                             10800-frame simulation is unbounded)

Deliberately EXCLUDED (plate-hash / art-identity / bush-pixel suites, per
rail 9 — these are expensive perceptual/pixel gates for art passes, not fast
mechanics checks): test_023a_true_translucency.py, test_026_boundary.py,
test_bush.py, test_bush_interaction.py, test_bush_interaction_028ag.py,
test_028aga_collision.py (corridor/seam/fossil pixel gate), test_plate_immutable.py
(plate-hash), test_source_alignment.py (mask-audit alignment), and the
unbounded test_directive022_bot_bounds.py. Also excluded as out of the seven
named categories: test_speed.py, test_utf8.py, test_directive022_owner_route.py,
test_directive022_replay.py.

STANDING RULE (rail 9): tests cannot be weakened by the implementation owner.
This allowlist names exact files with per-test time limits; removing,
rewriting or excluding a failing gate needs PM + Tessa approval and a
recorded reason. This file does not modify run_all.py or any existing test.

    pip install playwright     # once; uses system Chrome (no browser download)
    python tools/run_mechanics.py
"""
from __future__ import annotations

import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_TIMEOUT_S = 120

# (filename, timeout_seconds-or-None-for-default)
ALLOWLIST: list[tuple[str, int | None]] = [
    # movement / collision
    ("test_movement.py", None),
    ("test_collision.py", None),
    ("test_props.py", None),
    # round / scoring canon
    ("test_canon.py", None),
    ("test_endstates.py", None),
    # Tag projectile
    ("test_tag.py", None),
    # touch input
    ("test_touch.py", None),
    # orientation / device
    ("test_desktop_orientation.py", None),
    ("test_device008.py", None),
    ("test_rotate.py", None),
    # Map Maker toggles
    ("test_maker.py", None),
    # build stamp
    ("test_build_stamp.py", None),
    ("test_spawn_pads.py", None),
    # bounded bot bounds (Gate 0 replacement for the unbounded suite)
    ("test_bot_bounds_bounded.py", 120),
]


def main() -> int:
    results = []
    any_fail = False
    for name, timeout_override in ALLOWLIST:
        path = HERE / name
        timeout_s = timeout_override or DEFAULT_TIMEOUT_S
        if not path.exists():
            print(f"\n=== {name} === MISSING FILE")
            results.append((name, "MISSING", 0.0))
            any_fail = True
            continue
        print(f"\n=== {name} === (timeout {timeout_s}s)")
        start = time.monotonic()
        try:
            r = subprocess.run(
                [sys.executable, str(path)],
                timeout=timeout_s,
            )
            elapsed = time.monotonic() - start
            status = "PASS" if r.returncode == 0 else "FAIL"
            if status == "FAIL":
                any_fail = True
            results.append((name, status, elapsed))
        except subprocess.TimeoutExpired:
            elapsed = time.monotonic() - start
            print(f"  [TIMEOUT] exceeded {timeout_s}s")
            results.append((name, "TIMEOUT", elapsed))
            any_fail = True

    print("\n" + "=" * 60)
    print(f"{'test':45s} {'result':8s} {'time':>8s}")
    for name, status, elapsed in results:
        print(f"{name:45s} {status:8s} {elapsed:7.2f}s")
    print("=" * 60)
    total = sum(e for _, _, e in results)
    passed = sum(1 for _, s, _ in results if s == "PASS")
    print(f"{passed}/{len(results)} passed, total wall time {total:.2f}s")

    if any_fail:
        print("MECHANICS ALLOWLIST: FAILED")
        return 1
    print("MECHANICS ALLOWLIST: ALL PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
