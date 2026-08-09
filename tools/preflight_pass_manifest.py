"""PREFLIGHT-CORRECTION — pass-specific file manifest with hashes, same
convention as `amend_pass_manifest.py`. Work performed 04-08-2026, filed
under the inherited 2026-08-05 package folder.

Run: python tools/preflight_pass_manifest.py   (run LAST, after every other
     preflight_*.py script so every output file it lists already exists)
Output: <package folder>/A19-preflight-pass-manifest.json
"""
from __future__ import annotations

import hashlib
import json
import pathlib

from preflight_common import PACKAGE_DIR, ROOT

FILES = [
    # game/tools/ — new additive scripts this pass
    ROOT / "tools" / "preflight_common.py",
    ROOT / "tools" / "preflight_53_33_contact_sheets.py",
    ROOT / "tools" / "preflight_53_33_adjudication.py",
    ROOT / "tools" / "preflight_negative_controls.py",
    ROOT / "tools" / "preflight_park_all_props.py",
    ROOT / "tools" / "preflight_telemetry_v2_1.py",
    ROOT / "tools" / "preflight_pass_manifest.py",
    # package folder — new deliverables this pass
    PACKAGE_DIR / "preflight-cell-data.json",
    PACKAGE_DIR / "A12-preflight-53cell-adjudication.json",
    PACKAGE_DIR / "A12-preflight-53cell-adjudication.md",
    PACKAGE_DIR / "A13-unresolved-33-with-reasons.json",
    PACKAGE_DIR / "A13-unresolved-33-with-reasons.md",
    PACKAGE_DIR / "A14-corrected-negative-controls.json",
    PACKAGE_DIR / "A15-prop-plan-park-all-29.json",
    PACKAGE_DIR / "A16-boundary-metrics-and-oracle-park-all-29.json",
    PACKAGE_DIR / "A17-telemetry-v2.1.json",
    PACKAGE_DIR / "A17-telemetry-v2.1-episode-writeup.md",
    PACKAGE_DIR / "A18-staged-visual-and-fail-closed-loader-spec.md",
    PACKAGE_DIR / "ARENA-BLOCKOUT-PACKAGE-RECORD.md",   # modified this pass (append + one corrected estimate row)
]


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

    # contact sheets + episode frames: variable-count directories, listed by glob
    sheet_dir = PACKAGE_DIR / "preflight-contact-sheets"
    for p in sorted(sheet_dir.glob("sheet-*.png")):
        entries.append({"path": str(p.relative_to(PACKAGE_DIR.parent.parent)).replace("\\", "/"), "sha256": sha256_file(p), "present": True})
    frame_dir = PACKAGE_DIR / "A17-episode-frames"
    for p in sorted(frame_dir.glob("*.png")):
        entries.append({"path": str(p.relative_to(PACKAGE_DIR.parent.parent)).replace("\\", "/"), "sha256": sha256_file(p), "present": True})

    out = {
        "work_date": "2026-08-04",
        "filed_under": "Art/2026-08-05 - Arena Blockout Package/ (inherited folder name, not renamed)",
        "purpose": "PREFLIGHT-CORRECTION pass-specific file manifest — every file this round created or modified, with SHA-256 hashes.",
        "modified_not_created": [
            "ARENA-BLOCKOUT-PACKAGE-RECORD.md — one corrected estimate-table row (item 5, Pass 2/collision-permanence) + the new PREFLIGHT-CORRECTION section appended below the existing AMENDMENT section. History above the append point is left as written, per this project's append-not-rewrite convention.",
        ],
        "not_modified_this_pass": (
            "game/tools/amend_*.py (all 12 amendment scripts, incl. amend_telemetry_v2.py's own "
            "'8/32' doc-bug line — corrected in NEW preflight_telemetry_v2_1.py's docstring + "
            "A17's own note instead of editing the original file, same append-not-rewrite "
            "convention). A2 through A11 amendment outputs are untouched — 0 tiles changed by "
            "the item-1 adjudication, so no regeneration was triggered per that item's own rule."
        ),
        "total_files": len(entries),
        "all_present": all(e["present"] for e in entries),
        "files": entries,
    }
    out_path = PACKAGE_DIR / "A19-preflight-pass-manifest.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"{len(entries)} files listed, all_present={out['all_present']}")
    if missing:
        print(f"MISSING: {missing}")
    print(f"filed: {out_path}")


if __name__ == "__main__":
    main()
