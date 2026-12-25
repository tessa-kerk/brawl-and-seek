/* Brawl & Seek — entity rendering. The M1 paint fill is a SIGNED-OFF regression
 * surface: the player's look must stay pixel-identical, so character colours are
 * explicit light/body/dark triples rather than computed tints. Dummy hiders run
 * the exact same paint-fill visual; seekers are drawn distinctly (visor + health).
 * All world-space except drawSpotted(), which is a screen-space stamp. */
(function () {
  const P = CFG.palette;

  // ---- shared silhouette ------------------------------------------------
  function bodyPath(ctx, cx, cy, r) {
    const w = r * 1.72, h = r * 2.02;
    Arena.roundRect(ctx, cx - w / 2, cy - h / 2, w, h, r * 0.86);
  }

  function drawEgg(ctx, cx, cy, r, facing, col, opts = {}) {
    const baseAlpha = ctx.globalAlpha;
    ctx.fillStyle = col.dark;
    ctx.beginPath(); ctx.ellipse(cx - r * 0.45, cy + r * 0.92, r * 0.34, r * 0.24, 0, 0, 7); ctx.fill();
    ctx.beginPath(); ctx.ellipse(cx + r * 0.45, cy + r * 0.92, r * 0.34, r * 0.24, 0, 0, 7); ctx.fill();
    const g = ctx.createLinearGradient(0, cy - r, 0, cy + r);
    g.addColorStop(0, col.light); g.addColorStop(1, col.body);
    bodyPath(ctx, cx, cy, r); ctx.fillStyle = g; ctx.fill();
    ctx.lineWidth = r * 0.17; ctx.strokeStyle = P.ink; ctx.stroke();
    ctx.globalAlpha = baseAlpha * 0.5; ctx.fillStyle = '#FFF0B0';
    ctx.beginPath(); ctx.ellipse(cx - r * 0.42, cy - r * 0.5, r * 0.32, r * 0.42, -0.4, 0, 7); ctx.fill();
    ctx.globalAlpha = baseAlpha;
    const ex = facing * r * 0.16;
    for (const s of [-1, 1]) {
      ctx.fillStyle = P.chalk;
      ctx.beginPath(); ctx.ellipse(cx + ex + s * r * 0.34, cy - r * 0.18, r * 0.22, r * 0.3, 0, 0, 7); ctx.fill();
      ctx.fillStyle = P.ink;
      ctx.beginPath(); ctx.arc(cx + ex + s * r * 0.34 + facing * r * 0.05, cy - r * 0.12, r * 0.12, 0, 7); ctx.fill();
    }
    if (opts.visor) {   // seekers get a hunting brow so they read instantly
      ctx.fillStyle = P.ink;
      Arena.roundRect(ctx, cx - r * 0.62, cy - r * 0.46, r * 1.24, r * 0.22, r * 0.1); ctx.fill();
    }
  }

  // ---- V72: Fankit brawlers --------------------------------------------
  // One picture per brawler; the walk is all code. ?eggs=1 keeps the old look,
  // and a picture that fails to load falls back to the egg.
  const BR = TUNING.brawlers, M = BR.motion, T = CFG.tile;
  const BASE_R = CFG.playerRadius * T * 1.02;
  const images = {};
  const loads = new URLSearchParams(location.search).has('eggs') ? Promise.resolve()
    : Promise.all(Object.keys(BR.art).map((name) => new Promise((done) => {
      const im = new Image();
      im.onload = () => { images[name] = im; (im.decode ? im.decode() : Promise.resolve()).then(done, done); };
      im.onerror = () => { console.warn('Brawler picture missing, using the egg:', name); done(); };
      im.src = `assets/sprites/${name}-gameplay-idle.png?v=76`;
    })));
  // Never hold the round for a slow picture: start with the egg, and the
  // brawler appears as soon as its file arrives.
  const ready = Promise.race([loads, new Promise((go) => setTimeout(go, 5000))]);

  // Size and placement of an actor's picture for a draw radius; null = egg.
  function look(cy, r, col, skin) {
    const name = skin || BR.cast[col.name], img = images[name];
    if (!img) return null;
    const k = r / BASE_R, H = BR.art[name].height * T * k;
    const feet = cy + r * BR.feet;
    return { name, img, k, H, W: H * img.width / img.height, ax: BR.art[name].anchorX, feet, top: feet - H, mid: feet - H / 2 };
  }

  const STILL = { lift: 0, rot: 0, sx: 1, sy: 1 };
  const anim = new WeakMap();
  const towards = (v, goal, step) => v + Math.max(-step, Math.min(step, goal - v));

  // Walk cycle driven by distance actually covered, so feet never run on the
  // spot against a wall. Cosmetic state lives here, not on the actor.
  function pose(e, t, isPlayer) {
    let a = anim.get(e);
    if (!a) {
      a = { x: e.x, y: e.y, t, phase: Math.random(), seed: Math.random() * 6.28, amt: 0, dirX: 0, idle: 0,
        face: e.facing || 1, flip: e.facing || 1, seen: e.facing || 1 };
      anim.set(e, a);
    }
    const dt = Math.min(0.1, Math.max(0, t - a.t));
    if (dt > 0) {
      const dx = e.x - a.x, dy = e.y - a.y;
      let d = Math.hypot(dx, dy);
      if (d > T) { d = 0; a.amt = 0; a.face = a.flip = e.facing || 1; }   // new round, not a step
      const moving = d / dt > M.minSpeed;
      a.amt = towards(a.amt, moving ? 1 : 0, dt / M.ease);
      if (moving) {
        a.phase = (a.phase + d / M.stride) % 1; a.idle = 0;
        if (Math.abs(dx) > d * 0.25) a.face = dx > 0 ? 1 : -1;   // straight up/down keeps the last facing
        a.dirX += (dx / d - a.dirX) * Math.min(1, dt / M.ease);
      } else {
        a.idle += dt; a.dirX *= Math.max(0, 1 - dt / M.ease);
        if ((e.facing || 1) !== a.seen) a.face = e.facing;       // turned on the spot to aim
      }
      a.seen = e.facing || 1;
      a.flip = towards(a.flip, a.face, dt * 2 / M.flip);
      a.x = e.x; a.y = e.y; a.t = t;
    }
    if (STATE.reduceMotion) return { ...STILL, facing: a.face };
    const s = Math.sin(a.phase * Math.PI * 2), up = Math.abs(s);
    let sy = 1 + a.amt * (M.stretch * up - M.squash * Math.pow(1 - up, 3));
    sy += M.breathe * Math.sin(t * 2.6 + a.seed) * (1 - a.amt) * (isPlayer ? Math.exp(-a.idle / M.settle) : 1);
    return {
      lift: up * M.hop * a.amt,
      rot: (s * M.rock + a.dirX * M.lean) * a.amt,
      sy, sx: 1 - (sy - 1) * 0.7,
      facing: a.flip >= 0 ? 1 : -1,
      turn: Math.max(0.15, Math.abs(a.flip)),
    };
  }

  function paintSprite(ctx, cx, L, facing, po, source, pad) {
    const u = L.H / L.img.height;          // source px -> world px
    ctx.save();
    ctx.translate(cx, L.feet - po.lift * L.k);
    ctx.rotate(po.rot);
    ctx.scale(facing * po.sx * (po.turn || 1), po.sy);
    ctx.drawImage(source, -L.ax * L.W - pad * u, -L.H - pad * u, source.width * u, source.height * u);
    ctx.restore();
  }

  // Flat silhouette and its outline in any colour, built once and cached.
  const PAD = 8;
  const tints = new Map();
  function tinted(L, color) {
    const key = L.name + '|' + color;
    let hit = tints.get(key);
    if (hit) return hit;
    const make = () => {
      const c = document.createElement('canvas');
      c.width = L.img.width + PAD * 2; c.height = L.img.height + PAD * 2;
      return c;
    };
    const solid = (paint, offsets) => {
      const c = make(), g = c.getContext('2d', { willReadFrequently: true });
      for (const [x, y] of offsets) g.drawImage(L.img, PAD + x, PAD + y);
      g.globalCompositeOperation = 'source-in'; g.fillStyle = paint; g.fillRect(0, 0, c.width, c.height);
      return c;
    };
    const fill = solid(color, [[0, 0]]);
    const ring = [];
    for (let i = 0; i < 8; i++) ring.push([Math.cos(i * Math.PI / 4) * 5, Math.sin(i * Math.PI / 4) * 5]);
    const line = solid('rgba(9,16,36,.8)', ring);
    const g = line.getContext('2d');
    g.globalCompositeOperation = 'destination-out'; g.drawImage(L.img, PAD, PAD);
    hit = { fill, line }; tints.set(key, hit);
    return hit;
  }

  function softShadow(ctx, cx, L, alpha) {
    if (alpha <= 0.01) return;
    const rx = BR.shadow.rx * T * L.k, ry = BR.shadow.ry * T * L.k;
    ctx.save();
    ctx.globalAlpha *= alpha; ctx.translate(cx, L.feet); ctx.scale(rx, ry);
    const g = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
    g.addColorStop(0, 'rgba(0,0,0,1)'); g.addColorStop(0.6, 'rgba(0,0,0,.75)'); g.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, 0, 1, 0, 7); ctx.fill();
    ctx.restore();
  }

  // The seeker cue: a magenta ring on the ground round a hunter's feet.
  function hunterRing(ctx, cx, L) {
    const rx = BR.shadow.rx * T * L.k * 1.3, ry = BR.shadow.ry * T * L.k * 1.3;
    ctx.save();
    ctx.beginPath(); ctx.ellipse(cx, L.feet, rx, ry, 0, 0, 7);
    ctx.lineWidth = 7 * L.k; ctx.strokeStyle = 'rgba(20,23,43,.8)'; ctx.stroke();
    ctx.lineWidth = 4 * L.k; ctx.strokeStyle = P.magenta; ctx.stroke();
    ctx.restore();
  }

  function drawNormal(ctx, cx, cy, r, facing, col, opts = {}) {
    const L = look(cy, r, col, opts.skin);
    if (!L) return drawEgg(ctx, cx, cy, r, facing, col, opts);
    const po = opts.pose || STILL;
    paintSprite(ctx, cx, L, po.facing || facing, po, L.img, 0);
  }

  function drawCamo(ctx, cx, cy, r, color, extraAlpha, L, po) {
    const baseAlpha = ctx.globalAlpha;
    if (L) {
      const s = tinted(L, color);
      ctx.globalAlpha = baseAlpha * CFG.camoAlpha * extraAlpha;
      paintSprite(ctx, cx, L, po.facing, po, s.fill, PAD);
      ctx.globalAlpha = baseAlpha * CFG.camoAlpha * extraAlpha * 1.3;
      paintSprite(ctx, cx, L, po.facing, po, s.line, PAD);
    } else {
      ctx.globalAlpha = baseAlpha * CFG.camoAlpha * extraAlpha;
      bodyPath(ctx, cx, cy, r); ctx.fillStyle = color; ctx.fill();
      ctx.globalAlpha = baseAlpha * CFG.camoAlpha * extraAlpha * 1.3;
      ctx.lineWidth = r * 0.1; ctx.strokeStyle = 'rgba(9,16,36,.8)'; ctx.stroke();
    }
    ctx.globalAlpha = baseAlpha;
  }

  // ---- hiders (player + dummies share the paint fill) --------------------
  function drawHider(ctx, e, t, isPlayer) {
    if (e.found && !isPlayer) return;               // found dummies are now seekers
    const cx = e.x, cy = e.y, r = e.r, p = e.progress, col = e.col;
    const localBush = isPlayer && Arena.bushCellsForBody && Arena.bushCellsForBody(e.x,e.y,e.h).length > 0;
    const bushAlpha = localBush && !e.hidden ? .58 : 1;
    ctx.save();

    const L = look(cy, r, col);
    const po = L ? pose(e, t, isPlayer) : null;   // tracked while hidden too, so nothing jumps on reveal
    const camoColor = (e.camo && e.camo.color) || P.navy;

    if (e.hidden && !e.found) {
      if (!isPlayer) { ctx.restore(); return; }   // a hidden dummy is nothing at all
      drawCamo(ctx, cx, cy, r, camoColor, 1, L, po);
      FX.youAreHere(ctx, cx, L ? L.mid : cy + r * 0.1, t);
      ctx.restore();
      return;
    }

    if (L) softShadow(ctx, cx, L, (1 - p) * BR.shadow.alpha);
    else {
      ctx.globalAlpha = (1 - p) * 0.28 * 0.4; ctx.fillStyle = '#000';
      ctx.beginPath(); ctx.ellipse(cx, cy + r * 1.12, r * 0.8, r * 0.3, 0, 0, 7); ctx.fill();
      ctx.globalAlpha = 1;
    }

    const half = L ? Math.max(L.ax, 1 - L.ax) * L.W + 2 : r * 1.12;
    const left = cx - half, right = cx + half;
    const clipY = L ? L.top - r : cy - r * 2, clipH = L ? L.H + r * 2 : r * 4;
    const body = () => drawNormal(ctx, cx, cy, r, e.facing, col, { pose: po });
    const inBush = isPlayer && Arena.isBush(Math.floor(cx / Arena.T), Math.floor(cy / Arena.T));
    const sweepX = left + p * (right - left);
    if (p <= 0 || e.found) {
      ctx.globalAlpha = bushAlpha;
      body();
    } else {
      ctx.save(); ctx.beginPath(); ctx.rect(sweepX, clipY, right - sweepX + r, clipH); ctx.clip();
      body(); ctx.restore();
      ctx.save(); ctx.beginPath(); ctx.rect(left - r, clipY, sweepX - left + r, clipH); ctx.clip();
      drawCamo(ctx, cx, cy, r, camoColor, 0.55 + 0.45 * p, L, po); ctx.restore();
      if (L) drawWetEdge(ctx, sweepX, L.top - 2, L.H + 4, L.feet + 2, r, t);
      else drawWetEdge(ctx, sweepX, cy - r * 1.15, r * 2.25, cy + r * 1.2, r, t);
    }
    ctx.globalAlpha = 1;
    if (p > 0 && p < 1) drawRing(ctx, cx, L ? L.mid : cy, L ? L.H * 0.62 : r * 1.62, r, p);
    // tag sits clear of the head, and holds still while the body hops
    drawNameTag(ctx, cx, L ? L.top - r * 1.34 : cy - r * 2.35, r, e.name, 1 - p, e.found ? 0 : 1);
    ctx.restore();
  }

  function drawSeeker(ctx, s, t) {
    const cx = s.x, cy = s.y, r = s.r;
    const ghost = s.state === 'spectator';
    const L = look(cy, r, s.col, s.skin);
    const po = L ? pose(s, t, false) : null;
    ctx.save();
    if (L) {
      softShadow(ctx, cx, L, ghost ? 0.15 : BR.shadow.alpha);
      if (!ghost) hunterRing(ctx, cx, L);
    } else {
      ctx.fillStyle = '#000'; ctx.globalAlpha = ghost ? 0.1 : 0.28;
      ctx.beginPath(); ctx.ellipse(cx, cy + r * 1.12, r * 0.8, r * 0.3, 0, 0, 7); ctx.fill();
    }
    ctx.globalAlpha = ghost ? 0.28 : 1;

    if (s.flash > 0) {   // wrong tag — it cost health
      ctx.strokeStyle = 'rgba(255,79,109,.9)'; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(cx, L ? L.mid : cy, r * ((L ? 2 : 1.4) + (0.35 - s.flash) * 3), 0, 7); ctx.stroke();
    }
    drawNormal(ctx, cx, cy, r, s.facing, s.col, { visor: true, skin: s.skin, pose: po });
    // health bar
    const w = r * 1.5, hh = r * 0.22, bx = cx - w / 2, by = L ? L.top - r * 0.45 : cy - r * 1.75;
    Arena.roundRect(ctx, bx, by, w, hh, hh / 2); ctx.fillStyle = 'rgba(9,16,36,.85)'; ctx.fill();
    const frac = Math.max(0, s.health) / TUNING.seeker.health;
    Arena.roundRect(ctx, bx + 1, by + 1, (w - 2) * frac, hh - 2, (hh - 2) / 2);
    ctx.fillStyle = frac > 0.5 ? '#3BD16B' : frac > 0.25 ? P.yellow : '#FF4F6D'; ctx.fill();
    // mistake pips — the 3-miss tag budget, so a depleting threat is legible
    // mid-chase (v12): filled red = a wrong tag spent, hollow = budget left.
    if (!ghost) {
      const pr = r * 0.14, gap = r * 0.44, py2 = by - r * 0.42;
      for (let i = 0; i < 3; i++) {
        ctx.beginPath(); ctx.arc(cx - gap + i * gap, py2, pr, 0, 7);
        if (i < s.mistakes) { ctx.fillStyle = '#FF4F6D'; ctx.fill(); }
        else { ctx.fillStyle = 'rgba(9,16,36,.7)'; ctx.fill(); ctx.strokeStyle = 'rgba(246,244,239,.65)'; ctx.lineWidth = 1.2; ctx.stroke(); }
      }
      drawNameTag(ctx, cx, py2 - r * 1.34, r, s.name, 1, 0);
    }
    ctx.restore();
  }

  function drawWetEdge(ctx, x, top, height, drip, r, t) {
    const wob = STATE.reduceMotion ? 0 : Math.sin(t * 12) * r * 0.05;
    ctx.save();
    ctx.shadowColor = P.magenta; ctx.shadowBlur = 12; ctx.fillStyle = P.magenta;
    Arena.roundRect(ctx, x - r * 0.16, top + wob, r * 0.32, height, r * 0.16); ctx.fill();
    ctx.shadowBlur = 0; ctx.fillStyle = '#FF8CC6';
    Arena.roundRect(ctx, x - r * 0.06, top + r * 0.1 + wob, r * 0.12, height - r * 0.2, r * 0.06); ctx.fill();
    if (!STATE.reduceMotion) {
      ctx.fillStyle = P.magenta; ctx.globalAlpha = 0.85;
      ctx.beginPath(); ctx.arc(x, drip + (t * 40 % 12), r * 0.12, 0, 7); ctx.fill();
      ctx.globalAlpha = 1;
    }
    ctx.restore();
  }

  function drawRing(ctx, cx, cy, rad, r, p) {
    ctx.save();
    ctx.globalAlpha = p < 0.9 ? 0.9 : (1 - p) * 9;
    ctx.strokeStyle = 'rgba(23,27,51,.55)'; ctx.lineWidth = r * 0.2;
    ctx.beginPath(); ctx.arc(cx, cy, rad, 0, Math.PI * 2); ctx.stroke();
    ctx.strokeStyle = P.magenta; ctx.lineWidth = r * 0.16; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.arc(cx, cy, rad, -Math.PI / 2, -Math.PI / 2 + p * Math.PI * 2); ctx.stroke();
    ctx.restore();
  }

  function drawNameTag(ctx, cx, by, r, label, alpha, showHealth) {
    if (alpha <= 0.01) return;
    ctx.save(); ctx.globalAlpha = alpha;
    const fs = r * 0.62;
    ctx.font = `${fs}px 'Lilita One', sans-serif`;
    const tw = ctx.measureText(label).width;
    const padX = r * 0.34, boxW = tw + padX * 2, boxH = fs * 1.34;
    const bx = cx - boxW / 2;
    if (showHealth) {
      const hbW = boxW * 0.92, hbX = cx - hbW / 2, hbY = by - r * 0.4, hbH = r * 0.24;
      Arena.roundRect(ctx, hbX, hbY, hbW, hbH, hbH / 2); ctx.fillStyle = 'rgba(9,16,36,.85)'; ctx.fill();
      Arena.roundRect(ctx, hbX + 1.5, hbY + 1.5, hbW - 3, hbH - 3, (hbH - 3) / 2); ctx.fillStyle = '#3BD16B'; ctx.fill();
    }
    Arena.roundRect(ctx, bx, by, boxW, boxH, boxH * 0.32);
    ctx.fillStyle = 'rgba(20,23,43,.9)'; ctx.fill();
    ctx.lineWidth = 1.5; ctx.strokeStyle = 'rgba(246,244,239,.25)'; ctx.stroke();
    ctx.beginPath(); ctx.moveTo(cx - r * 0.18, by + boxH); ctx.lineTo(cx + r * 0.18, by + boxH); ctx.lineTo(cx, by + boxH + r * 0.24);
    ctx.closePath(); ctx.fillStyle = 'rgba(20,23,43,.9)'; ctx.fill();
    ctx.fillStyle = P.chalk; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(label, cx, by + boxH / 2 + fs * 0.06);
    ctx.restore();
  }

  // ---- end-of-round stamp (screen space) --------------------------------
  // Display type, tilted ~8°, the locked motif. A stamp family: SPOTTED! is
  // yellow-on-magenta (a hider found); TAGGED OUT! is its mirror (ink-on-teal,
  // the hiders-win colour) — the hiders turn the Tag back on the seekers.
  function drawStamp(ctx, w, h, age, label, bg, fg, atY = h * 0.42, maxFs = Infinity) {
    const k = STATE.reduceMotion ? 1 : Math.min(1, age / 0.22);
    const scale = STATE.reduceMotion ? 1 : 1.6 - 0.6 * easeOut(k);
    ctx.save();
    ctx.globalAlpha = Math.min(1, age / 0.12);
    ctx.translate(w / 2, atY);
    ctx.rotate((-8 * Math.PI) / 180);
    ctx.scale(scale, scale);
    const fs = Math.min(w * 0.14, maxFs, label.length > 11 ? 58 : 86);  // shrink only a long label; the stamp family (SPOTTED! / TAGGED OUT!) stays full size
    ctx.font = `${fs}px 'Lilita One', sans-serif`;
    const tw = ctx.measureText(label).width;
    const bw = tw + fs * 0.7, bh = fs * 1.5;
    ctx.shadowColor = 'rgba(0,0,0,.45)'; ctx.shadowBlur = 24; ctx.shadowOffsetY = 8;
    Arena.roundRect(ctx, -bw / 2, -bh / 2, bw, bh, fs * 0.22);
    ctx.fillStyle = bg; ctx.fill();
    ctx.shadowBlur = 0; ctx.shadowOffsetY = 0;
    ctx.lineWidth = 5; ctx.strokeStyle = P.ink; ctx.stroke();
    ctx.fillStyle = fg; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(label, 0, fs * 0.06);
    ctx.restore();
  }
  const drawTaggedOut = (ctx, w, h, age) => drawStamp(ctx, w, h, age, 'TAGGED OUT!', P.teal, P.ink);
  const easeOut = (x) => 1 - Math.pow(1 - x, 3);

  // ---- V76: "you have been seen" (display only, reads the seeker state) ----
  const SEEN_HOLD = 1.6;    // s the "!" and the words stay up
  const SEEN_QUIET = 2.5;   // s without sight before it counts as a new chase
  let marks = new Map(), sinceSeen = Infinity, cueAge = Infinity, cueBy = null;
  function spotReset() { marks = new Map(); sinceSeen = Infinity; cueAge = Infinity; cueBy = null; }
  // Only a live sight counts. A ripple guess (live === false) must say nothing.
  function spotUpdate(dt) {
    cueAge += dt; sinceSeen += dt;
    for (const m of marks.values()) { m.age += dt; m.quiet += dt; }
    if (Round.phase !== 'seek' || Player.found) return;
    for (const s of Seekers.list) {
      if (!(s.state === 'chase' && s.target === Player && s.live === true)) continue;
      const m = marks.get(s);
      if (!m || m.quiet > SEEN_QUIET) marks.set(s, { age: 0, quiet: 0 }); else m.quiet = 0;
      if (sinceSeen > SEEN_QUIET) { cueAge = 0; cueBy = s; }
      sinceSeen = 0;
    }
  }
  const spotActive = () => !Player.found && cueAge < SEEN_HOLD;

  function badge(ctx, x, y, text, fs, tilt, pop) {
    ctx.save(); ctx.translate(x, y); ctx.rotate(tilt); ctx.scale(pop, pop);
    ctx.font = `${fs}px 'Lilita One', sans-serif`;
    const w = Math.max(ctx.measureText(text).width + fs * 0.8, fs * 1.35), h = fs * 1.35;
    Arena.roundRect(ctx, -w / 2, -h / 2, w, h, fs * 0.28);
    ctx.fillStyle = P.magenta; ctx.fill(); ctx.lineWidth = 3; ctx.strokeStyle = P.ink; ctx.stroke();
    ctx.fillStyle = P.yellow; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(text, 0, fs * 0.06);
    ctx.restore();
  }
  // Screen position of the top of an actor's name tag.
  function headroom(e, view) {
    const L = look(e.y, e.r, e.col, e.skin);
    const top = (L ? L.top : e.y - e.r * 1.6) - e.r * (e.isSeeker ? 2.2 : 1.6);
    return { x: e.x * view.scale + view.x, y: top * view.scale + view.y, feet: (e.y + e.r * 1.4) * view.scale + view.y };
  }
  const popOf = (age) => (STATE.reduceMotion ? 1 : 1 + 0.7 * Math.max(0, 1 - age / 0.18));
  // The corner plates are page elements drawn over the canvas, so keep badges out of them.
  function clearOfHud(x, y, half, w) {
    if (y < 100) x = Math.min(x, w - 150 - half);
    if (y < 80) x = Math.max(x, 150 + half);
    return x;
  }
  function seekerMark(ctx, s, view, age, w, h) {
    const p = headroom(s, view), fs = Math.max(22, Math.min(34, h * 0.07));
    const y = Math.max(fs, p.y - fs * 0.75);
    badge(ctx, clearOfHud(p.x, y, fs * 0.7, w), y, '!', fs, -0.12, popOf(age));
  }

  function drawSpot(ctx, w, h, view) {
    if (Player.found) return;
    if (!STATE.reduceMotion && cueAge < 0.9 && cueBy) {
      // one soft magenta pulse at the edges; stronger on the side of an off-screen seeker
      const a = Math.sin(Math.PI * cueAge / 0.9);
      const sx = cueBy.x * view.scale + view.x, sy = cueBy.y * view.scale + view.y;
      const off = { left: sx < 0, right: sx > w, top: sy < 0, bottom: sy > h };
      const d = Math.min(w, h) * 0.2;
      for (const [side, x0, y0, x1, y1, rx, ry, rw, rh] of [
        ['left', 0, 0, d, 0, 0, 0, d, h], ['right', w, 0, w - d, 0, w - d, 0, d, h],
        ['top', 0, 0, 0, d, 0, 0, w, d], ['bottom', 0, h, 0, h - d, 0, h - d, w, d]]) {
        const g = ctx.createLinearGradient(x0, y0, x1, y1);
        g.addColorStop(0, `rgba(255,79,160,${a * (off[side] ? 0.95 : 0.38)})`); g.addColorStop(1, 'rgba(255,79,160,0)');
        ctx.fillStyle = g; ctx.fillRect(rx, ry, rw, rh);
      }
    }
    for (const [s, m] of marks) if (m.age < SEEN_HOLD && s.state !== 'spectator') seekerMark(ctx, s, view, m.age, w, h);
    if (spotActive()) {
      const p = headroom(Player, view), fs = Math.max(17, Math.min(30, h * 0.048)), half = fs * 3.3;
      // above your head, unless that would sit on a seeker (or the top edge): then under your feet
      const fits = (y) => y > 60 && !Seekers.list.some((s) => {
        if (s.state === 'spectator') return false;
        const q = headroom(s, view);
        return Math.abs(q.x - p.x) < half + 24 && y + fs > q.y - fs * 2 && y - fs < q.feet;
      });
      let y = p.y - fs * 0.9;
      if (!fits(y)) y = p.feet + fs;
      badge(ctx, clearOfHud(Math.max(half, Math.min(w - half, p.x)), y, half, w), y, 'SEEN! RUN!', fs, -0.07, popOf(cueAge));
    }
  }

  // The moment of being found: the stamp and who did it, kept off both brawlers.
  function drawFound(ctx, w, h, age, seeker, view) {
    const who = [Player, seeker].filter(Boolean).map((e) => headroom(e, view))
      .filter((p) => p.x > 0 && p.x < w && p.feet > 0 && p.y < h);
    const covered = (a, b) => who.reduce((n, p) => n + Math.max(0, Math.min(b, p.feet) - Math.max(a, p.y)), 0);
    const low = covered(h * 0.04, h * 0.42) > covered(h * 0.56, h * 0.94);
    drawStamp(ctx, w, h, age, 'SPOTTED!', P.magenta, P.yellow, h * (low ? 0.73 : 0.23), h * 0.17);
    if (!seeker) return;
    seekerMark(ctx, seeker, view, age, w, h);
    const fs = Math.max(17, Math.min(28, h * 0.055));
    ctx.save(); ctx.globalAlpha = Math.min(1, age / 0.2);
    ctx.font = `${fs}px 'Lilita One', sans-serif`;
    const text = `${seeker.name} found you`, bw = ctx.measureText(text).width + fs * 1.2, y = h * (low ? 0.91 : 0.8);
    Arena.roundRect(ctx, w / 2 - bw / 2, y - fs * 0.8, bw, fs * 1.6, fs * 0.5);
    ctx.fillStyle = 'rgba(20,23,43,.92)'; ctx.fill();
    ctx.fillStyle = P.chalk; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(text, w / 2, y + fs * 0.06);
    ctx.restore();
  }

  // End-of-round tokens: how tall the little figure is, so stamps keep off it.
  function token(r, col) {
    const L = look(0, r, col);
    return L ? { half: L.H / 2, lift: L.H / 2 - r * BR.feet } : { half: r, lift: 0 };
  }

  window.Render = {
    ready, token, spotReset, spotUpdate, spotActive, drawSpot, drawFound,
    drawPlayer: (ctx, t) => drawHider(ctx, Player, t, true),
    drawHider, drawSeeker, drawTaggedOut, drawStamp, drawNormal, bodyPath,
  };
})();
