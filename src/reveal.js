/* Brawl & Seek — the end-of-round reveal. The map opens up and shows where every
 * hider spent the round: a SPOTTED! chip over each find, a survived chip over
 * each escape, with survival times. This screen is the share moment — every
 * round ends by generating its own advert. */
(function () {
  const P = CFG.palette;
  let panelShown = false;

  // A stamp state (SPOTTED! / TAGGED OUT!) holds before the reveal map.
  const HOLD = { spotted: 2.2, 'tagged-out': 1.5 };
  const delay = () => (Round.result && HOLD[Round.result.reason]) || 0.6;
  const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

  // ---- the map: fit beside the results panel -----------------------------
  // The screen rectangle the reveal map may use. The dock widths mirror the two
  // #endpanel media queries in css/main.css; below them the panel is a bottom
  // sheet and the old full-width fit is kept.
  function area(w, h) {
    const dock = matchMedia('(min-width:900px) and (min-height:501px)').matches ? 386
      : matchMedia('(min-width:560px) and (orientation:landscape)').matches ? 300 : 0;
    if (!dock) return { x: 0, y: 92, w, h: h - 132 };
    const note = document.querySelector('.disclaimer');
    const foot = (note ? note.offsetHeight : 14) + 8;
    const css = getComputedStyle(document.documentElement);
    const inset = (side) => parseFloat(css.getPropertyValue(`--safe-${side}`)) || 0;   // notched phones
    const il = inset('left'), ir = inset('right'), ib = inset('bottom');
    return { x: 8 + il, y: 8, w: w - dock - 16 - il - ir, h: h - 8 - foot - ib };
  }

  // ---- the stamps (screen space, so lettering keeps its size) ------------
  const TILT = (-8 * Math.PI) / 180;
  const DIRS = [[0, -1], [0, 1], [1, 0], [-1, 0], [0.8, -1], [-0.8, -1], [0.8, 1], [-0.8, 1]];

  const hits = (a, b) => Math.abs(a.x - b.x) < a.hw + b.hw + 3 && Math.abs(a.y - b.y) < a.hh + b.hh + 3;
  const covers = (box, p) => Math.abs(box.x - p.x) < box.hw + p.R && Math.abs(box.y - p.y) < box.hh + p.R;

  function measure(ctx, row, fs) {
    const size = row.isPlayer ? fs + 2 : fs;
    ctx.font = `${size}px 'Lilita One', sans-serif`;
    const status = row.found ? `SPOTTED! ${fmt(row.survived)}` : 'SAFE';
    const nameW = ctx.measureText(row.name).width + size * (row.isPlayer ? 0.9 : 1.55);   // bots: room for the colour dot
    const statW = ctx.measureText(status).width + size * 0.8;
    const w = nameW + statW, h = size * 1.55;
    const c = Math.abs(Math.cos(TILT)), s = Math.abs(Math.sin(TILT));
    return { row, size, status, nameW, statW, w, h, hw: (w * c + h * s) / 2, hh: (w * s + h * c) / 2 };
  }

  // First free spot near the token; widens outwards, then scans the whole area,
  // so two stamps never sit on each other.
  function place(chip, pin, placed, pins, box) {
    const fits = (x, y) => {
      const c = { x, y, hw: chip.hw, hh: chip.hh };
      return x - c.hw >= box.x && x + c.hw <= box.x + box.w && y - c.hh >= box.y && y + c.hh <= box.y + box.h
        && !placed.some((o) => hits(c, o)) && !pins.some((p) => covers(c, p));
    };
    for (const d of [0, 10, 20, 32, 46, 62]) {
      for (const [dx, dy] of DIRS) {
        const x = pin.x + dx * (chip.hw + pin.R + 2 + d), y = pin.y + dy * (chip.hh + pin.R + 2 + d);
        if (fits(x, y)) return { x, y };
      }
    }
    let best = null, bd = Infinity;
    for (let y = box.y + chip.hh; y <= box.y + box.h - chip.hh; y += 6) {
      for (let x = box.x + chip.hw; x <= box.x + box.w - chip.hw; x += 6) {
        const dist = Math.hypot(x - pin.x, y - pin.y);
        if (dist < bd && fits(x, y)) { bd = dist; best = { x, y }; }
      }
    }
    return best || { x: pin.x, y: pin.y - chip.hh - pin.R };
  }

  function drawChip(ctx, k) {
    const me = k.row.isPlayer, found = k.row.found;
    const x0 = -k.w / 2, y0 = -k.h / 2;
    ctx.save();
    ctx.translate(k.x, k.y); ctx.rotate(TILT);
    ctx.shadowColor = 'rgba(0,0,0,.45)'; ctx.shadowBlur = 6; ctx.shadowOffsetY = 2;
    Arena.roundRect(ctx, x0, y0, k.w, k.h, 5);
    ctx.fillStyle = me ? P.yellow : P.ink; ctx.fill();
    ctx.shadowColor = 'transparent';
    ctx.save(); Arena.roundRect(ctx, x0, y0, k.w, k.h, 5); ctx.clip();
    ctx.fillStyle = found ? P.magenta : P.teal; ctx.fillRect(x0 + k.nameW, y0, k.statW, k.h);
    ctx.restore();
    Arena.roundRect(ctx, x0, y0, k.w, k.h, 5);
    ctx.lineWidth = me ? 3 : 1.5; ctx.strokeStyle = me ? P.chalk : 'rgba(246,244,239,.75)'; ctx.stroke();
    if (!me) {   // the yellow chip already says who the player is
    ctx.beginPath(); ctx.arc(x0 + k.size * 0.65, 0, k.size * 0.32, 0, Math.PI * 2);
    ctx.fillStyle = k.row.col.body; ctx.fill(); ctx.lineWidth = 1.5; ctx.strokeStyle = P.ink; ctx.stroke();
    }
    ctx.font = `${k.size}px 'Lilita One', sans-serif`; ctx.textBaseline = 'middle'; ctx.textAlign = 'left';
    ctx.fillStyle = me ? P.ink : P.chalk; ctx.fillText(k.row.name, x0 + k.size * (me ? 0.45 : 1.15), 1);
    ctx.textAlign = 'center'; ctx.fillStyle = found ? P.yellow : P.ink;
    ctx.fillText(k.status, x0 + k.nameW + k.statW / 2, 1);
    ctx.restore();
  }

  function draw(ctx) {
    const res = Round.result; if (!res) return;
    const cv = ctx.canvas, w = cv.clientWidth, h = cv.clientHeight, dpr = cv.width / w;
    const scale = Game.scale, off = Game.off, box = area(w, h);
    ctx.save();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = 'rgba(23,27,51,.12)'; ctx.fillRect(0, 0, w, h);

    const fs = Math.max(12, Math.min(17, box.w / 62));
    const R = fs * 0.75;
    // The player is placed first (gets the closest spot) and painted last (on top).
    const rows = res.rows.slice().sort((a, b) => Number(b.isPlayer) - Number(a.isPlayer));
    const pins = rows.map((row) => {
      const tk = Render.token(R, row.col), half = Math.max(R, tk.half);
      return {
        row, lift: tk.lift, R: row.isPlayer ? half + 4 : half,
        x: Math.max(off.x + half, Math.min(off.x + Arena.W * scale - half, row.x * scale + off.x)),
        y: Math.max(off.y + half, Math.min(off.y + Arena.H * scale - half, row.y * scale + off.y)),
      };
    });
    const placed = [];
    for (const pin of pins) {
      const chip = measure(ctx, pin.row, fs);
      Object.assign(chip, place(chip, pin, placed, pins, box));
      placed.push(chip);
    }

    ctx.lineCap = 'round';
    placed.forEach((k, i) => {
      for (const [lw, col] of [[4, P.ink], [2, k.row.isPlayer ? P.yellow : P.chalk]]) {
        ctx.beginPath(); ctx.moveTo(pins[i].x, pins[i].y); ctx.lineTo(k.x, k.y);
        ctx.lineWidth = lw; ctx.strokeStyle = col; ctx.stroke();
      }
    });
    for (let i = pins.length - 1; i >= 0; i--) {
      const p = pins[i];
      if (p.row.isPlayer) {
        for (const [lw, col] of [[6, P.ink], [3, P.yellow]]) {
          ctx.beginPath(); ctx.arc(p.x, p.y, p.R + 2, 0, Math.PI * 2);
          ctx.lineWidth = lw; ctx.strokeStyle = col; ctx.stroke();
        }
      }
      Render.drawNormal(ctx, p.x, p.y + p.lift, R, 1, p.row.col);
    }
    for (let i = placed.length - 1; i >= 0; i--) drawChip(ctx, placed[i]);
    ctx.restore();
  }

  // ---- the summary panel (DOM, crisp text) ------------------------------
  function showPanel() {
    if (panelShown) return; panelShown = true;
    const res = Round.result, el = document.getElementById('endpanel');
    const title = document.getElementById('end-title');
    const sub = document.getElementById('end-sub');
    const board = document.getElementById('end-board');

    // One title + sub-line per end state (Concept Brief v3.4 — four ways to end).
    const TITLES = {
      spotted:    ['SPOTTED!', 'spotted', 'The seeker found you.'],
      'all-found':['ALL FOUND', 'spotted', 'The seekers cleared the map.'],
      timeout:    ['YOU SURVIVED', 'safe', 'You outlasted the clock — hiders win.'],
      'tagged-out':['TAGGED OUT!', 'safe', 'The seekers spent their tags — hiders win.'],
    };
    let [ttl, cls, tail] = TITLES[res.reason] || TITLES.timeout;
    if (res.reason === 'spotted' && Round.finder) tail = `${Round.finder.name} found you.`;
    title.textContent = ttl; title.className = cls;

    sub.innerHTML = `${tail}<br>Score <b>${res.playerScore.toLocaleString()}</b> · survived <b>${fmt(res.playerTime)}</b>` +
      ` · ${res.rows.filter((r) => r.found).length}/${res.rows.length} found`;

    board.innerHTML = res.rows.map((r, i) => `
      <li class="${r.isPlayer ? 'me' : ''}">
        <span class="rank">${i + 1}</span>
        <span class="dot" style="background:${r.col.body}"></span>
        <span class="nm">${r.name}</span>
        <span class="st">${r.found ? 'spotted' : 'safe'} ${fmt(r.survived)}</span>
        <span class="sc">${r.score.toLocaleString()}</span>
      </li>`).join('');

    el.hidden = false;
  }
  function hidePanel() { panelShown = false; const el = document.getElementById('endpanel'); if (el) el.hidden = true; }

  function frame(ctx, t) {
    if (Round.phase !== 'over') { if (panelShown) hidePanel(); return; }
    if (Round.overT >= delay()) { draw(ctx, t); showPanel(); }
  }

  window.Reveal = { frame, draw, area, showPanel, hidePanel, delay, fmt };
})();
