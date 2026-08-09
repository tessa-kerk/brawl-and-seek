"""Amendment blocker 8 — pass-specific file manifest (created/modified this
amendment pass, with hashes), instead of inferring from git status (this repo
is not under git the way the parent Knowledge Base vault is checked — see
CLAUDE.md; this project's own game/ subtree may be, but the amendment's own
instruction is explicit: produce a manifest, don't infer from git status).

Work performed 04-08-2026, filed under the inherited 2026-08-05 package
folder. Run this LAST, after every other amend_*.py script, so the manifest
covers the complete, final output set.

Also records, per the amendment's own hygiene instruction: the untracked
`SPRITE-CONTRACT.md` PREDATES this pass — it is Pass F's deliverable, not
created or modified by this amendment round. Listed here as a negative
confirmation (checked, not touched), not omitted silently.

Run: python tools/amend_pass_manifest.py   (run LAST)
Output: <package folder>/A11-pass-file-manifest.json
"""
from __future__ import annotations

import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]     # game/
PROJECT = ROOT.parent                                    # Brawl & Seek/
PACKAGE_DIR = PROJECT / "Art" / "2026-08-05 - Arena Blockout Package"

# Every file this amendment pass created or modified, listed explicitly
# (not globbed) so nothing is silently swept in or left out.
TOOLS_FILES = [
    "amend_common.py", "amend_geometry.py",
    "amend_border_footage_scan.py",
    "amend_trace_reproduce.py", "amend_unresolved_table.py",
    "amend_generate_masks.py", "amend_prop_plan.py",
    "amend_boundary_metrics.py", "amend_oracle_validate.py",
    "amend_telemetry_v2.py", "amend_telemetry_v2_patch_seeker.py", "amend_pass_manifest.py",
]
PACKAGE_FILES = [
    "A1-border-footage-contact-sheet.png",
    "A2-trace-reproduction-manifest.json", "A2b-per-cell-classifier-votes.json",
    "A3-unresolved-decision-table.json", "A3-unresolved-decision-table.md",
    "A4-boundary-policy-and-recomputed-metrics.json",
    "A5-prop-plan-final.json", "A5-prop-plan-overlay.png",
    "A6-staged-masks/blockout-mask-wall.png", "A6-staged-masks/blockout-mask-lake.png",
    "A6-staged-masks/blockout-mask-foliage.png", "A6-staged-masks/mask-manifest.json",
    "A7-mask-validation-and-oracle-results.json",
    "A9-telemetry-v2.json",
    "A10-staging-architecture.md",
    "ARENA-BLOCKOUT-PACKAGE-RECORD.md",   # modified in place — AMENDMENT section appended
]
MODIFIED_ELSEWHERE = [
    "../../game/PLAN.md",   # CURRENT STATE updated at session start + end (relative to package dir)
]
CHECKED_NOT_TOUCHED = [
    "SPRITE-CONTRACT.md — predates this pass (Pass F's deliverable, per the amendment's own instruction not to claim it as this pass's work)",
]


def sha256_of(path: pathlib.Path) -> str | None:
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    entries = []
    for rel in TOOLS_FILES:
        p = ROOT / "tools" / rel
        entries.append({"path": f"game/tools/{rel}", "category": "additive tool script",
                         "sha256": sha256_of(p), "exists": p.exists(),
                         "size_bytes": p.stat().st_size if p.exists() else None})
    for rel in PACKAGE_FILES:
        p = PACKAGE_DIR / rel
        category = "record (modified in place, AMENDMENT appended)" if rel.endswith("RECORD.md") else "amendment deliverable"
        entries.append({"path": f"Art/2026-08-05 - Arena Blockout Package/{rel}",
                         "category": category, "sha256": sha256_of(p), "exists": p.exists(),
                         "size_bytes": p.stat().st_size if p.exists() else None})
    for rel in MODIFIED_ELSEWHERE:
        p = (PACKAGE_DIR / rel).resolve()
        entries.append({"path": "game/PLAN.md", "category": "state doc (CURRENT STATE block)",
                         "sha256": sha256_of(p), "exists": p.exists(),
                         "size_bytes": p.stat().st_size if p.exists() else None})

    missing = [e for e in entries if not e["exists"]]
    manifest = {
        "work_date": "2026-08-04",
        "filed_under": "Art/2026-08-05 - Arena Blockout Package/ (inherited folder name, no renames — per the amendment's hygiene instruction)",
        "purpose": "Amendment blocker 8 — pass-specific file manifest with hashes, in place of inferring from git status.",
        "scope_confirmation": "No file under game/src/, game/data/, game/assets/, index.html or css was created or modified this pass. No commit made.",
        "entries": entries,
        "missing_expected_files": [e["path"] for e in missing],
        "checked_not_touched_this_pass": CHECKED_NOT_TOUCHED,
        "total_files": len(entries),
        "all_present": len(missing) == 0,
    }
    out_path = PACKAGE_DIR / "A11-pass-file-manifest.json"
    out_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"{len(entries)} files listed, {len(missing)} missing")
    if missing:
        print("MISSING:", [e['path'] for e in missing])
    print(f"filed: {out_path}")


if __name__ == "__main__":
    main()
