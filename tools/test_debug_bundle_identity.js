'use strict';

/* Static/runtime-unit coverage for the ?debug=1 arena-bundle identity line.
 * This deliberately does not launch a browser or capture screenshots: the PM
 * owns the ordinary/blockout identity receipts and boot smokes in the main
 * environment. */
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const DEBUG_PATH = path.join(__dirname, '..', 'src', 'debug.js');
const source = fs.readFileSync(DEBUG_PATH, 'utf8');
let passed = 0;
let failed = 0;

function check(label, condition, detail = '') {
  if (condition) {
    passed++;
    console.log(`[OK ] ${label}`);
  } else {
    failed++;
    console.log(`[FAIL] ${label}${detail ? ` — ${detail}` : ''}`);
  }
}

function identityLine(bundle) {
  const appended = [];
  const makeElement = (tag) => ({ tag, style: {}, textContent: '', innerHTML: '' });
  const stage = makeElement('stage');
  const context = {
    console,
    performance: { now: () => 16.67 },
    document: {
      body: { appendChild: (el) => appended.push(el) },
      createElementNS: (_ns, tag) => makeElement(tag),
      createElement: (tag) => makeElement(tag),
      getElementById: (id) => (id === 'stage' ? stage : null),
    },
    getComputedStyle: () => ({ touchAction: 'none' }),
    Input: {
      debug: () => ({
        mode: 'drag', touches: [], anchor: null, cur: null,
        vec: { x: 0, y: 0 }, mag: 0, pdOk: true, lastType: 'none',
        evtCount: 0, rotation: false,
        geometry: { width: 844, height: 390, rect: { left: 0, top: 0, right: 844, bottom: 390 } },
      }),
    },
    Player: {
      x: 64, y: 64, hidden: false, progress: 0, still: 0, found: false,
      dbg: { tvx: 0, tvy: 0, vx: 0, vy: 0, blockedX: false, blockedY: false, hasInput: false },
    },
    Game: { scale: 1, off: { x: 0, y: 0 } },
    Round: {
      phase: 'seek', elapsed: 20, score: 0, rate: 0, camp: 0, foundCount: 0,
      timeLeft: () => 55, repaintTime: () => 1, hidersAlive: () => 9,
    },
    Seekers: { active: () => [], speedOf: () => 0, list: [] },
    Tags: { list: [] },
    STATE: {
      view: 'event', camoSurfaces: { wall: true, floor: true, water: true, bush: true },
      repaintTime: 1, rippleTell: true, speedScale: 1,
    },
    CFG: { playerSpeed: 4.2 },
    TUNING: { seeker: { baseSpeed: 3.2 }, tag: { speedMult: 2 } },
    innerHeight: 390,
  };
  context.window = context;
  context.window.ARENA_BUNDLE = bundle;
  context.window.visualViewport = { offsetLeft: 0, offsetTop: 0, height: 390 };
  context.window.devicePixelRatio = 1;

  vm.runInNewContext(source, context, { filename: DEBUG_PATH });
  context.Debug.init();
  context.Debug.frame();
  const panel = appended.find((el) => el.tag === 'pre');
  return panel.textContent.split('\n').find((line) => line.startsWith('ARENA BUNDLE:'));
}

check('overlay reads window.ARENA_BUNDLE.name directly', source.includes('window.ARENA_BUNDLE.name'));
check('overlay reads window.ARENA_BUNDLE.isBlockout directly', source.includes('window.ARENA_BUNDLE.isBlockout'));
check('overlay does not independently parse the blockout URL flag', !source.includes('URLSearchParams') && !source.includes('location.search'));

const ordinary = identityLine({ name: 'ordinary', isBlockout: false });
const blockout = identityLine({ name: 'blockout', isBlockout: true });
const mismatch = identityLine({ name: 'ordinary', isBlockout: true });
check('ordinary bundle is visibly identified', ordinary === 'ARENA BUNDLE: ORDINARY  name:ordinary  isBlockout:false', ordinary);
check('blockout bundle is visibly identified', blockout === 'ARENA BUNDLE: BLOCKOUT  name:blockout  isBlockout:true', blockout);
check('label uses isBlockout while preserving the exact raw name', mismatch === 'ARENA BUNDLE: BLOCKOUT  name:ordinary  isBlockout:true', mismatch);

console.log(`debug bundle identity: ${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
