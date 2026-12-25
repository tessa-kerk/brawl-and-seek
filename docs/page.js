(() => {
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const hero = document.getElementById('hero'), stage = hero.querySelector('.stage');
  const snow = document.getElementById('snow'), dots = snow.querySelector('.crowd');
  const cast = ['belle', 'spike', 'shelly', 'nita', 'dynamike', 'primo', 'leon', 'shelly', 'spike', 'nita', 'dynamike', 'leon'];
  dots.innerHTML = cast.map((k) => `<i><img src="assets/${k}.webp" alt="" loading="lazy"></i>`).join('');
  const list = [...dots.children], nh = document.getElementById('nh'), ns = document.getElementById('ns');
  const clamp = (v) => Math.max(0, Math.min(1, v));
  let queued = false;
  function paint() {
    queued = false;
    // The paint sweep: finishes a little before the picture lets go.
    const p = still ? .5 : clamp((scrollY / (hero.offsetHeight - innerHeight) - .06) / .74);
    stage.style.setProperty('--p', p * 100 + '%');
    stage.style.setProperty('--o', p > 0 && p < 1 ? 1 : 0);
    stage.style.setProperty('--w', p * 40);
    stage.classList.toggle('gone', p > .55);
    // Hiders turn into seekers as the row moves up the screen. One is always left hiding.
    const r = dots.getBoundingClientRect(), q = clamp((innerHeight * .85 - r.top) / (innerHeight * .5));
    const seekers = 1 + Math.round(q * 10);
    list.forEach((d, i) => d.classList.toggle('s', i < seekers));
    ns.textContent = seekers; nh.textContent = 12 - seekers;
  }
  const ask = () => { if (!queued) { queued = true; requestAnimationFrame(paint); } };
  addEventListener('scroll', ask, { passive: true }); addEventListener('resize', ask); paint();

  const keys = [...document.querySelectorAll('.keys button')], say = document.getElementById('say');
  const lines = {
    '': 'Nothing hides you. That’s just a race.',
    bush: 'Bushes only. That’s close to normal Brawl Stars, and every seeker knows where to look.',
    lake: 'Water only. There are just a few pools, so everyone’s fighting over the same spots.',
    wall: 'Walls only. The open floor is suddenly a very bad place to be.',
    floor: 'Floor only. You could be standing right in front of them.',
    all: 'Everything hides you. Good luck to the seeker.',
  };
  function update() {
    const on = keys.filter((k) => k.getAttribute('aria-pressed') === 'true');
    document.querySelectorAll('.mask').forEach((m) => m.classList.toggle('on', on.some((k) => k.dataset.k === m.dataset.m)));
    const n = on.reduce((a, k) => a + +k.dataset.n, 0);
    const line = on.length === 4 ? lines.all : on.length < 2 ? lines[on[0]?.dataset.k || ''] : '';
    say.textContent = `${n.toLocaleString('en-GB')} of 1,200 tiles hide you. ${line}`;
  }
  keys.forEach((k) => k.addEventListener('click', () => { k.setAttribute('aria-pressed', k.getAttribute('aria-pressed') !== 'true'); update(); }));
  update();

  const hiders = [...document.querySelectorAll('.hider')], chip = document.getElementById('found');
  let timer;
  hiders.forEach((b) => b.addEventListener('click', () => {
    if (b.classList.contains('out')) return;
    const name = b.querySelector('img').dataset.name;
    b.classList.add('out'); b.setAttribute('aria-label', `${name}, found`);
    const n = hiders.filter((h) => h.classList.contains('out')).length;
    chip.querySelector('img').src = b.querySelector('img').src;
    chip.querySelector('b').textContent = n === hiders.length ? 'You found everyone!' : `Spotted ${name}!`;
    chip.querySelector('span').textContent = `${n} of ${hiders.length} found`;
    chip.classList.add('show'); clearTimeout(timer); timer = setTimeout(() => chip.classList.remove('show'), 3500);
  }));
})();
