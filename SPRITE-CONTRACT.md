# Sprite Contract — PROVISIONAL (Pass F, 04-08-2026)

*Locks only after Pass L passes (Plan rail 6). Numbers come from `Art/2026-08-04 - Pass F/PASSF-RECORD.md`'s footage measurements + this codebase's existing render math (`src/render.js`, `src/player.js`, `src/config.js`). This is a contract, not an essay — Pass 1 builds against this page.*

## The three asset jobs, per character (Leon, Belle)

| Job | Purpose | Source route |
|---|---|---|
| **Gameplay sprite** | In-arena render, viewed at match zoom | Fankit first; our own fan art if below par |
| **S1 select-card portrait** | Brawler-select card (`UI & Flow Spec` S1) | Fankit first |
| **S5 high-res posed render** | End-screen win/lose pose | **Fankit win/lose animations first** (the spec's pose rule) — never an upscaled gameplay sprite |

## Gameplay sprite

**States:** idle, walk, seeker firing pose (new — no equivalent exists in the current placeholder; seekers currently only get a `visor` flag, no fire animation).

**Pixel dimensions (native render scale, `T` = 64 world-px/tile):**
- Current placeholder body height: `r*2.02` = 44.8 world-px = **0.70 tile-heights**.
- Footage-measured real brawler height: **≈1.5–1.8 tile-heights** (58px screen / 39px measured footage tile-width, cross-checked against the 33px depth-tile axis — see PASSF-RECORD §1).
- **Target: 1.5–1.8× tile height ≈ 96–115 world-px body height** — a de-facto ~2.2–2.6× size-up from the current placeholder. Confirm the exact multiplier against the first Fankit reference before Pass 1's master sprite (rail 5: prove the pipeline on one Leon sprite first).
- Width: keep the placeholder's body proportions as a starting ratio (`w = r*1.72` vs `h = r*2.02`, ≈0.85:1) unless the Fankit reference dictates otherwise.

**Ground anchor point:** sprite's own (x,y) world position = the tile-center the entity occupies (unchanged from the current placeholder architecture — `Player.x/y`, `Hiders[i].x/y` etc. are already the anchor). The sprite is drawn *centered* on this point today; a taller sprite must instead anchor at the **feet**, i.e. the art's bottom edge sits at (x,y) and the body extends upward from there — this is a render.js change for Pass 1, not Pass F.

**Frame timing (walk cycle):** **not measured this pass** — footage gait timing needs frame-stepping through movement footage, which wasn't part of this pass's scope. Per the reboot plan, Pass 1 defaults to a **procedural gait** (code-driven bob/sway, no discrete frames) and only falls back to authored frame cycles if the motion test fails. If it falls back: budget for an 6–8 frame walk cycle, timing measured from footage at that point, not guessed here.

**Facing directions + mirroring:** current architecture uses **binary left/right mirroring only** (`facing: 1 | -1`, flips a small offset in `drawNormal`) — no distinct up/down or diagonal art. Recommend keeping this: one base-facing art asset per state, code-mirrored horizontally for the opposite direction. No 8-directional sprite sheet needed unless Tessa wants richer directionality later (out of scope here).

**Shadow treatment:** **drawn under the sprite by code**, never baked into the sprite art (matches the existing placeholder's approach — `render.js` draws a black ellipse before the body). Footage-measured target (PASSF-RECORD §3): shadow ≈**0.74× tile-width by 0.39× tile-depth**, soft-edged, centered directly beneath the character (no directional offset found — footage light reads as near-vertical/ambient). Current placeholder shadow is roughly **half that footprint and under half the opacity** (0.112 vs 0.25 alpha even against the prop-shadow baseline) — Pass 1/2 should size and darken the shadow ellipse to the measured footprint, still code-drawn.

**Camo-tint interaction:** the paint-in effect (`drawCamo()`, alpha-blended magenta/navy overlay at `CFG.camoAlpha` = 0.24, plus the wipe-sweep clip) is applied **by code over the normal sprite** — sprites must be delivered as normal fully-opaque art with **no baked-in camo tint, wipe, or transparency**. The renderer already clips/overlays per-frame; baking any of that into the art breaks the mechanic.

## S1 select-card portrait

Clean bust/card-style render, Fankit source. No pixel-dimension constraint from this pass (card layout is a Pass 3 concern) — flag any Fankit portrait crop needs to the flow spec's S1 section.

## S5 high-res posed render

Fankit win/lose animation frame, selected per the flow spec's pose rule (starting-role side outcome decides win vs. lose). Delivered at whatever native resolution the Fankit source provides — **never** derived from the gameplay sprite. Quality-gated at final S5 display scale before acceptance (spec §S5, "quality gate at final S5 scale").

## File / naming convention

Follow the existing `assets/` discipline (`assets/sprites/`, already an empty scaffold folder):

```
assets/sprites/<brawler>-<job>-<state>[-<variant>].png
```
e.g. `leon-gameplay-idle.png`, `leon-gameplay-walk.png`, `belle-gameplay-fire.png`, `leon-s1-portrait.png`, `leon-s5-lose.png`. Left-facing is the code-mirrored right-facing asset — **do not ship a separate left-facing file.** Every generated file gets a `GENERATION-LOG.md` + `Budget Ledger.md` row in the same pass it's produced (existing rule, unchanged).

---

## ADDENDUM 05-08-2026 — DISPUTED NUMBERS + v2 completion list (see PASSF-RECORD addendum)

The 96–115 world-px height target derives from a disputed tile pitch (39 vs the accepted 43). **Do not generate against this contract until Pass L gate L0 resolves the pitch** (≈86 world-px if 43 stands; measured per character). Direction handling is also superseded: aim must be decoupled from movement (Belle aims 360°) — architecture chosen before Pass 1 (4/8-directional poses vs aimable torso/weapon layer). v2 (written at gate L1) must add: walk-cycle timing, fixed S1 export dimensions, S5 minimum source resolution, per-frame foot anchor, transparent-padding rule, muzzle/projectile origin, nameplate + health-bar attachment points, camo/occlusion mask spec, collision-bounds vs visible-art separation.
