/* Xelnaga site: the playable workflow scene and copy buttons. No dependencies. */
(function () {
  'use strict';

  document.documentElement.classList.add('js');

  var NS = 'http://www.w3.org/2000/svg';
  var reduceQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
  function still() { return reduceQuery.matches; }

  // The incident stays live until the PR is open: one double-charge count shared by the intro ticket
  // and the scene's ticket bar, so the damage keeps adding up while Xel works.
  var incident = 38;
  function incidentShow(bump) {
    document.querySelectorAll('.c-count').forEach(function (el) {
      el.textContent = String(incident);
      if (!bump) return;
      el.classList.remove('bump');
      void el.offsetWidth;
      el.classList.add('bump');
    });
  }
  function incidentBump() { incident++; incidentShow(true); }

  var NAMES = {
    you: 'You', raynor: 'Raynor', horner: 'Horner', tychus: 'Tychus', nova: 'Nova',
    zeratul: 'Zeratul', ada: 'Ada', artanis: 'Artanis', izsha: 'Izsha', pr: 'PR'
  };
  // Short role titles, shown with the names for viewers who don't know the team yet.
  var ROLES = {
    raynor: 'Tech Lead', horner: 'Product Owner', tychus: 'Developer', nova: 'QA',
    zeratul: 'Code Reviewer', ada: 'Delivery Manager', artanis: 'Evaluator', izsha: 'Assistant'
  };
  function who(id) {
    if (id === 'you') return 'You';
    if (id === 'pr') return 'the pull request';
    return NAMES[id] + ' (' + ROLES[id] + ')';
  }
  function avatar(id) { return id === 'you' ? 'avatar-you.svg' : 'assets/avatar-' + id + '.svg'; }

  function svgEl(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function htmlEl(tag, cls, text, parent) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }
  function list(x) { return [].concat(x); }
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function ease(t) { return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; }
  function tween(ms, step) {
    return new Promise(function (done) {
      var t0 = performance.now();
      function frame(now) {
        var t = Math.min(1, (now - t0) / ms);
        step(ease(t));
        if (t < 1) requestAnimationFrame(frame); else done();
      }
      requestAnimationFrame(frame);
    });
  }
  function onScreen(node, cb) {
    if (!('IntersectionObserver' in window)) { cb(true); return; }
    new IntersectionObserver(function (es) { cb(es[0].isIntersecting); }, { threshold: 0.35 }).observe(node);
  }

  /* ---------- Playable workflow scene ---------- */

  var PAGES = ['Ticket Overview', 'Plan', 'Open Actions', 'Code Changes', 'Team Status', 'Test reports'];

  // On the stage the role comes first (title), the name second (sub).
  var NODES = {
    you: { title: 'You', sub: 'lead \u00b7 decide', trim: 52, below: 46 },
    raynor: { title: 'Tech Lead', sub: 'Raynor' },
    horner: { title: 'Product Owner', sub: 'Horner' },
    ada: { title: 'Delivery Manager', sub: 'Ada' },
    izsha: { title: 'Your assistant', sub: 'Izsha' },
    tychus: { title: 'Developer', sub: 'Tychus' },
    nova: { title: 'QA', sub: 'Nova' },
    zeratul: { title: 'Code Reviewer', sub: 'Zeratul' },
    artanis: { title: 'Evaluator', sub: 'Artanis \u00b7 optional' },
    pr: { title: 'Pull request', sub: '', trim: 50 }
  };

  // Desktop: the stage sits left of the side panel.
  var WIDE = { view: '-50 -40 920 470', pos: { you: [80, 205], raynor: [260, 205], tychus: [440, 205], pr: [750, 205],
      horner: [425, 70], nova: [615, 70], zeratul: [615, 340], izsha: [80, 340], ada: [260, 340], artanis: [450, 355] },
    bend: { 'raynor>pr': -110, 'zeratul>raynor': -70, 'raynor>zeratul': 70 } };
  var NARROW = {
    view: '-12 0 444 840',
    pos: {
      izsha: [70, 76], you: [210, 76], horner: [350, 76],
      ada: [70, 256], raynor: [210, 256],
      zeratul: [70, 436], tychus: [210, 436], nova: [350, 436],
      pr: [210, 616], artanis: [350, 616]
    },
    bend: { 'raynor>pr': -100 }
  };
  var narrowQuery = window.matchMedia('(max-width: 600px)');
  var bends = WIDE.bend;
  function applyLayout() {
    var L = narrowQuery.matches ? NARROW : WIDE;
    Object.keys(NODES).forEach(function (id) { NODES[id].x = L.pos[id][0]; NODES[id].y = L.pos[id][1]; });
    bends = L.bend;
    return L.view;
  }

  // The story. Each beat: who sends (f) to whom (t), the card that travels (card: icon i, label l,
  // kind k), what the sender says in a bubble (say), and optionally the ticket's new status and the
  // pages that update. card and say can be keyed by sender when several people answer at once.
  var STEPS = [
    {
      title: 'Start',
      text: 'You hand a ticket to Raynor, the Tech Lead, in plain words. Raynor brings the team in.',
      beats: [
        { f: 'you', t: 'raynor', card: { i: '#', l: 'Ticket' }, say: 'Customers are charged twice when they double-click Pay. Please fix it.', status: { t: 'New', k: 'run' },
          ask: { q: 'Your move: a payment bug just came in. Hand it to the team.', ok: 'Hand it to Raynor' } },
        { f: 'raynor', t: ['horner', 'tychus', 'nova', 'zeratul', 'ada'], who: 'Raynor (Tech Lead) \u2192 the team', card: { i: '+', l: 'Join' }, say: 'Team, we have a new ticket.', status: { t: 'Team started', k: 'run' } },
        { f: 'ada', t: 'you', card: { i: '\u2261', l: 'Overview page' }, say: 'Your Ticket Overview page is ready.', page: 'Ticket Overview' }
      ]
    },
    {
      title: 'Brief',
      text: 'Horner, the Product Owner, turns the ticket into a brief with acceptance criteria. Questions come to you on one page.',
      beats: [
        { f: 'raynor', t: 'horner', card: { i: '#', l: 'Ticket' }, say: 'Please write the brief for PAY-142.', status: { t: 'Writing the brief', k: 'run' } },
        { f: 'horner', t: 'you', card: { i: '?', l: '4 questions' }, say: 'I have 4 questions for you on Open Actions.', page: 'Open Actions', status: { t: 'Waiting for your answers', k: 'you' } },
        { f: 'you', t: 'horner', card: { i: '\u2713', l: 'Answers' }, say: 'Answered all four.',
          ask: { q: 'Your move: Horner needs 4 answers on Open Actions, like "refund or block the second charge?"', ok: 'Answer the questions' } },
        { f: 'horner', t: 'raynor', card: { i: '\u2261', l: 'Brief' }, say: 'Brief ready, with 4 acceptance criteria.', status: { t: 'Brief ready', k: 'ok' } }
      ]
    },
    {
      title: 'Plan',
      text: 'Raynor writes the plan: approach, steps, tests and assumptions. Nothing is built until you approve it.',
      beats: [
        { f: 'raynor', t: 'you', card: { i: '\u2261', l: 'Plan' }, say: 'The plan is ready on your Plan page.', page: 'Plan', status: { t: 'Plan waiting for you', k: 'you' } }
      ],
      gate: {
        name: 'Gate 1',
        q: 'Your call: approve the plan, or ask for a change?',
        ok: 'Approve plan',
        alt: 'Ask for a change',
        approve: [
          { f: 'you', t: 'raynor', card: { i: '\u2713', l: 'Approved' }, g: 1, say: 'Plan approved. Go ahead.', status: { t: 'Plan approved', k: 'ok' } }
        ],
        change: [
          { f: 'you', t: 'raynor', card: { i: '~', l: 'Change' }, say: 'Keep the old payment API working for the mobile app.' },
          { f: 'raynor', t: 'you', card: { i: '\u2261', l: 'Plan v2' }, say: 'Updated: step 2 now keeps the old API for mobile.', page: 'Plan' }
        ]
      }
    },
    {
      title: 'Loops',
      text: 'Tychus builds. Nova tests and Zeratul reviews. Raynor sends anything that fails back for another loop, until all is green.',
      beats: [
        { f: 'raynor', t: 'tychus', card: { i: '\u2261', l: 'Plan' }, say: 'Loop 1: build the plan.', status: { t: 'Loop 1: building', k: 'run' } },
        { f: 'tychus', t: ['nova', 'zeratul'], card: { i: '</>', l: 'Code' }, say: 'Built, with unit tests. Ready for you two.' },
        {
          f: ['nova', 'zeratul'], t: 'raynor',
          card: { nova: { i: '\u2717', l: '1 test fails', k: 'bad' }, zeratul: { i: '!', l: '2 notes', k: 'bad' } },
          say: { nova: 'The double-click test still charges twice.', zeratul: 'Two review notes.' },
          page: 'Test reports', status: { t: 'Loop 1: 1 test fails', k: 'bad' }
        },
        { f: 'raynor', t: 'tychus', card: { i: '~', l: 'Fixes' }, say: 'Loop 2: fix the test and both notes.', status: { t: 'Loop 2: fixing', k: 'run' } },
        {
          f: ['nova', 'zeratul', 'horner'], t: 'raynor',
          card: { nova: { i: '\u2713', l: 'Tests pass', k: 'ok' }, zeratul: { i: '\u2713', l: 'Clean', k: 'ok' }, horner: { i: '\u2713', l: '4/4 criteria', k: 'ok' } },
          say: { nova: 'All tests pass.', zeratul: 'Review is clean.', horner: 'All 4 criteria met.' },
          page: 'Test reports', status: { t: 'Loop 2: all green', k: 'ok' }
        },
        { f: 'ada', t: 'you', card: { i: '\u2261', l: 'Status' }, say: 'Team Status and Code Changes are up to date.', page: ['Team Status', 'Code Changes'] }
      ]
    },
    {
      title: 'Cleanup',
      text: 'One cleanup pass over the whole change, then a full regression run. Artanis, the Evaluator, can also compare old and new on real cases.',
      beats: [
        { f: 'raynor', t: 'tychus', card: { i: '~', l: 'Cleanup' }, say: 'One cleanup pass over the whole diff.', status: { t: 'Cleanup', k: 'run' } },
        { f: 'tychus', t: 'nova', card: { i: '</>', l: 'Code' }, say: 'Clean. Ready for the regression run.' },
        { f: 'nova', t: 'raynor', card: { i: '\u2713', l: 'Regression', k: 'ok' }, say: 'Regression run passed.', page: 'Test reports', status: { t: 'Regression passed', k: 'ok' } },
        { f: 'artanis', t: 'raynor', card: { i: '\u2248', l: 'Eval report', k: 'ok' }, say: 'Optional eval on real checkouts: no case got worse.' }
      ]
    },
    {
      title: 'PR',
      text: 'Raynor shows you every commit message and the PR text. Nothing is committed or pushed without your yes.',
      beats: [
        { f: 'raynor', t: 'you', card: { i: '\u2261', l: 'Commits + PR' }, say: 'Commit messages and PR text, for your review.', status: { t: 'PR waiting for you', k: 'you' } }
      ],
      gate: {
        name: 'Gate 2',
        q: 'Your call: approve the commit and PR, or ask for a change?',
        ok: 'Approve commit and PR',
        alt: 'Ask for a change',
        approve: [
          { f: 'you', t: 'raynor', card: { i: '\u2713', l: 'Approved' }, g: 1, say: 'Approved. Ship it.' },
          { f: 'raynor', t: 'pr', card: { i: '\u2191', l: 'Pull request' }, g: 1, say: 'Committed and pushed. The PR is open.', status: { t: 'PR open', k: 'ok' } },
          { f: 'izsha', t: 'you', card: { i: '\u2261', l: 'Overview' }, say: 'Ask me any time for one overview of all your tickets.' }
        ],
        change: [
          { f: 'you', t: 'raynor', card: { i: '~', l: 'Change' }, say: 'Shorten the PR title, please.' },
          { f: 'raynor', t: 'you', card: { i: '\u2261', l: 'PR text v2' }, say: 'Done. The PR title is shorter.' }
        ]
      }
    }
  ];

  function scene() {
    var root = document.getElementById('scene');
    if (!root) return;
    var playEl = root.querySelector('.scene-play');
    var cine = root.querySelector('.cine');
    var revealed = !cine;
    playEl.hidden = !revealed;

    var stage = root.querySelector('.stage');
    var wrap = root.querySelector('.stage-wrap');
    var cam = root.querySelector('.camera');
    var actorsEl = root.querySelector('.actors');
    var overlayEl = root.querySelector('.overlay');
    var ticketEl = root.querySelector('.ticket');
    var statusEl = root.querySelector('.tk-status');
    var stepperEl = root.querySelector('.stepper');
    var playBtn = root.querySelector('.play');
    var prevBtn = root.querySelector('.prev');
    var nextBtn = root.querySelector('.next');
    var pagesEl = root.querySelector('.pages');
    var timelineEl = root.querySelector('.timeline');
    var bodyEl = root.querySelector('.step-body');
    var capText = root.querySelector('.cap-text');
    // The step caption: member names stand out, and the card fades in when the step changes.
    var NAME_RE = new RegExp('\\b(' + Object.keys(NODES).filter(function (id) { return NODES[id].sub && id !== 'you'; })
      .map(function (id) { return NODES[id].sub.split(' ')[0]; }).join('|') + ')\\b', 'g');
    // The caption under the step stays for screen readers only; the popup over the stage carries it.
    function paintNames(el, text, decode) {
      el.textContent = '';
      var chars = [];
      text.split(NAME_RE).forEach(function (part, i) {
        if (!part) return;
        var host = i % 2 ? htmlEl('b', 'who', null, el) : el;
        if (!decode) { host.appendChild(document.createTextNode(part)); return; }
        part.split('').forEach(function (c) {
          if (c === ' ') { host.appendChild(document.createTextNode(c)); return; }
          var sp = htmlEl('span', 'ch off', c, host);
          sp._c = c;
          chars.push(sp);
        });
      });
      return chars;
    }
    function setCap(text) { paintNames(capText, text, false); }

    // Decode left to right: a short front of flickering glyphs, settled text behind it.
    var GLYPHS = '#%&*+=<>/\\|[]{}01ABCDEFXYZ';
    function decode(chars, alive) {
      if (!chars.length) return;
      var t0 = performance.now(), dur = Math.min(1400, 400 + chars.length * 6), FRONT = 6;
      (function tick(now) {
        if (!alive()) return;
        var k = Math.floor(Math.min(1, (now - t0) / dur) * (chars.length + FRONT));
        chars.forEach(function (sp, i) {
          if (i < k - FRONT) { if (sp.className !== 'ch') { sp.className = 'ch'; sp.textContent = sp._c; } }
          else if (i < k) { sp.className = 'ch hot'; sp.textContent = GLYPHS[(Math.random() * GLYPHS.length) | 0]; }
        });
        if (k < chars.length + FRONT) requestAnimationFrame(tick);
      })(t0);
    }

    // Smoke: soft additive wisps from a box to a point. Each wisp drifts out a little, then is drawn in
    // along its own curve with a gentle wobble, shrinking and fading as it arrives.
    var smokeCv = null, smokeSprites = null;
    function smokeSprite(rgb) {
      var c = document.createElement('canvas'), n = 64;
      c.width = c.height = n;
      var g = c.getContext('2d'), gr = g.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
      gr.addColorStop(0, 'rgba(' + rgb + ',1)');
      gr.addColorStop(.35, 'rgba(' + rgb + ',.45)');
      gr.addColorStop(1, 'rgba(' + rgb + ',0)');
      g.fillStyle = gr; g.fillRect(0, 0, n, n);
      return c;
    }
    function smokeInto(box, tx, ty) {
      if (!smokeCv) {
        smokeCv = htmlEl('canvas', 'smoke', null, document.body);
        smokeCv.setAttribute('aria-hidden', 'true');
        smokeSprites = [smokeSprite('190,248,255'), smokeSprite('127,243,255'), smokeSprite('255,255,255'), smokeSprite('245,197,66')];
      }
      var dpr = Math.min(window.devicePixelRatio || 1, 2), W = window.innerWidth, H = window.innerHeight;
      smokeCv.width = W * dpr; smokeCv.height = H * dpr;
      var ctx = smokeCv.getContext('2d');
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      var ps = [], N = Math.round(Math.min(220, Math.max(110, box.width * box.height / 260)));
      for (var n = 0; n < N; n++) {
        var x = box.left + Math.random() * box.width, y = box.top + Math.random() * box.height;
        var dx = tx - x, dy = ty - y, len = Math.hypot(dx, dy) || 1;
        var side = (Math.random() - .5) * len * .55;
        ps.push({
          x0: x, y0: y,
          // Drift out first (a puff), then curve in.
          ox: (Math.random() - .5) * 46, oy: (Math.random() - .5) * 36 - 10,
          cx: x + dx * .45 - dy / len * side, cy: y + dy * .45 + dx / len * side - 30 * Math.random(),
          delay: Math.random() * 180 + (1 - Math.min(1, Math.hypot(x - box.left, y - box.top) / (box.width + box.height))) * 80,
          dur: 650 + Math.random() * 350,
          size: 16 + Math.random() * 26, wob: Math.random() * 6.28, wf: 3 + Math.random() * 4,
          spr: smokeSprites[Math.random() < .1 ? 3 : Math.random() < .3 ? 2 : Math.random() < .6 ? 1 : 0]
        });
      }
      var t0 = performance.now(), end = 0;
      ps.forEach(function (p) { end = Math.max(end, p.delay + p.dur); });
      smokeCv.classList.add('on');
      return new Promise(function (done) {
        (function frame(now) {
          var el = now - t0;
          ctx.clearRect(0, 0, W, H);
          ctx.globalCompositeOperation = 'lighter';
          ps.forEach(function (p) {
            var t = (el - p.delay) / p.dur;
            if (t <= 0 || t >= 1) return;
            // Ease: slow start (the puff), smooth glide, gentle arrival.
            var e = t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
            var puff = Math.sin(Math.min(1, t * 2.2) * Math.PI) * (1 - t);
            var sx = p.x0 + p.ox * puff, sy = p.y0 + p.oy * puff;
            var u = 1 - e;
            var x = u * u * sx + 2 * u * e * p.cx + e * e * tx;
            var y = u * u * sy + 2 * u * e * p.cy + e * e * ty;
            var w = Math.sin(t * p.wf + p.wob) * 7 * (1 - e);
            x += w; y -= w * .6;
            var sz = p.size * (1 - e * .88) * (.6 + .4 * Math.min(1, t * 4));
            var al = Math.min(1, t * 5) * (1 - Math.pow(t, 3)) * .3;
            ctx.globalAlpha = al;
            ctx.drawImage(p.spr, x - sz / 2, y - sz / 2, sz, sz);
          });
          ctx.globalAlpha = 1;
          if (el < end) requestAnimationFrame(frame);
          else { ctx.clearRect(0, 0, W, H); smokeCv.classList.remove('on'); done(); }
        })(t0);
      });
    }

    // Each step opens with a pause: its sentence pops up over the stage, glitching in, stays long
    // enough to read (a click skips), then flies into the step's title in the timeline.
    var popEl = htmlEl('div', 'step-pop', null, wrap);
    popEl.hidden = true;
    var popKick = htmlEl('p', 'sp-kick', null, popEl);
    var popText = htmlEl('p', 'sp-text', null, popEl);
    var popBar = htmlEl('span', 'sp-bar', null, popEl);
    var popHint = htmlEl('span', 'sp-hint', 'click to skip', popEl);
    var popSkip = null;
    // A click always does something: skip while the reading bar runs, or play on when the story is paused.
    popEl.addEventListener('click', function () {
      if (popSkip) popSkip();
      else if (!playing && !gateResolve && !repOpen) setPlaying(true);
    });
    // Hovering the popup holds the reading timer (and its bar); leaving it lets the time run on.
    var popHold = null;
    popEl.addEventListener('mouseenter', function () { if (popHold) popHold.pause(); });
    popEl.addEventListener('mouseleave', function () { if (popHold) popHold.resume(); });
    function readTimer(ms, done) {
      var left = ms, t0 = 0, t = null;
      function run() { t0 = performance.now(); t = setTimeout(done, left); popEl.classList.remove('held'); }
      run();
      return {
        pause: function () { if (!t) return; clearTimeout(t); t = null; left = Math.max(0, left - (performance.now() - t0)); popEl.classList.add('held'); },
        resume: function () { if (!t) run(); },
        stop: function () { clearTimeout(t); t = null; }
      };
    }
    function hidePop() {
      popSkip = null;
      if (popHold) popHold.stop();
      popHold = null;
      wrap.classList.remove('popping');
      popEl.hidden = true;
      popEl.className = 'step-pop';
      popEl.style.transform = '';
      if (popEl.getAnimations) popEl.getAnimations().forEach(function (an) { an.cancel(); });
    }
    async function stepPop(i, tok) {
      var s = STEPS[i], alive = function () { return tok === gen; };
      popKick.textContent = 'Step ' + (i + 1) + ' / ' + STEPS.length + ' \u00b7 ' + s.title;
      var chars = paintNames(popText, s.text, !still());
      var read = Math.max(2800, Math.min(6500, 1200 + s.text.length * 40));
      popEl.style.setProperty('--read', read + 'ms');
      popEl.className = 'step-pop';
      popEl.style.transform = '';
      popEl.hidden = false;
      wrap.classList.add('popping');
      void popEl.offsetWidth;
      popEl.classList.add('cap-in');
      decode(chars, alive);
      await new Promise(function (r) {
        popHold = readTimer(read, r);
        if (popEl.matches(':hover')) popHold.pause();
        popSkip = function () { popHold.stop(); r(); };
      });
      popSkip = null;
      popHold = null;
      await waitPlay();
      if (!alive()) return;
      chars.forEach(function (sp) { sp.className = 'ch'; sp.textContent = sp._c; });
      // Absorbed by the step's marker like smoke: the card dissolves into soft glowing wisps that
      // swirl along curved paths into the circle (or square), which draws them in and flashes.
      var target = stops[i].querySelector('.dot') || stops[i];
      if (!still() && popEl.animate) {
        var a = popEl.getBoundingClientRect(), b = target.getBoundingClientRect();
        var tx = b.left + b.width / 2, ty = b.top + b.height / 2;
        popEl.classList.remove('cap-in');
        wrap.classList.remove('popping');
        popEl.classList.add('absorb');
        stops[i].classList.remove('took', 'pull');
        var smoke = smokeInto(a, tx, ty);
        popEl.animate([
          { filter: 'blur(0) brightness(1)', opacity: 1, transform: 'none' },
          { filter: 'blur(3px) brightness(1.3)', opacity: .75, transform: 'scale(.99)', offset: .35 },
          { filter: 'blur(14px) brightness(1.6)', opacity: 0, transform: 'scale(.96)' }
        ], { duration: 520, easing: 'cubic-bezier(.4, 0, .6, 1)', fill: 'forwards' });
        setTimeout(function () { if (alive()) { void stops[i].offsetWidth; stops[i].classList.add('pull'); } }, 320);
        await smoke;
        if (!alive()) return;
      }
      hidePop();
      stops[i].classList.remove('pull', 'took');
      void stops[i].offsetWidth;
      stops[i].classList.add('took');
    }
    var ctrlEl = root.querySelector('.ctrl');
    // Wide screens: a vertical timeline, the current step opens in place. Narrow: a step bar, the caption under it.
    var verticalQuery = matchMedia('(min-width: 861px)');
    var gateEl = root.querySelector('.gate-card');
    var gateQ = root.querySelector('.gate-q');
    var okBtn = root.querySelector('.gate-card .ok');
    var altBtn = root.querySelector('.gate-card .alt');
    var logEl = root.querySelector('.log');
    var liveEl = root.querySelector('.live');

    // Stage layers.
    var defs = svgEl('defs', {}, stage);
    var pat = svgEl('pattern', { id: 'floor-grid', width: 40, height: 40, patternUnits: 'userSpaceOnUse' }, defs);
    svgEl('path', { d: 'M40 0H0V40', fill: 'none', stroke: '#2f4170', 'stroke-width': 1 }, pat);
    var fade = svgEl('radialGradient', { id: 'floor-fade', cx: '50%', cy: '55%', r: '60%' }, defs);
    svgEl('stop', { offset: '0', 'stop-color': '#fff', 'stop-opacity': 1 }, fade);
    svgEl('stop', { offset: '1', 'stop-color': '#fff', 'stop-opacity': 0 }, fade);
    var mask = svgEl('mask', { id: 'floor-mask' }, defs);
    var maskRect = svgEl('rect', { fill: 'url(#floor-fade)' }, mask);
    var floor = svgEl('rect', { class: 'floor', fill: 'url(#floor-grid)', mask: 'url(#floor-mask)' }, stage);
    var edges = svgEl('g', { class: 'edges' }, stage);
    var nodesG = svgEl('g', { class: 'nodes' }, stage);
    var fx = svgEl('g', { class: 'fx' }, stage);

    // Members stand upright on the floor: each one is an HTML tile inside the 3D camera that faces the
    // viewer, with a shadow drawn on the floor under it. Whoever is talking lifts off the floor.
    var nodeEls = {}, shadowEls = {};
    function buildNodes() {
      stage.setAttribute('viewBox', applyLayout());
      var vb = stage.viewBox.baseVal;
      [floor, maskRect].forEach(function (r) {
        r.setAttribute('x', vb.x); r.setAttribute('y', vb.y); r.setAttribute('width', vb.width); r.setAttribute('height', vb.height);
      });
      nodesG.textContent = '';
      actorsEl.textContent = '';
      nodeEls = {};
      shadowEls = {};
      Object.keys(NODES).forEach(function (id) {
        var n = NODES[id];
        shadowEls[id] = svgEl('ellipse', { cx: n.x, cy: n.y + 30, rx: id === 'pr' ? 46 : 36, ry: 12, class: 'shadow' }, nodesG);
        var a = htmlEl('div', 'actor n-' + id, null, actorsEl);
        var tile = htmlEl('div', 'tile', null, a);
        var body = htmlEl('div', 'body', null, tile);
        if (id === 'pr') htmlEl('div', 'pr-box', 'PR', body);
        else {
          var img = htmlEl('img', 'av', null, htmlEl('div', id === 'you' ? 'frame-you' : 'av-wrap', null, body));
          img.src = avatar(id);
          img.alt = '';
        }
        htmlEl('span', 'nm', n.title, body);
        if (n.sub) htmlEl('span', 'rl', n.sub, body);
        nodeEls[id] = a;
      });
      placeActors();
    }
    // Deep space behind the stage: two star fields as repeating tiles, drawn once from a fixed seed.
    function paintStars() {
      var seed = 7;
      function rnd() { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }
      function tile(w, h, n, rMax, colors) {
        var out = '<svg xmlns="http://www.w3.org/2000/svg" width="' + w + '" height="' + h + '">';
        for (var i = 0; i < n; i++) {
          var c = colors[Math.floor(rnd() * colors.length)];
          out += '<circle cx="' + (rnd() * w).toFixed(1) + '" cy="' + (rnd() * h).toFixed(1) + '" r="' +
            (.35 + rnd() * rMax).toFixed(2) + '" fill="' + c + '" opacity="' + (.25 + rnd() * .75).toFixed(2) + '"/>';
        }
        return 'url("data:image/svg+xml,' + encodeURIComponent(out + '</svg>') + '")';
      }
      var far = document.querySelector('.sp-far i'), near = document.querySelector('.sp-near i');
      if (far) far.style.backgroundImage = tile(420, 300, 140, .6, ['#cfd8ff', '#9fb3ff', '#ffffff']);
      if (near) near.style.backgroundImage = tile(640, 420, 34, 1.3, ['#ffffff', '#bfe6ff', '#ffd9a8', '#d6c4ff']);
    }
    // Put each member on its floor spot, in the camera's own pixels; --k is pixels per stage unit.
    function placeActors() {
      var vb = stage.viewBox.baseVal;
      cam.style.setProperty('--k', (stage.clientWidth / vb.width).toFixed(4));
      Object.keys(nodeEls).forEach(function (id) {
        var p = toPx(NODES[id].x, NODES[id].y);
        nodeEls[id].style.left = p[0].toFixed(1) + 'px';
        nodeEls[id].style.top = p[1].toFixed(1) + 'px';
      });
    }
    // The floor shadows follow their member: smaller when lifted, faint when stepped back.
    function syncShadows() {
      var spot = cam.classList.contains('spot');
      Object.keys(nodeEls).forEach(function (id) {
        var c = nodeEls[id].classList;
        shadowEls[id].classList.toggle('lift', c.contains('front') || (spot && id === 'you'));
        shadowEls[id].classList.toggle('dim', c.contains('dim') || (spot && id !== 'you'));
      });
    }
    buildNodes();
    paintStars();
    if (window.ResizeObserver) new ResizeObserver(function () { placeActors(); }).observe(stage);
    // Perspective makes members at the back of the floor look smaller. Whoever is active is brought to
    // the same on-screen size wherever they stand: measure each one every frame and scale it to match.
    // Members who are not active ease back to their natural, depth-sized look.
    var fix = {};
    (function equalize() {
      requestAnimationFrame(equalize);
      if (still() || document.hidden || !stage.clientWidth) return;
      var k = stage.clientWidth / stage.viewBox.baseVal.width, spot = cam.classList.contains('spot');
      Object.keys(nodeEls).forEach(function (id) {
        var a = nodeEls[id], f = fix[id] || 1, target = 1;
        if (a.classList.contains('front') || (spot && id === 'you')) {
          var el = a.querySelector(id === 'pr' ? '.pr-box' : '.av');
          var h = el ? el.getBoundingClientRect().height : 0;
          var want = (id === 'pr' ? 56 : 64) * k * (narrowQuery.matches ? 1 : 1.4);
          if (h > 0) target = Math.max(.75, Math.min(2.2, want / (h / f)));
        }
        var next = f + (target - f) * .12;
        if (Math.abs(next - f) < .0005) return;
        fix[id] = next;
        a.style.setProperty('--fix', next.toFixed(4));
      });
    })();

    var pageEls = {};
    PAGES.forEach(function (p) { pageEls[p] = htmlEl('span', 'page', p, pagesEl); });

    var stops = STEPS.map(function (s, i) {
      var li = htmlEl('li', s.gate ? 'gate-stop' : null, null, stepperEl);
      var b = htmlEl('button', null, null, li);
      b.type = 'button';
      b.setAttribute('aria-label', 'Step ' + (i + 1) + ': ' + s.title + (s.gate ? ', your call' : ''));
      htmlEl('span', 'dot', String(i + 1), b);
      var tx = htmlEl('span', 'txt', null, b);
      htmlEl('span', 'lbl', s.title, tx);
      if (s.gate) htmlEl('span', 'sub', 'your call', tx);
      b.addEventListener('click', function () { start(i); });
      return li;
    });

    // Geometry: a quadratic curve from a to b, trimmed to the avatars' edges.
    function curve(a, b) {
      var A = NODES[a], B = NODES[b];
      var dx = B.x - A.x, dy = B.y - A.y, len = Math.hypot(dx, dy);
      var bend = bends[a + '>' + b];
      if (bend == null) bend = 24;
      var cx = (A.x + B.x) / 2 - dy / len * bend, cy = (A.y + B.y) / 2 + dx / len * bend;
      function trimmed(P, t) {
        var vx = cx - P.x, vy = cy - P.y, l = Math.hypot(vx, vy);
        if (vy / l > 0.6) t += P.below || 30; // leaving or arriving from below: clear the name label
        return [P.x + vx / l * t, P.y + vy / l * t];
      }
      var s = trimmed(A, A.trim || 42), e = trimmed(B, B.trim || 42);
      return 'M' + s[0].toFixed(1) + ' ' + s[1].toFixed(1) + 'Q' + cx.toFixed(1) + ' ' + cy.toFixed(1) + ' ' + e[0].toFixed(1) + ' ' + e[1].toFixed(1);
    }

    // Stage coordinates to pixels inside the camera layer (for the HTML speech bubbles).
    // Measured before the camera's 3D transform, so the bubbles turn with the stage.
    function toPx(x, y) {
      var vb = stage.viewBox.baseVal, k = stage.clientWidth / vb.width;
      return [(x - vb.x) * k, (y - vb.y) * k];
    }

    // The camera: the stage sits on a tilted floor and turns toward whoever is talking.
    function look(ids, zoom) {
      if (still()) return;
      var vb = stage.viewBox.baseVal, dx = 0, dy = 0;
      if (ids.length) {
        var x = 0, y = 0;
        ids.forEach(function (id) { x += NODES[id].x; y += NODES[id].y; });
        dx = Math.max(-.75, Math.min(.75, ((x / ids.length - vb.x) / vb.width - .5) * 2));
        dy = ((y / ids.length - vb.y) / vb.height - .5) * 2;
      }
      var st = cam.style;
      if (narrowQuery.matches) dx *= .45;
      st.setProperty('--ry', (-dx * 18).toFixed(2) + 'deg');
      st.setProperty('--rx', (22 - dy * 10).toFixed(2) + 'deg');
      st.setProperty('--tx', (-dx * 22).toFixed(2) + '%');
      st.setProperty('--ty', (-dy * 8).toFixed(2) + '%');
      var z = zoom || (ids.length ? 1.1 : 1);
      if (narrowQuery.matches) z = 1 + (z - 1) * .35;
      st.setProperty('--s', String(z));
      // Space behind the team drifts the other way, a little: it feels far away.
      document.documentElement.style.setProperty('--px', (dx * 26).toFixed(1) + 'px');
      document.documentElement.style.setProperty('--py', (dy * 12).toFixed(1) + 'px');
    }

    function pick(x, id) { return x && typeof x === 'object' && !('l' in x) ? x[id] : x; }

    function ring(id, gold) {
      if (still()) return;
      var n = NODES[id];
      var c = svgEl('circle', { cx: n.x, cy: n.y, r: id === 'you' ? 54 : id === 'pr' ? 48 : 40, class: 'ring' + (gold ? ' gold' : '') }, fx);
      setTimeout(function () { c.remove(); }, 950);
    }

    // Arrows, cards and speech bubbles are drawn on a flat layer above the 3D scene, so nothing hides
    // behind a member. Every frame they are fitted to where each member's avatar really is on screen:
    // arrows end just outside the avatar and point straight at it, and a bubble takes the free side.
    var linksSvg = svgEl('svg', { class: 'links', 'aria-hidden': 'true' });
    overlayEl.insertBefore(linksSvg, overlayEl.firstChild);
    var ldefs = svgEl('defs', {}, linksSvg);
    [['arw2', '#9cc3ff'], ['arw2-g', '#f5c542']].forEach(function (m) {
      var mk = svgEl('marker', { id: m[0], viewBox: '0 0 10 10', refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: 'auto', markerUnits: 'userSpaceOnUse' }, ldefs);
      mk.setAttribute('markerWidth', 11); mk.setAttribute('markerHeight', 11);
      svgEl('path', { d: 'M0 0L10 5L0 10z', fill: m[1] }, mk);
    });
    var links = [], bubbles = [];

    function rel(r, v) { return { l: r.left - v.left, t: r.top - v.top, r: r.right - v.left, b: r.bottom - v.top }; }
    function avatarBox(id, v) {
      var a = nodeEls[id];
      return { av: rel(a.querySelector('.av, .pr-box').getBoundingClientRect(), v), body: rel(a.querySelector('.body').getBoundingClientRect(), v) };
    }
    // Where a ray from the avatar's centre toward (tx, ty) leaves the member's box (avatar plus labels).
    function exitPoint(B, tx, ty, gap) {
      var cx = (B.av.l + B.av.r) / 2, cy = (B.av.t + B.av.b) / 2;
      var dx = tx - cx, dy = ty - cy, l = Math.hypot(dx, dy) || 1;
      dx /= l; dy /= l;
      var box = { l: Math.min(B.av.l, B.body.l), r: Math.max(B.av.r, B.body.r), t: B.av.t, b: dy > 0 ? B.body.b : B.av.b };
      var tX = dx > 0 ? (box.r - cx) / dx : dx < 0 ? (box.l - cx) / dx : Infinity;
      var tY = dy > 0 ? (box.b - cy) / dy : dy < 0 ? (box.t - cy) / dy : Infinity;
      var t = Math.min(tX, tY) + gap;
      return [cx + dx * t, cy + dy * t];
    }
    function fitLink(L, v) {
      var A = avatarBox(L.a, v), B = avatarBox(L.b, v);
      var ax = (A.av.l + A.av.r) / 2, ay = (A.av.t + A.av.b) / 2, bx = (B.av.l + B.av.r) / 2, by = (B.av.t + B.av.b) / 2;
      var NA = NODES[L.a], NB = NODES[L.b];
      var bend = bends[L.a + '>' + L.b];
      if (bend == null) bend = 24;
      bend *= Math.hypot(bx - ax, by - ay) / (Math.hypot(NB.x - NA.x, NB.y - NA.y) || 1);
      // The bend point sits in the gap between the two members (never inside either), so each end
      // leaves its member on the line toward it and the arrow tip points straight at the avatar.
      var s1 = exitPoint(A, bx, by, 4), e1 = exitPoint(B, ax, ay, 6);
      var gx = e1[0] - s1[0], gy = e1[1] - s1[1], gap = Math.hypot(gx, gy) || 1;
      if ((gx * (bx - ax) + gy * (by - ay)) < 0) gap = 1;
      bend = Math.max(-gap * .22, Math.min(gap * .22, bend));
      var cx = (s1[0] + e1[0]) / 2 - gy / gap * bend, cy = (s1[1] + e1[1]) / 2 + gx / gap * bend;
      var s0 = exitPoint(A, cx, cy, 4), e0 = exitPoint(B, cx, cy, 6);
      L.path.setAttribute('d', 'M' + s0[0].toFixed(1) + ' ' + s0[1].toFixed(1) + 'Q' + cx.toFixed(1) + ' ' + cy.toFixed(1) + ' ' + e0[0].toFixed(1) + ' ' + e0[1].toFixed(1));
    }

    function card(c, gold) {
      var el = htmlEl('div', 'card' + (gold ? ' gold' : c.k ? ' ' + c.k : ''), null, overlayEl);
      htmlEl('span', 'card-ic', c.i, el);
      htmlEl('span', 'card-l', c.l, el);
      return el;
    }

    function bubble(id, text, gold) {
      var el = htmlEl('div', 'bubble' + (gold ? ' gold' : ''), null, overlayEl);
      // On a phone there is no free side next to anyone, so lines dock under the team, with the speaker's name.
      if (narrowQuery.matches) { el.classList.add('dock'); htmlEl('b', 'who', (id === 'you' ? 'You' : NODES[id].sub.split(' ')[0]) + ' \u00b7 ', el); }
      el.appendChild(document.createTextNode(text));
      el._id = id;
      bubbles.push(el);
      fitBubble(el, overlayEl.getBoundingClientRect(), true);
      requestAnimationFrame(function () { el.classList.add('in'); });
    }
    function clearBubbles(now) {
      bubbles.splice(0).forEach(function (b) {
        if (now) { b.remove(); return; }
        b.classList.remove('in');
        setTimeout(function () { b.remove(); }, 250);
      });
    }
    function overlap(a, b) {
      var w = Math.min(a.r, b.r) - Math.max(a.l, b.l), h = Math.min(a.b, b.b) - Math.max(a.t, b.t);
      return w > 0 && h > 0 ? w * h : 0;
    }
    // Try above, below, left and right of the speaker; take the side that covers the fewest members.
    function fitBubble(el, v, first) {
      if (el.classList.contains('dock')) {
        var W0 = overlayEl.clientWidth, H0 = overlayEl.clientHeight, y0 = H0 - 10;
        for (var i = bubbles.length - 1; i >= 0; i--) {
          var o = bubbles[i];
          if (!o.classList.contains('dock')) continue;
          o.style.width = (W0 - 20) + 'px';
          y0 -= o.offsetHeight;
          if (o === el) break;
          y0 -= 6;
        }
        el.style.transform = 'translate(10px,' + y0.toFixed(1) + 'px)';
        return;
      }
      var id = el._id, S = avatarBox(id, v), w = el.offsetWidth, h = el.offsetHeight, W = overlayEl.clientWidth;
      var cx = (S.av.l + S.av.r) / 2, cy = (S.av.t + S.av.b) / 2;
      var top = ticketEl.getBoundingClientRect().bottom - v.top + 4;
      var obstacles = [];
      Object.keys(nodeEls).forEach(function (k) {
        var B = avatarBox(k, v);
        // Members at the back still show, so they count too, just less than the ones in front.
        obstacles.push({ l: Math.min(B.av.l, B.body.l), r: Math.max(B.av.r, B.body.r), t: B.av.t, b: B.body.b, self: k === id,
          w: nodeEls[k].classList.contains('dim') && k !== id ? .5 : 1 });
      });
      bubbles.forEach(function (o) {
        if (o !== el && o._box) obstacles.push(o._box);
      });
      // Sides start past the name label (it is often wider than the avatar); above and below can also
      // lean left or right, with the tail still on the speaker.
      var sl = Math.min(S.av.l, S.body.l), sr = Math.max(S.av.r, S.body.r);
      var cands = [
        { k: 'above', x: cx - w / 2, y: S.av.t - 12 - h },
        { k: 'above-l', x: cx - w + 24, y: S.av.t - 12 - h },
        { k: 'above-r', x: cx - 24, y: S.av.t - 12 - h },
        { k: 'below', x: cx - w / 2, y: S.body.b + 10 },
        { k: 'below-l', x: cx - w + 24, y: S.body.b + 10 },
        { k: 'below-r', x: cx - 24, y: S.body.b + 10 },
        { k: 'left', x: sl - 14 - w, y: cy - h / 2 },
        { k: 'right', x: sr + 14, y: cy - h / 2 }
      ];
      var best = null;
      cands.forEach(function (c) {
        c.v = c.k.split('-')[0];
        if (c.v === 'above' || c.v === 'below') c.x = Math.min(Math.max(c.x, 6), W - w - 6);
        var box = { l: c.x, t: c.y, r: c.x + w, b: c.y + h }, score = (c.k.indexOf('-') > 0 ? 60 : 0) + (c.v === 'above' ? 0 : c.v === 'below' ? 40 : 80);
        if (box.l < 2 || box.r > W - 2) score += 1e6;
        if (box.t < top || box.b > overlayEl.clientHeight - 2) score += 1e6;
        obstacles.forEach(function (o) { score += overlap(box, o) * (o.self ? 4 : o.w || 1); });
        c.score = score; c.box = box;
        if (!best || score < best.score) best = c;
      });
      var cur = el._pos && cands.filter(function (c) { return c.k === el._pos; })[0];
      var now = performance.now();
      var pick = cur;
      if (first || !cur) pick = best;
      else if (best !== cur && cur.score > 120 && best.score < cur.score - 100 && now - (el._at || 0) > 400) pick = best;
      if (pick !== cur) { el._pos = pick.k; el._at = now; }
      el.classList.toggle('below', pick.v === 'below');
      el.classList.toggle('left', pick.v === 'left');
      el.classList.toggle('right', pick.v === 'right');
      el._box = pick.box;
      if (pick.v === 'above' || pick.v === 'below') el.style.setProperty('--tail', Math.min(Math.max(cx - pick.x, 14), w - 14).toFixed(1) + 'px');
      el.style.transform = 'translate(' + pick.x.toFixed(1) + 'px,' + pick.y.toFixed(1) + 'px)';
    }
    (function overlayLoop() {
      requestAnimationFrame(overlayLoop);
      if (document.hidden || (!links.length && !bubbles.length)) return;
      var v = overlayEl.getBoundingClientRect();
      linksSvg.setAttribute('viewBox', '0 0 ' + v.width.toFixed(1) + ' ' + v.height.toFixed(1));
      links.forEach(function (L) { fitLink(L, v); });
      bubbles.forEach(function (b) { fitBubble(b, v, false); });
    })();

    async function send(a, b, c, gold, tok) {
      var L = { a: a, b: b, path: svgEl('path', { class: 'edge' + (gold ? ' gold' : ''), 'data-to': b }, linksSvg) };
      var v = overlayEl.getBoundingClientRect();
      linksSvg.setAttribute('viewBox', '0 0 ' + v.width.toFixed(1) + ' ' + v.height.toFixed(1));
      fitLink(L, v);
      links.push(L);
      var path = L.path;
      if (!still()) {
        var g = card(c, gold);
        var len0 = path.getTotalLength();
        await tween(Math.min(1900, Math.max(1100, len0 * 3.6)), function (t) {
          if (tok !== gen) return;
          fitLink(L, overlayEl.getBoundingClientRect());
          var len = path.getTotalLength();
          path.style.strokeDasharray = len;
          path.style.strokeDashoffset = len * (1 - t);
          var p = path.getPointAtLength(len * t);
          g.style.transform = 'translate(' + p.x.toFixed(1) + 'px,' + p.y.toFixed(1) + 'px) translate(-50%, -50%)';
        });
        g.classList.add('gone');
        setTimeout(function () { g.remove(); }, 300);
        path.style.strokeDasharray = '';
        path.style.strokeDashoffset = '';
      }
      if (tok !== gen) return;
      path.classList.add('trail');
      ring(b, gold);
      if (b === 'pr') nodeEls.pr.classList.add('open');
    }

    function setStatus(st) {
      statusEl.textContent = st.t;
      statusEl.className = 'tk-status ' + st.k;
    }
    function statusBefore(i) {
      var st = { t: 'New', k: 'run' };
      for (var k = 0; k < i; k++) {
        var S = STEPS[k];
        S.beats.concat(S.gate ? S.gate.approve : []).forEach(function (b) { if (b.status) st = b.status; });
      }
      return st;
    }

    function addLog(from, b, text) {
      var li = htmlEl('li', b.g ? 'gold' : null, null, logEl);
      var img = htmlEl('img', null, null, li);
      img.src = avatar(from);
      img.alt = '';
      var body = htmlEl('div', null, null, li);
      var line = b.who || who(from) + ' \u2192 ' + list(b.t).map(who).join(', ');
      htmlEl('span', 'who', line, body);
      htmlEl('span', 'msg', text, body);
      liveEl.textContent = line + ': ' + text;
    }

    function flashPages(pages) {
      list(pages).forEach(function (p) {
        var e = pageEls[p];
        e.classList.add('seen', 'hot');
        setTimeout(function () { e.classList.remove('hot'); }, 1800);
      });
    }

    // Depth: the sender and receivers come to the front; the rest of the step sits in the middle.
    function setFront(ids) {
      Object.keys(nodeEls).forEach(function (id) { nodeEls[id].classList.toggle('front', !!ids[id]); });
      syncShadows();
    }

    async function beat(b, tok) {
      clearBubbles();
      var fr = {};
      list(b.f).concat(list(b.t)).forEach(function (n) { fr[n] = 1; });
      setFront(fr);
      look(Object.keys(fr));
      var words = 0;
      list(b.f).forEach(function (a) {
        var text = pick(b.say, a);
        words = Math.max(words, text.length);
        nodeEls[a].classList.add('talk');
        bubble(a, text, b.g);
        addLog(a, b, text);
      });
      var jobs = [];
      list(b.f).forEach(function (a) {
        list(b.t).forEach(function (t) { jobs.push(send(a, t, pick(b.card, a), b.g, tok)); });
      });
      await Promise.all(jobs);
      if (tok !== gen) return;
      list(b.f).forEach(function (n) { nodeEls[n].classList.remove('talk'); });
      if (b.status) setStatus(b.status);
      if (b.page) flashPages(b.page);
      markFresh(b);
      // Time to read the bubble before the next message.
      await sleep(still() ? 2400 : Math.min(3000, Math.max(1500, words * 38)));
    }

    function involved(s) {
      var ids = {};
      var all = s.beats.concat(s.gate ? s.gate.approve.concat(s.gate.change) : []);
      all.forEach(function (b) { list(b.f).concat(list(b.t)).forEach(function (n) { ids[n] = 1; }); });
      return ids;
    }

    // Where the caption and gate go: inside the current step, or under the step bar.
    function placeBody(i) {
      if (verticalQuery.matches && i >= 0) stops[i].appendChild(bodyEl);
      else if (verticalQuery.matches) timelineEl.insertBefore(bodyEl, ctrlEl);
      else timelineEl.appendChild(bodyEl);
      bodyEl.classList.toggle('end', i < 0);
      // Wide screens: your call opens over the stage, at the bottom centre, clear of the people who are talking.
      if (verticalQuery.matches) wrap.appendChild(gateEl); else bodyEl.appendChild(gateEl);
    }
    verticalQuery.addEventListener('change', function () { placeBody(gateEl.classList.contains('done') ? -1 : current); });

    // Ask the team: you are the lead, so at any moment you can ask for a report. The member who owns it
    // answers with what is true right now, the story waits while you read, and it goes on when you close it.
    // Each kind has one answer per step, plus one for after the PR is open (index 6).
    var NO_CODE = { a: 'No code yet. I start building once you approve the plan.', rows: [] };
    var REPORTS = {
      status: { by: 'ada', page: 'Team Status', q: 'status?', a: [
        { a: 'The team is starting up.', rows: ['Raynor: bringing the team in', 'Horner: brief comes next', 'Tychus, Nova, Zeratul: waiting for the plan'] },
        { a: 'Horner is writing the brief.', rows: ['Brief: in progress', 'Open Actions: 4 questions for you', 'Build: not started'] },
        { a: 'The plan is ready. It waits for your approval.', rows: ['Plan: ready, 5 steps', 'Gate 1: waiting for you', 'Build: starts after your yes'] },
        { a: 'The team is in the build loops.', rows: ['Tychus: building the fix', 'Nova: testing every loop', 'Zeratul: reviewing every loop'] },
        { a: 'Cleanup, then a full regression run.', rows: ['Cleanup: one pass over the whole diff', 'Regression: running', 'Eval: optional, on real checkouts'] },
        { a: 'All green. The commit and PR wait for your yes.', rows: ['Tests: all pass', 'Review: clean', 'Gate 2: waiting for you'] },
        { a: 'Done. The PR is open and the double charges stopped.', rows: ['PR: open', 'Incident: fixed'] }
      ] },
      actions: { by: 'raynor', page: 'Open Actions', q: 'actions?', a: [
        { a: 'Nothing for you yet. I will ask when I need you.', rows: [] },
        { a: 'Horner has 4 questions for you.', rows: ['Refund the second charge, or block it?', 'Which payment providers are affected?', 'Should the button show a spinner?', 'Notify the customers who were charged twice?'] },
        { a: 'One thing: approve the plan, or ask for a change.', rows: ['Gate 1: the plan, on your Plan page'] },
        { a: 'Nothing for you right now. The team is on it.', rows: [] },
        { a: 'Nothing for you right now.', rows: [] },
        { a: 'One thing: approve the commit and PR, or ask for a change.', rows: ['Gate 2: commit messages and PR text'] },
        { a: 'Nothing open. All done.', rows: [] }
      ] },
      changes: { by: 'tychus', page: 'Code Changes', q: 'changes?', a: [
        NO_CODE, NO_CODE, NO_CODE,
        { a: '3 files so far, with unit tests.', rows: ['checkout/PayButton.tsx: disable Pay while a charge runs', 'payments/charge.py: one idempotency key per order', 'tests/test_charge.py: the double-click case'] },
        { a: 'Cleanup done: the same 3 files, simpler.', rows: ['2 helpers merged into one', 'Names tidied, no behaviour change'] },
        { a: 'Final change: 3 files, +79 \u221215. It is in the PR text.', rows: [] },
        { a: 'Final change: 3 files, +79 \u221215. It is in the open PR.', rows: [] }
      ] },
      tests: { by: 'nova', page: 'Test reports', q: 'tests?', a: [
        { a: 'No tests yet. I design them once the plan is ready.', rows: [] },
        { a: 'No tests yet. I design them once the plan is ready.', rows: [] },
        { a: 'The test design is in the plan: 12 cases.', rows: ['Includes the double-click case', 'Includes a slow network case'] },
        null,
        { a: 'Regression run: 148 of 148 pass.', rows: [] },
        { a: 'All green.', rows: ['Unit: 12 of 12 pass', 'Regression: 148 of 148 pass'] },
        { a: 'All green.', rows: ['Unit: 12 of 12 pass', 'Regression: 148 of 148 pass'] }
      ] }
    };
    function reportFor(kind) {
      var R = REPORTS[kind], i = gateEl.classList.contains('done') ? 6 : current;
      var r = R.a[i];
      if (!r) {
        // Loops: the answer depends on how far the loops got.
        var st = statusEl.textContent;
        r = /all green/i.test(st) ? { a: 'Loop 2: 12 of 12 pass.', rows: ['The double-click case is fixed'] }
          : /fails|Loop 2/i.test(st) ? { a: 'Loop 1: 11 of 12 pass.', rows: ['Fails: a double-click still charges twice', 'Sent back to Tychus for loop 2'] }
          : { a: 'Loop 1 is running. First results soon.', rows: [] };
      }
      return { by: R.by, page: R.page, q: R.q, a: r.a, rows: r.rows };
    }
    var repEl = htmlEl('div', 'report-pop', null, wrap);
    repEl.setAttribute('role', 'dialog');
    repEl.setAttribute('aria-live', 'polite');
    repEl.hidden = true;
    var repHead = htmlEl('div', 'rp-head', null, repEl);
    var repImgs = [htmlEl('img', null, null, repHead), htmlEl('span', 'rp-arrow', '\u2192', repHead), htmlEl('img', null, null, repHead)];
    var repWho = htmlEl('span', 'rp-who', null, repHead);
    var repQ = htmlEl('p', 'rp-q', null, repEl);
    var repA = htmlEl('p', 'rp-a', null, repEl);
    var repRows = htmlEl('ul', 'rp-rows', null, repEl);
    var repFoot = htmlEl('div', 'rp-foot', null, repEl);
    var repPage = htmlEl('span', 'rp-page', null, repFoot);
    var repClose = htmlEl('button', 'btn primary rp-close', 'Back to work', repFoot);
    repClose.type = 'button';
    var repResume = false, repOpen = false;
    function askTeam(kind) {
      if (gateEl.classList.contains('done')) return;
      unFresh(kind);
      var r = reportFor(kind), n = NODES[r.by];
      if (!repOpen) {
        // The team waits while you read; a gate that waits for you stays as it is.
        repResume = playing && !gateResolve;
        if (repResume) setPlaying(false);
        if (popHold) popHold.pause();
      }
      repOpen = true;
      repImgs[0].src = avatar('you');
      repImgs[2].src = avatar(r.by);
      repImgs[0].alt = '';
      repImgs[2].alt = '';
      repWho.textContent = 'You \u2192 ' + n.sub + ' \u00b7 ' + n.title;
      repQ.textContent = '\u201c' + r.q + '\u201d';
      repRows.textContent = '';
      r.rows.forEach(function (t) { htmlEl('li', null, t, repRows); });
      repPage.textContent = 'Full report: your ' + r.page + ' page';
      var chars = paintNames(repA, r.a, !still());
      repEl.hidden = false;
      repEl.classList.remove('cap-in');
      wrap.classList.add('reporting');
      void repEl.offsetWidth;
      repEl.classList.add('cap-in');
      var mine = ++repGen;
      decode(chars, function () { return mine === repGen; });
      addLog('you', { t: r.by }, r.q);
      addLog(r.by, { t: 'you' }, r.a);
      if (pageEls[r.page] && pageEls[r.page].classList.contains('seen')) flashPages(r.page);
      repClose.focus({ preventScroll: true });
    }
    var repGen = 0;
    function closeReport() {
      if (!repOpen) return;
      repOpen = false;
      repGen++;
      repEl.hidden = true;
      repEl.classList.remove('cap-in');
      wrap.classList.remove('reporting');
      if (popHold && !popEl.matches(':hover')) popHold.resume();
      if (repResume) setPlaying(true);
      repResume = false;
    }
    repClose.addEventListener('click', closeReport);
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeReport(); });
    // News: when the team produces something a report would show, its question is marked "new" until you ask.
    function askBtn(kind) { return root.querySelector('.asks [data-ask="' + kind + '"]'); }
    function fresh(kind) { var b = askBtn(kind); if (b && !b.classList.contains('fresh')) { b.classList.add('fresh'); b.setAttribute('aria-label', b.textContent + ' (new)'); } }
    function unFresh(kind) { var b = askBtn(kind); if (b) { b.classList.remove('fresh'); b.removeAttribute('aria-label'); } }
    function markFresh(b) {
      var pages = list(b.page || []), k = b.status && b.status.k;
      var code = list(b.f).some(function (a) { var c = pick(b.card, a); return c && c.l === 'Code'; });
      if (k && k !== 'run') fresh('status');
      if (k === 'you' || pages.indexOf('Open Actions') >= 0 || pages.indexOf('Plan') >= 0) fresh('actions');
      if (code || pages.indexOf('Code Changes') >= 0) fresh('changes');
      if (pages.indexOf('Test reports') >= 0) fresh('tests');
    }

    // Phones: the stage is tall, so the command line sits under the ticket bar, where it stays in view.
    var asksEl = root.querySelector('.asks'), viewEl = root.querySelector('.view');
    function placeAsks() {
      if (narrowQuery.matches) ticketEl.after(asksEl); else viewEl.after(asksEl);
    }
    placeAsks();
    narrowQuery.addEventListener('change', placeAsks);
    root.querySelectorAll('.asks button').forEach(function (b) {
      b.addEventListener('click', function () { root.querySelector('.asks').classList.add('used'); askTeam(b.getAttribute('data-ask')); });
    });

    // Engine state. Each start() bumps gen; older runs see the change and stop.
    var gen = 0, playing = false, waiters = [], gateResolve = null, current = 0;

    function setPlaying(p) {
      playing = p;
      popHint.textContent = p ? 'click to skip' : 'paused \u00b7 click to play';
      popEl.classList.toggle('paused', !p);
      playBtn.textContent = p ? 'Pause' : 'Play';
      playBtn.setAttribute('aria-pressed', p ? 'true' : 'false');
      if (p) waiters.splice(0).forEach(function (f) { f(); });
    }
    function waitPlay() { return playing ? Promise.resolve() : new Promise(function (r) { waiters.push(r); }); }

    function render(i) {
      current = i;
      var s = STEPS[i];
      stops.forEach(function (li, k) {
        li.classList.toggle('done', k < i);
        li.classList.toggle('now', k === i);
        var btn = li.querySelector('button');
        if (k === i) btn.setAttribute('aria-current', 'step'); else btn.removeAttribute('aria-current');
      });
      setCap(s.text);
      hidePop();
      closeReport();
      placeBody(i);
      hideGate();
      edges.textContent = '';
      fx.textContent = '';
      clearBubbles(true);
      links.splice(0).forEach(function (L) { L.path.remove(); });
      overlayEl.querySelectorAll('.card').forEach(function (c) { c.remove(); });
      logEl.textContent = '';
      setStatus(statusBefore(i));
      look([]);
      var ids = involved(s);
      Object.keys(nodeEls).forEach(function (id) {
        nodeEls[id].classList.toggle('dim', !ids[id]);
        nodeEls[id].classList.remove('talk', 'wait', 'open', 'front');
      });
      syncShadows();
      // Pages already updated by earlier steps stay marked; later ones are cleared.
      var seenPages = {};
      for (var k = 0; k < i; k++) {
        var S = STEPS[k];
        S.beats.concat(S.gate ? S.gate.approve : []).forEach(function (bt) { list(bt.page || []).forEach(function (p) { seenPages[p] = 1; }); });
      }
      PAGES.forEach(function (p) { pageEls[p].classList.remove('hot'); pageEls[p].classList.toggle('seen', !!seenPages[p]); });
      prevBtn.disabled = i === 0;
      nextBtn.disabled = i === STEPS.length - 1;
    }

    function hideGate() {
      gateEl.hidden = true;
      playBtn.disabled = false;
      playBtn.textContent = playing ? 'Pause' : 'Play';
      gateEl.classList.remove('done');
      nodeEls.you.classList.remove('wait');
      cam.classList.remove('spot');
      syncShadows();
      gateResolve = null;
    }
    function askGate(g) {
      gateQ.textContent = g.q;
      okBtn.textContent = g.ok;
      altBtn.textContent = g.alt || '';
      okBtn.hidden = false;
      altBtn.hidden = !g.alt;
      gateEl.hidden = false;
      playBtn.disabled = true;
      playBtn.textContent = g.alt ? 'Your call' : 'Your move';
      nodeEls.you.classList.remove('dim');
      nodeEls.you.classList.add('wait');
      cam.classList.add('spot');
      syncShadows();
      look(['you'], 1.18);
      return new Promise(function (r) { gateResolve = r; });
    }
    function choose(c) {
      if (!gateResolve) return;
      var r = gateResolve;
      hideGate();
      setPlaying(true);
      r(c);
    }
    okBtn.addEventListener('click', function () { choose('approve'); });
    altBtn.addEventListener('click', function () { choose('change'); });

    async function play(seq, tok) {
      for (var k = 0; k < seq.length; k++) {
        await waitPlay();
        if (tok !== gen) return false;
        // Your own moves wait for you: the scene asks, you click.
        if (seq[k].ask) {
          await askGate(seq[k].ask);
          if (tok !== gen) return false;
        }
        await beat(seq[k], tok);
        if (tok !== gen) return false;
      }
      return true;
    }

    async function runFrom(i) {
      var tok = ++gen;
      for (var s = i; s < STEPS.length; s++) {
        render(s);
        await sleep(450);
        if (tok !== gen) return;
        await stepPop(s, tok);
        if (tok !== gen) return;
        await sleep(250);
        var S = STEPS[s];
        if (!(await play(S.beats, tok))) return;
        if (S.gate) {
          for (;;) {
            var choice = await askGate(S.gate);
            if (tok !== gen) return;
            if (!(await play(choice === 'approve' ? S.gate.approve : S.gate.change, tok))) return;
            if (choice === 'approve') break;
          }
        }
        if (s < STEPS.length - 1) {
          await waitPlay();
          await sleep(500);
          if (tok !== gen) return;
        }
      }
      finish();
    }

    function finish() {
      stops.forEach(function (li) { li.classList.add('done'); li.classList.remove('now'); });
      setCap('One ticket in, one pull request out: no more double charges. You handed it over, answered the questions and made two calls; the team did the rest.');
      placeBody(-1);
      hidePop();
      look([]);
      // The Replay button in the controls is the only action left.
      gateEl.hidden = true;
      gateEl.classList.add('done');
      gateResolve = function () { start(0); };
      setPlaying(false);
      playBtn.textContent = 'Replay';
      // Many visitors stop here: say what comes next, and that the page goes on below.
      ['status', 'actions', 'changes', 'tests'].forEach(unFresh);
      if (endEl) {
        endEl.querySelector('.end-count').textContent = String(incident);
        endEl.hidden = false;
        // The closing line decodes in, like every other message on the stage.
        var et = endEl.querySelector('.end-title'), myGen = gen;
        var chars = paintNames(et, 'That was Xel. Your next ticket could be theirs.', !still());
        setTimeout(function () { decode(chars, function () { return gen === myGen && !endEl.hidden; }); }, 1900);
      }
      document.body.classList.add('story-done');
      sky('calm');
    }

    // Until the PR is open, double charges keep coming in now and then.
    setInterval(function () {
      if (document.documentElement.getAttribute('data-sky') !== 'alert' || document.body.classList.contains('intro-pre') || still()) return;
      if (!playing || Math.random() < .5) return;
      incidentBump();
    }, 2600);

    var endEl = root.querySelector('.end-card');
    // The end card sits over the whole scene, centred on it, not only over the stage.
    if (endEl) root.querySelector('.scene-play').appendChild(endEl);
    if (endEl) endEl.querySelector('.end-replay').addEventListener('click', function () { start(0); });

    function start(i) {
      ['status', 'actions', 'changes', 'tests'].forEach(unFresh);
      if (endEl) endEl.hidden = true;
      document.body.classList.remove('story-done');
      sky('alert');
      setPlaying(true);
      runFrom(i);
    }

    playBtn.addEventListener('click', function () {
      if (gateEl.classList.contains('done')) { start(0); return; }
      if (repOpen) { repResume = true; closeReport(); return; }
      setPlaying(!playing);
    });
    prevBtn.addEventListener('click', function () { if (current > 0) start(current - 1); });
    nextBtn.addEventListener('click', function () { if (current < STEPS.length - 1) start(current + 1); });

    narrowQuery.addEventListener('change', function () {
      var was = playing || (repOpen && repResume);
      buildNodes();
      // After the story ended, keep the ending (and its card) instead of replaying the last step.
      if (gateEl.classList.contains('done')) { gen++; render(STEPS.length - 1); finish(); return; }
      runFrom(current);
      setPlaying(was);
    });

    // Start paused on step 1; play when the scene scrolls into view, pause when it leaves.
    setPlaying(false);
    runFrom(0);
    var seen = false, autoPaused = false;
    onScreen(root, function (v) {
      if (!revealed) return;
      if (v && !seen) { seen = true; if (!still()) setPlaying(true); return; }
      if (!v && playing) { autoPaused = true; setPlaying(false); }
      else if (v && autoPaused) { autoPaused = false; if (repOpen) repResume = true; else setPlaying(true); }
    });

    // The intro opens the scene: it pops in and starts playing from step 1.
    if (cine) cinematic(root, function () {
      revealed = true;
      playEl.hidden = false;
      playEl.classList.remove('pop');
      void playEl.offsetWidth;
      playEl.classList.add('pop');
      buildNodes();
      seen = true;
      start(0);
      if (still()) setPlaying(false);
    });
  }

  /* ---------- Cinematic intro ---------- */

  // A short story before the scene: a ticket lands, it has to be done right, you call Xel, the team
  // beams in around you, and a button opens the scene. Skip opens the scene at once.
  // The sky follows the story: tense when the bug lands, easing while Xel works, calm once the PR is open.
  function sky(m) { document.documentElement.setAttribute('data-sky', m || ''); }

  function cinematic(root, onOpen) {
    var cine = root.querySelector('.cine');
    var team = cine.querySelector('.c-team');
    var eyebrow = cine.querySelector('.c-eyebrow'), line = cine.querySelector('.c-line');
    var cap = cine.querySelector('.c-cap');
    var ids = ['horner', 'tychus', 'raynor', 'nova', 'zeratul', 'ada', 'artanis', 'izsha'];
    ids.forEach(function (id, i) {
      // An arc over You: the ends low, the middle high.
      var t = i / (ids.length - 1) * Math.PI;
      var m = htmlEl('div', 'c-m', null, team);
      m.style.setProperty('--x', (-Math.cos(t) * 42).toFixed(1));
      m.style.setProperty('--y', (66 - Math.sin(t) * 42).toFixed(1));
      m.style.setProperty('--i', i);
      var img = htmlEl('img', null, null, m);
      img.src = avatar(id);
      img.alt = '';
      htmlEl('span', 'c-role', id === 'izsha' ? 'Your assistant' : ROLES[id], m);
      htmlEl('span', 'c-name', NAMES[id], m);
    });
    // The story moves when you do: each shot waits for your click, so there is time to read.
    // Shots 4 and 5 (the crest, the team arriving) play by themselves.
    var SHOTS = [
      { eb: 'Incoming \u00b7 PAY-142', ln: 'A payment bug just landed.', go: 'Open the ticket' },
      { eb: 'Real money \u00b7 real customers', ln: 'Every step has to be right.', go: 'Take it on' },
      { eb: 'And it is all on you', ln: 'Five jobs. One of you.', go: 'Call your team', alt: 'Do it all myself',
        altLn: 'Alone, at 2 a.m.? Not tonight.' },
      { eb: 'Calling in', ln: 'Your team answers.', auto: 2400 },
      { eb: 'Eight experts \u00b7 one job each', ln: 'Xel is here.', auto: 4200 },
      { eb: '', ln: '' }
    ];
    // The damage keeps growing while you read: a live error feed at the foot of the ticket logs fresh
    // failures, and each duplicate charge bumps the count, until Xel takes over.
    var logEl = cine.querySelector('.c-log'), logN = 0, clock = 14 * 3600 + 2 * 60 + 7;
    var LOG = [
      ['bad', 'charge ch_8f2a \u00b7 $49.00 \u00b7 DUPLICATE'],
      ['warn', 'refund queued \u00b7 ch_7c1e'],
      ['bad', 'charge ch_91d0 \u00b7 $129.00 \u00b7 DUPLICATE'],
      ['warn', 'support #5531 \u00b7 "charged twice"'],
      ['bad', 'charge ch_a03b \u00b7 $18.50 \u00b7 DUPLICATE'],
      ['warn', 'chargeback opened \u00b7 ch_6a2f']
    ];
    function logLine() {
      var L = LOG[logN++ % LOG.length];
      clock += 1 + ((Math.random() * 3) | 0);
      var t = [clock / 3600 | 0, (clock / 60 | 0) % 60, clock % 60].map(function (v) { return (v < 10 ? '0' : '') + v; }).join(':');
      var row = htmlEl('span', 'new', null, logEl);
      htmlEl('time', null, t, row);
      htmlEl('b', L[0], L[1], row);
      while (logEl.children.length > 4) logEl.removeChild(logEl.firstChild);
      if (L[0] === 'bad' && logN > 3) incidentBump();
    }
    function resetLog() {
      logEl.textContent = ''; logN = 0; clock = 14 * 3600 + 2 * 60 + 7;
      for (var i = 0; i < 3; i++) logLine();
      [].forEach.call(logEl.children, function (r) { r.className = ''; });
    }
    setInterval(function () { if (!cine.hidden && now >= 1 && now <= 3 && !still()) logLine(); }, 1300);

    var moveEl = cine.querySelector('.c-move'), goBtn = cine.querySelector('.c-go'), altBtn = cine.querySelector('.c-alt');
    var run = 0, now = 0, moveTimer = 0;
    function caption(eb, ln) {
      cap.classList.remove('in');
      setTimeout(function () {
        eyebrow.textContent = eb;
        line.textContent = ln;
        cap.classList.toggle('alarm', now === 1);
        if (ln) cap.classList.add('in');
      }, now === 1 ? 0 : 350);
    }
    function shot(n) {
      var me = run;
      now = n;
      for (var k = 1; k <= 6; k++) cine.classList.toggle('s' + k, k <= n);
      sky(n <= 3 ? 'tense' : 'alert');
      var S = SHOTS[n - 1];
      caption(S.eb, S.ln);
      moveEl.classList.remove('in');
      clearTimeout(moveTimer);
      if (S.go) {
        // The button comes after the line has settled, so the eye reads first.
        moveTimer = setTimeout(function () {
          if (me !== run) return;
          goBtn.textContent = S.go;
          altBtn.textContent = S.alt || '';
          altBtn.hidden = !S.alt;
          moveEl.classList.add('in');
        }, still() ? 0 : n === 1 ? 2200 : 1300);
      }
      if (S.auto) setTimeout(function () { if (me === run && now === n) shot(n + 1); }, still() ? 0 : S.auto);
    }
    goBtn.addEventListener('click', function () { if (now < 6) shot(now + 1); });
    altBtn.addEventListener('click', function () {
      var S = SHOTS[now - 1];
      if (!S.altLn) return;
      line.textContent = S.altLn;
      cine.classList.add('tired');
      altBtn.hidden = true;
    });
    function play() {
      run++;
      cine.classList.remove('out', 'tired', 's1', 's2', 's3', 's4', 's5', 's6');
      cine.style.top = '';
      cine.hidden = false;
      void cine.offsetWidth;
      if (!still()) cine.classList.add('rolling');
      now = 0;
      incident = 38;
      incidentShow(false);
      resetLog();
      shot(1);
    }
    function open() {
      run++;
      clearTimeout(moveTimer);
      // Fade the intro out on top of the scene, in the same spot, so the page does not jump.
      cine.style.top = cine.offsetTop + 'px';
      cine.classList.add('out');
      setTimeout(function () { cine.hidden = true; cine.classList.remove('rolling'); }, still() ? 0 : 650);
      sky('alert');
      onOpen();
      refocus();
    }
    cine.querySelector('.c-cta').addEventListener('click', open);
    cine.querySelector('.c-skip').addEventListener('click', open);
    cine.querySelector('.c-replay').addEventListener('click', play);
    play();
    return play;
  }

  /* ---------- Copy buttons ---------- */

  function copyButtons() {
    document.querySelectorAll('.code').forEach(function (box) {
      var b = htmlEl('button', 'copy', 'Copy', box);
      b.type = 'button';
      b.addEventListener('click', function () {
        navigator.clipboard.writeText(box.querySelector('code').innerText).then(function () {
          b.textContent = 'Copied';
          setTimeout(function () { b.textContent = 'Copy'; }, 1500);
        });
      });
    });
  }

  // Space behind the page: it drifts up a little and fades out as the reader scrolls down.
  function spaceScroll() {
    var root = document.documentElement, queued = false;
    function update() {
      queued = false;
      var y = window.scrollY, h = window.innerHeight || 800;
      root.style.setProperty('--scroll', String(Math.round(y)));
      root.style.setProperty('--space-fade', Math.max(0, 1 - y / (h * 1.1)).toFixed(3));
    }
    window.addEventListener('scroll', function () {
      if (!queued) { queued = true; requestAnimationFrame(update); }
    }, { passive: true });
    window.addEventListener('resize', update);
    update();

    // The sky answers the mouse. Every layer leans away from it, nearer layers more, and a field of
    // close stars reacts right around the cursor: they slip aside and glow.
    if (still() || !window.matchMedia('(hover: hover) and (pointer: fine)').matches) return;
    var cv = document.querySelector('.sp-touch');
    var ctx = cv && cv.getContext('2d');
    // The painted star tiles cannot move one by one, so with a mouse they step back and the live
    // stars on the canvas (every depth, each pulled by the cursor in its own measure) carry the sky.
    if (ctx) root.classList.add('stars-live');
    var tx = 0, ty = 0, mx = 0, my = 0, cx = -1e4, cy = -1e4, px = -1e4, py = -1e4, live = false, W = 0, H = 0, dpr = 1;
    var stars = [];
    function seed() {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      W = window.innerWidth; H = window.innerHeight;
      if (!cv) return;
      cv.width = W * dpr; cv.height = H * dpr;
      var n = Math.min(520, Math.round(W * H / 3200)), rnd = 7;
      function r() { rnd = (rnd * 16807) % 2147483647; return rnd / 2147483647; }
      stars = [];
      // Depth: most stars sit far back (small, dim, slow); a few hang close to the camera (bigger,
      // brighter, a little out of focus) and move the most.
      for (var i = 0; i < n; i++) {
        var z = r() < .07 ? 1.15 + r() * .45 : .2 + Math.pow(r(), 1.6) * .8;
        stars.push({ x: r() * W, y: r() * H, z: z, s: .3 + z * 1.25, a: Math.min(.95, .12 + z * .5 + r() * .18), ox: 0, oy: 0, g: 0,
          c: r() < .15 ? '255,228,184' : r() < .4 ? '200,222,255' : '255,255,255' });
      }
    }
    function wake() { if (!live) { live = true; requestAnimationFrame(frame); } }
    window.addEventListener('mousemove', function (e) {
      tx = (e.clientX / W - .5) * 90;
      ty = (e.clientY / H - .5) * 60;
      cx = e.clientX; cy = e.clientY;
      wake();
    }, { passive: true });
    document.addEventListener('mouseleave', function () { tx = ty = 0; cx = cy = -1e4; wake(); });
    window.addEventListener('resize', function () { seed(); wake(); });
    function frame() {
      mx += (tx - mx) * .07;
      my += (ty - my) * .07;
      px += (cx - px) * (px < -5e3 ? 1 : .2);
      py += (cy - py) * (py < -5e3 ? 1 : .2);
      root.style.setProperty('--mx', mx.toFixed(2));
      root.style.setProperty('--my', my.toFixed(2));
      var moving = Math.abs(tx - mx) + Math.abs(ty - my) > .03 || Math.abs(cx - px) + Math.abs(cy - py) > .5;
      if (ctx && Number(root.style.getPropertyValue('--space-fade') || 1) > .02) {
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, W, H);
        // Like a small gravity well: near stars are drawn a little toward the cursor and brighten, then
        // drift back slowly on their own.
        var R = 160;
        stars.forEach(function (st) {
          var par = st.z * st.z * 1.7;
          var bx = st.x - mx * par, by = st.y - my * par;
          var dx = bx - px, dy = by - py, d = Math.hypot(dx, dy) || 1, near = Math.max(0, 1 - d / R);
          if (near > (st.n || 0) + .004) st.e = Math.max(st.e || 0, near);
          st.n = near;
          st.e = (st.e || 0) * .986;
          // Pulled in (never all the way: at most a third of the distance), nearer stars more.
          var depth = Math.pow(.3 + .7 * Math.min(st.z, 1.2), 1.5);
          var pull = Math.min(st.e * st.e * 38 * depth, d * .35);
          var gx = -dx / d * pull, gy = -dy / d * pull;
          st.ox += (gx - st.ox) * .05; st.oy += (gy - st.oy) * .05; st.g += (st.e - st.g) * .06;
          if (st.e > .005 || Math.abs(gx - st.ox) + Math.abs(gy - st.oy) > .05 || st.g > .005) moving = true;
          var x = bx + st.ox, y = by + st.oy, rad = st.s * (1 + st.g * .8), al = Math.min(1, st.a + st.g * .6);
          if (st.z > 1.1) {
            // Close to the camera: a soft, slightly out-of-focus disc around the star.
            var br = rad * 3.2, bok = ctx.createRadialGradient(x, y, 0, x, y, br);
            bok.addColorStop(0, 'rgba(' + st.c + ',' + (.16 + st.g * .2).toFixed(3) + ')');
            bok.addColorStop(1, 'rgba(' + st.c + ',0)');
            ctx.fillStyle = bok;
            ctx.beginPath(); ctx.arc(x, y, br, 0, 6.283); ctx.fill();
          }
          if (st.g > .05) {
            // A faint glow, only a few times the star's size.
            var hr = rad * 4.5, halo = ctx.createRadialGradient(x, y, 0, x, y, hr);
            halo.addColorStop(0, 'rgba(' + st.c + ',' + (st.g * .5).toFixed(3) + ')');
            halo.addColorStop(1, 'rgba(' + st.c + ',0)');
            ctx.fillStyle = halo;
            ctx.beginPath(); ctx.arc(x, y, hr, 0, 6.283); ctx.fill();
          }
          ctx.fillStyle = 'rgba(' + st.c + ',' + al.toFixed(3) + ')';
          ctx.beginPath(); ctx.arc(x, y, rad, 0, 6.283); ctx.fill();
        });
      }
      if (moving) requestAnimationFrame(frame); else live = false;
    }
    seed();
    wake();
  }

  // Until the reader scrolls past it, only the intro (and then the scene it opens) shows, moved up to
  // the middle of the screen; the bar, the headline and the rest of the page wait.
  // A link to a section (or a page opened at one) shows everything at once.
  var refocus = function () {};
  function introFocus() {
    var body = document.body, cine = document.querySelector('.cine');
    // A reload starts at the top, with the intro, instead of where the reader last was.
    if (!location.hash && 'scrollRestoration' in history) { history.scrollRestoration = 'manual'; window.scrollTo(0, 0); }
    if (!cine || window.scrollY > 10 || (location.hash && location.hash !== '#top')) {
      document.documentElement.classList.remove('intro-pre');
      return function () {};
    }
    body.classList.add('intro-focus');
    document.documentElement.classList.add('no-bar');
    var play = document.querySelector('.scene-play');
    function shown() { return !cine.hidden && !cine.classList.contains('out') ? cine : play; }
    function center() {
      var el = shown();
      if (!body.classList.contains('intro-focus') || !el || el.hidden) return;
      // Layout position (offsetTop ignores transforms, so the pop-in animation does not skew it).
      var top = 0;
      for (var n = el; n; n = n.offsetParent) top += n.offsetTop;
      var want = Math.max(10, (window.innerHeight - el.offsetHeight) / 2);
      body.style.setProperty('--focus-shift', Math.min(0, want - top).toFixed(0) + 'px');
    }
    function reveal() {
      body.classList.remove('intro-focus');
      document.documentElement.classList.remove('no-bar');
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('hashchange', reveal);
      window.removeEventListener('resize', center);
    }
    // Scrolling just to see the whole intro (on a short screen) does not count: only going past it does.
    function onScroll() {
      var r = shown().getBoundingClientRect();
      var end = r.bottom + window.scrollY - window.innerHeight + 40;
      if (window.scrollY > Math.max(10, end)) reveal();
    }
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('hashchange', reveal);
    window.addEventListener('resize', center);
    document.querySelectorAll('a[href^="#"]').forEach(function (a) {
      if (a.getAttribute('href') !== '#top') a.addEventListener('click', reveal);
    });
    refocus = center;
    return center;
  }

  var centerIntro = introFocus();
  spaceScroll();
  scene();
  centerIntro();
  // The page was hidden before the first paint; hand over to intro focus once the intro sits centred
  // (two frames, so its first position is applied without sliding there).
  requestAnimationFrame(function () {
    requestAnimationFrame(function () { document.documentElement.classList.remove('intro-pre'); });
  });
  copyButtons();
})();
