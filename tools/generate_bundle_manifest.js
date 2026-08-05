/* game/tools/generate_bundle_manifest.js — Gate 0 item 2.
 *
 * Offline manifest generator for the staged blockout bundle. Regenerates the
 * completed-bundle manifest the runtime validator (game/src/blockout-validate.js)
 * actually checks against, using the SAME canonical bundleSpec builder that
 * file exports via module.exports — literal code-sharing, not a parallel
 * re-implementation that could silently drift from the runtime's own logic.
 *
 * Fixes the old A21-bundle-manifest-v2.json bug: that file's own formula
 * ("manifest_dict_excluding_manifest_hash_and_manifest_hash_formula_fields")
 * excluded BOTH manifest_hash and manifest_hash_formula from the hashed
 * content, meaning manifest_hash never actually bound its own formula string.
 * This generator places manifest_hash_formula INSIDE the manifest BEFORE
 * hashing, and excludes ONLY the manifest_hash field itself.
 *
 * Reads:
 *   - game/data/arena.js (for ARENA_BLOCKOUT_CANDIDATE's grid/props/boundaryPolicy)
 *   - game/src/config.js (for CFG.tile, CFG.playerRadius)
 *   - game/assets/world/blockout/*.png (the 3 runtime mask files this session
 *     copied byte-identical from the Art package's A6-staged-masks/, verified
 *     against A21's own recorded sha256 values before copying — see
 *     IMPL1-RECORD.md)
 *
 * Writes:
 *   - game/assets/world/blockout/manifest.json — the actual runtime
 *     validation target (blockout-validate.js fetches this exact path).
 *   - Art/2026-08-05 - Arena Blockout Package/A23-bundle-manifest-v3-corrected.json
 *     — an evidence copy filed alongside the historical A21/A22 record,
 *     append-not-rewrite (A21 itself is left exactly as filed; this is a NEW
 *     file, not an edit to it).
 *
 * Usage: node tools/generate_bundle_manifest.js
 */
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const vm = require('vm');

const GAME_ROOT = path.resolve(__dirname, '..');
const PROJECT_ROOT = path.resolve(GAME_ROOT, '..');
const BLOCKOUT_DIR = path.join(GAME_ROOT, 'assets', 'world', 'blockout');
const ART_PACKAGE_DIR = path.join(PROJECT_ROOT, 'Art', '2026-08-05 - Arena Blockout Package');

const BundleSpec = require(path.join(GAME_ROOT, 'src', 'blockout-validate.js'));

function loadWindowGlobals() {
  const sandbox = { window: {}, location: { search: '' } };
  vm.createContext(sandbox);
  const configSrc = fs.readFileSync(path.join(GAME_ROOT, 'src', 'config.js'), 'utf8');
  const arenaDataSrc = fs.readFileSync(path.join(GAME_ROOT, 'data', 'arena.js'), 'utf8');
  vm.runInContext(configSrc, sandbox, { filename: 'config.js' });
  vm.runInContext(arenaDataSrc, sandbox, { filename: 'data/arena.js' });
  return sandbox.window;
}

function sha256HexOfFile(filePath) {
  return crypto.createHash('sha256').update(fs.readFileSync(filePath)).digest('hex');
}

function sha256HexOfString(s) {
  return crypto.createHash('sha256').update(Buffer.from(s, 'utf8')).digest('hex');
}

function main() {
  const win = loadWindowGlobals();
  const candidate = win.ARENA_BLOCKOUT_CANDIDATE;
  if (!candidate) throw new Error('ARENA_BLOCKOUT_CANDIDATE not defined by data/arena.js');
  const CFG = win.CFG;
  if (!CFG) throw new Error('CFG not defined by src/config.js');

  const spec = BundleSpec.buildBundleSpec({
    grid: candidate.grid,
    boundaryPolicy: candidate.boundaryPolicy,
    props: candidate.props || [],
    sourceTilePx: BundleSpec.SOURCE_TILE_PX,
    cfgTilePx: CFG.tile,
    playerRadiusFraction: CFG.playerRadius,
    contactBandVersion: BundleSpec.CONTACT_BAND_VERSION,
    maskGeneratorVersion: BundleSpec.MASK_GENERATOR_VERSION,
  });
  const inputSpecHash = sha256HexOfString(BundleSpec.canonicalStringify(spec));

  const images = {};
  for (const [role, file] of [['wall', 'blockout-mask-wall.png'], ['lake', 'blockout-mask-lake.png'], ['foliage', 'blockout-mask-foliage.png']]) {
    const p = path.join(BLOCKOUT_DIR, file);
    images[role] = { file, sha256: sha256HexOfFile(p) };
  }

  const manifestWithoutHash = {
    schema_version: 'v3-gate0-corrected',
    work_date: '2026-08-05',
    purpose: 'Gate 0 item 2 — regenerated bundle manifest. Two-level hash (A18 §C4) unchanged in DESIGN from A21; this regeneration fixes the bug where A21\'s own manifest_hash_formula was excluded from the content it hashed (it should be bound INTO the hash, only manifest_hash itself excluded), and rebuilds input_spec_hash from ONE canonical bundleSpec object literally shared with the runtime validator (game/src/blockout-validate.js), not a parallel re-implementation.',
    authority: 'ZERO-PROP (A15/A16/A20\'s adopted park-all-29 default) — same authority A21 targeted.',
    input_spec_hash: inputSpecHash,
    input_spec_hash_formula: 'sha256(canonicalStringify(buildBundleSpec({grid, boundaryPolicy, props, resolution:{43,CFG.tile}, playerRadiusFraction:CFG.playerRadius, contactBandVersion, maskGeneratorVersion}))) — see game/src/blockout-validate.js buildBundleSpec()/canonicalStringify(), the SAME functions the runtime validator calls.',
    components: {
      grid: { cell_count: candidate.grid.join('').length, row_count: candidate.grid.length },
      boundary_policy: candidate.boundaryPolicy,
      active_props: { count: (candidate.props || []).length },
      resolution: { source_tile_px: BundleSpec.SOURCE_TILE_PX, cfg_tile_px: CFG.tile },
      player_radius_fraction: CFG.playerRadius,
      contact_band_version: BundleSpec.CONTACT_BAND_VERSION,
      mask_generator_version: BundleSpec.MASK_GENERATOR_VERSION,
    },
    images,
    runtime_validation_sequence: [
      '1. Recompute input_spec_hash from the LIVE selected bundle (window.ARENA) + CFG, using the exact buildBundleSpec()/canonicalStringify() functions this generator also calls — must equal this manifest\'s input_spec_hash.',
      '2. Fetch each of the 3 mask PNGs\' raw bytes and recompute SHA-256 fresh — must equal this manifest\'s per-file images.<role>.sha256, individually.',
      '3. Recompute this manifest\'s own content (every field except manifest_hash — manifest_hash_formula included, unlike the old A21 bug) and rehash — must equal manifest_hash below.',
      'Any ONE mismatch fails closed — boot STOPS with a full-screen staging error under blockout mode; it never partially trusts a bundle matching on some but not all components, and never silently falls back to the ordinary path.',
    ],
    supersedes: {
      file: 'A21-bundle-manifest-v2.json',
      reason: 'A21\'s manifest_hash_formula excluded itself from the hashed content (only correct half of "exclude only manifest_hash" — Gate 0 item 2\'s instruction). A21 is left exactly as filed, not edited; this is a NEW corrected regeneration, consumed by the actual runtime.',
    },
    manifest_hash_formula: 'sha256(canonicalStringify(manifest_dict_excluding_ONLY_the_manifest_hash_field)) — manifest_hash_formula itself IS included in the hashed content this time.',
  };

  const manifestHash = sha256HexOfString(BundleSpec.canonicalStringify(manifestWithoutHash));
  const manifest = Object.assign({}, manifestWithoutHash, { manifest_hash: manifestHash });

  fs.mkdirSync(BLOCKOUT_DIR, { recursive: true });
  const runtimePath = path.join(BLOCKOUT_DIR, 'manifest.json');
  fs.writeFileSync(runtimePath, JSON.stringify(manifest, null, 2) + '\n', 'utf8');
  console.log('wrote', runtimePath);

  const evidencePath = path.join(ART_PACKAGE_DIR, 'A23-bundle-manifest-v3-corrected.json');
  fs.writeFileSync(evidencePath, JSON.stringify(manifest, null, 2) + '\n', 'utf8');
  console.log('wrote', evidencePath);

  console.log('input_spec_hash:', inputSpecHash);
  console.log('manifest_hash:  ', manifestHash);
}

main();
