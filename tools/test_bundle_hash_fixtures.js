/* game/tools/test_bundle_hash_fixtures.js — Gate 0 item 2.
 *
 * "Add a positive fixture reproducing the stored hash and negative fixtures
 * that each change one component and must fail."
 *
 * Uses the SAME canonical bundleSpec builder the runtime validator
 * (game/src/blockout-validate.js) and the offline generator
 * (tools/generate_bundle_manifest.js) both call — no re-implementation here,
 * so this test proves the shared contract, not a fourth parallel copy of it.
 *
 * Usage: node tools/test_bundle_hash_fixtures.js
 */
'use strict';
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const vm = require('vm');

const GAME_ROOT = path.resolve(__dirname, '..');
const BLOCKOUT_DIR = path.join(GAME_ROOT, 'assets', 'world', 'blockout');
const BundleSpec = require(path.join(GAME_ROOT, 'src', 'blockout-validate.js'));

function loadWindowGlobals() {
  const sandbox = { window: {}, location: { search: '' } };
  vm.createContext(sandbox);
  vm.runInContext(fs.readFileSync(path.join(GAME_ROOT, 'src', 'config.js'), 'utf8'), sandbox, { filename: 'config.js' });
  vm.runInContext(fs.readFileSync(path.join(GAME_ROOT, 'data', 'arena.js'), 'utf8'), sandbox, { filename: 'data/arena.js' });
  return sandbox.window;
}

function sha256Hex(s) { return crypto.createHash('sha256').update(Buffer.from(s, 'utf8')).digest('hex'); }

function specHashFor(overrides, base) {
  const spec = BundleSpec.buildBundleSpec(Object.assign({}, base, overrides));
  return sha256Hex(BundleSpec.canonicalStringify(spec));
}

function main() {
  const win = loadWindowGlobals();
  const candidate = win.ARENA_BLOCKOUT_CANDIDATE;
  const CFG = win.CFG;
  const manifest = JSON.parse(fs.readFileSync(path.join(BLOCKOUT_DIR, 'manifest.json'), 'utf8'));

  const base = {
    grid: candidate.grid,
    boundaryPolicy: candidate.boundaryPolicy,
    props: candidate.props || [],
    sourceTilePx: BundleSpec.SOURCE_TILE_PX,
    cfgTilePx: CFG.tile,
    playerRadiusFraction: CFG.playerRadius,
    contactBandVersion: BundleSpec.CONTACT_BAND_VERSION,
    maskGeneratorVersion: BundleSpec.MASK_GENERATOR_VERSION,
  };

  let pass = 0, fail = 0;
  function check(name, ok) {
    console.log('  [' + (ok ? 'OK ' : 'FAIL') + ']', name);
    ok ? pass++ : fail++;
  }

  // ---- Positive fixture ----
  const reproduced = specHashFor({}, base);
  check('positive: recomputed input_spec_hash reproduces the stored manifest hash', reproduced === manifest.input_spec_hash);

  // manifest_hash positive fixture: recompute manifest_hash from the manifest's
  // own content (only manifest_hash field excluded) and confirm it matches.
  const rest = {};
  for (const k of Object.keys(manifest)) if (k !== 'manifest_hash') rest[k] = manifest[k];
  const recomputedManifestHash = sha256Hex(BundleSpec.canonicalStringify(rest));
  check('positive: recomputed manifest_hash reproduces the stored manifest_hash', recomputedManifestHash === manifest.manifest_hash);

  // ---- Negative fixtures: perturb ONE component at a time ----
  const perturbedGrid = candidate.grid.slice();
  perturbedGrid[0] = perturbedGrid[0].slice(0, 5) + (perturbedGrid[0][5] === '#' ? '.' : '#') + perturbedGrid[0].slice(6);
  check('negative: perturbed grid must NOT match stored hash', specHashFor({ grid: perturbedGrid }, base) !== manifest.input_spec_hash);

  check('negative: perturbed boundaryPolicy.decorativeRows must NOT match stored hash',
    specHashFor({ boundaryPolicy: { id: candidate.boundaryPolicy.id, decorativeRows: candidate.boundaryPolicy.decorativeRows + 1 } }, base) !== manifest.input_spec_hash);

  check('negative: perturbed boundaryPolicy.id must NOT match stored hash',
    specHashFor({ boundaryPolicy: { id: candidate.boundaryPolicy.id + '-mutated', decorativeRows: candidate.boundaryPolicy.decorativeRows } }, base) !== manifest.input_spec_hash);

  check('negative: perturbed props (one prop added) must NOT match stored hash',
    specHashFor({ props: [{ id: 'intruder', kind: 'barrel', x: 1, y: 1, radius: 1 }] }, base) !== manifest.input_spec_hash);

  check('negative: perturbed resolution (sourceTilePx) must NOT match stored hash',
    specHashFor({ sourceTilePx: BundleSpec.SOURCE_TILE_PX + 1 }, base) !== manifest.input_spec_hash);

  check('negative: perturbed resolution (cfgTilePx) must NOT match stored hash',
    specHashFor({ cfgTilePx: CFG.tile + 1 }, base) !== manifest.input_spec_hash);

  check('negative: perturbed player radius fraction must NOT match stored hash',
    specHashFor({ playerRadiusFraction: CFG.playerRadius + 0.01 }, base) !== manifest.input_spec_hash);

  check('negative: perturbed contact-band version must NOT match stored hash',
    specHashFor({ contactBandVersion: BundleSpec.CONTACT_BAND_VERSION + '-mutated' }, base) !== manifest.input_spec_hash);

  check('negative: perturbed mask-generator version must NOT match stored hash',
    specHashFor({ maskGeneratorVersion: BundleSpec.MASK_GENERATOR_VERSION + '-mutated' }, base) !== manifest.input_spec_hash);

  // manifest_hash negative fixture: perturbing one image sha256 must change manifest_hash.
  const mutatedManifest = JSON.parse(JSON.stringify(rest));
  mutatedManifest.images.wall.sha256 = '0'.repeat(64);
  const mutatedManifestHash = sha256Hex(BundleSpec.canonicalStringify(mutatedManifest));
  check('negative: perturbed images.wall.sha256 must NOT reproduce stored manifest_hash', mutatedManifestHash !== manifest.manifest_hash);

  console.log('\n' + pass + ' passed, ' + fail + ' failed');
  process.exit(fail === 0 ? 0 : 1);
}

main();
