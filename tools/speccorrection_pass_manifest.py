"""SPEC-CORRECTION — pass-specific file manifest with hashes, same convention
as `amend_pass_manifest.py`/`preflight_pass_manifest.py`. Work performed
05-08-2026, filed under the inherited 2026-08-05 package folder.

Run: python tools/speccorrection_pass_manifest.py   (run LAST, after every
     other speccorrection_*.py script and after the record/A18 edits, so
     every file it lists already exists in its final form)
Output: <package folder>/A22-speccorrection-pass-manifest.json
"""
from __future__ import annotations

import hashlib
import json
import pathlib

from preflight_common import PACKAGE_DIR, ROOT

FILES = [
    # game/tools/ — new additive scripts this pass
    ROOT / "tools" / "speccorrection_zero_prop_oracle.py",
    ROOT / "tools" / "speccorrection_v2_manifest.py",
    ROOT / "tools" / "speccorrection_pass_manifest.py",
    # package folder — new deliverables this pass
    PACKAGE_DIR / "A20-zero-prop-oracle-final-authority.json",
    PACKAGE_DIR / "A21-bundle-manifest-v2.json",
    PACKAGE_DIR / "A18-staged-visual-and-fail-closed-loader-spec.md",   # corrected in place this pass (banner + new §§C1-C10 appended)
    PACKAGE_DIR / "A6-staged-masks" / "mask-manifest.json",             # 2 fields appended this pass (superseded_by/superseded_reason)
    PACKAGE_DIR / "ARENA-BLOCKOUT-PACKAGE-RECORD.md",                  # new SPEC-CORRECTION section appended this pass
]

# game/PLAN.md lives outside the package folder tree relative-path convention
# used by the other entries below; recorded separately with an absolute-style
# repo-relative path for clarity.
PLAN_MD = ROOT / "PLAN.md"


def sha256_file(path: pathlib.Path) -> str | None:
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    entries = []
    missing = []
    for f in FILES:
        h = sha256_file(f)
        entries.append({"path": str(f.relative_to(PACKAGE_DIR.parent.parent)).replace("\\", "/"), "sha256": h, "present": h is not None})
        if h is None:
            missing.append(str(f))

    plan_hash = sha256_file(PLAN_MD)
    entries.append({"path": str(PLAN_MD.relative_to(PACKAGE_DIR.parent.parent)).replace("\\", "/"), "sha256": plan_hash, "present": plan_hash is not None})
    if plan_hash is None:
        missing.append(str(PLAN_MD))

    out = {
        "work_date": "2026-08-05",
        "filed_under": "Art/2026-08-05 - Arena Blockout Package/ (inherited folder name, not renamed)",
        "purpose": (
            "SPEC-CORRECTION pass-specific file manifest — every file this FINAL "
            "specification-correction round created or modified, with SHA-256 hashes. This is "
            "the round that corrected the impossible loader order, the circular hash design, the "
            "unwired boundary policy, the adjudication-record framing, the wrong visual-control "
            "coordinates, the telemetry-episode framing, and the promotion/estimate scope — all "
            "specification and factual-record corrections, no grid/source changes."
        ),
        "modified_not_created": [
            "ARENA-BLOCKOUT-PACKAGE-RECORD.md — new SPEC-CORRECTION section appended below the "
            "existing PREFLIGHT-CORRECTION section. History above the append point is left as "
            "written, per this project's append-not-rewrite convention.",
            "A18-staged-visual-and-fail-closed-loader-spec.md — a READ-THIS-FIRST banner added "
            "near the top pointing to a new 'SPEC-CORRECTION — 05-08-2026' section (§§C1-C10) "
            "appended at the end. §1/§2/most of §3/§4.2/§4.4's sequence/most of §5 are unchanged; "
            "§3's Control B and §4.1/§4.3 are marked superseded by the banner, left as filed below "
            "the banner, corrected by the appended section, not rewritten.",
            "A6-staged-masks/mask-manifest.json — 2 fields appended (superseded_by, "
            "superseded_reason); every pre-existing key is untouched, values unchanged.",
            "game/PLAN.md — CURRENT STATE block updated at session start (this round's IN "
            "PROGRESS marker) and again at session end (this round's COMPLETE summary); the "
            "prior PREFLIGHT-CORRECTION COMPLETE block is marked SUPERSEDED, left as written.",
        ],
        "not_modified_this_pass": (
            "The 50x27 grid stays LOCKED — 01-exact-trace-50x27-PROPOSED-NOT-APPLIED.txt, "
            "04-full-grid-cell-diff.json, all A2/A2b/A3/A4/A5/A7/A9/A12/A13/A14/A15/A16/A17 "
            "outputs, and every amend_*.py/preflight_*.py script are untouched — no re-trace, no "
            "re-classification, no new contact sheets, no adjudication rerun. The 3 mask PNGs in "
            "A6-staged-masks/ are byte-identical (not regenerated — masks encode grid wall/lake "
            "geometry only, unaffected by which props are active)."
        ),
        "total_files": len(entries),
        "all_present": all(e["present"] for e in entries),
        "files": entries,
    }
    out_path = PACKAGE_DIR / "A22-speccorrection-pass-manifest.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"{len(entries)} files listed, all_present={out['all_present']}")
    if missing:
        print(f"MISSING: {missing}")
    print(f"filed: {out_path}")


if __name__ == "__main__":
    main()
