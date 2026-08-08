"""Self-enforcing build-stamp ritual (PM catch, 20-07-2026, build v27): CFG.BUILD.n
in config.js and the ?v= cache-busting tokens in index.html must be bumped
TOGETHER on every commit. They drifted once already (?v= went to 27, BUILD.n
stayed at 26 -- the live stamp Tessa reads to confirm a deploy landed quietly
lied). No browser needed: this is a static check on the two source files, an
independent read of what's actually in the repo, not a re-derivation of
either file's own logic."""
import re
import sys
from urllib.parse import parse_qs, urlsplit
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _harness import game

HERE = pathlib.Path(__file__).resolve().parent
GAME = HERE.parent

config_js = (GAME / "src" / "config.js").read_text(encoding="utf-8")
index_html = (GAME / "index.html").read_text(encoding="utf-8")

EXPECTED_INCLUDE_COUNT = 25


def _parse_include_v_token(url: str) -> tuple[bool, int | None]:
    parsed = urlsplit(url)
    if not parsed.query:
        return False, None
    params = parse_qs(parsed.query, keep_blank_values=True)
    if set(params.keys()) != {"v"} or len(params["v"]) != 1:
        return False, None
    try:
        return True, int(params["v"][0])
    except ValueError:
        return False, None


m = re.search(r"BUILD:\s*\{\s*n:\s*(\d+)", config_js)
build_n = int(m.group(1)) if m else None

script_includes = re.findall(r'<script\b[^>]*\bsrc="([^"]+)"[^>]*>', index_html, flags=re.I)
css_includes = re.findall(
    r'<link\b[^>]*\brel="stylesheet"[^>]*\bhref="([^"]+)"[^>]*>',
    index_html,
    flags=re.I,
)
raw_includes = script_includes + css_includes
local_includes = [
    href for href in raw_includes
    if href and not href.lower().startswith(("http://", "https://", "//", "data:", "blob:"))
]

ok = 0
fail = 0


def check(name, cond):
    global ok, fail
    print(f"  [{'OK ' if cond else 'FAIL'}] {name}")
    if cond:
        ok += 1
    else:
        fail += 1


check(f"CFG.BUILD.n found in config.js (got {build_n})", build_n is not None)
check(
    f"all local script/stylesheet includes in index.html ({len(local_includes)} found, expected {EXPECTED_INCLUDE_COUNT})",
    len(local_includes) == EXPECTED_INCLUDE_COUNT,
)
for include in local_includes:
    has_v, token = _parse_include_v_token(include)
    check(f"local include '{include}' has exactly one ?v token", has_v)
    check(
        f"local include '{include}' token matches CFG.BUILD.n ({build_n})",
        build_n is not None and has_v and token == build_n,
    )
check("CFG.BUILD.milestone is the Acid Lakes blockout-staged label",
      "milestone: 'ACID LAKES BLOCKOUT STAGED'" in config_js)
check("static visible stamp is V59 - ACID LAKES BLOCKOUT STAGED",
      '<span class="stamp">V59 - ACID LAKES BLOCKOUT STAGED</span>' in index_html)
with game(width=844, height=390) as (pg, errs):
    stamp = pg.locator('.stamp').inner_text()
    check("fresh system-Chrome stamp is V59 - ACID LAKES BLOCKOUT STAGED",
          stamp == 'V59 - ACID LAKES BLOCKOUT STAGED' and not errs)

print(f"build-stamp: {ok} passed, {fail} failed")
sys.exit(0 if fail == 0 else 1)
