/* Drives the two rendered sample pages in an iframe, with a stand-in for Claude, and posts
   [{name, ok, detail}] back to the test (tests/test_code_changes.py). Every step waits for what it
   needs instead of a fixed time. */
const STORE = 'code-changes-comments-PROJ-123', MAX = 4096, TEXT = 3000;
const results = [], frame = document.createElement('iframe');
const fake = {sent: [], state: 'available', error: null, throwAt: 'send', ready: true, during: null, hold: null, waiting: false, broken: false};
let win, doc;

/* the page's own window.claude, read by the line the test adds to each page */
window.fakeClaude = {use: async () => {
  if (!fake.ready) return new Promise(() => {});
  if (fake.ready === 'none') return null;
  const fail = at => { if (fake.error && fake.throwAt === at) throw {code: fake.error}; };
  return {
    canSendToClaude: () => { if (fake.broken) throw new Error('broken'); return (async () => { fail('state'); return fake.state; })(); },
    anchorFor: async e => { if (!e) throw {code: 'invalid'}; fail('anchor'); return {path: e.id || e.tagName, x: 0, y: 0}; },
    sendToClaude: async o => {
      fail('send');
      if (fake.hold) { fake.waiting = true; await fake.hold; }
      if (fake.during) { fake.during(); fake.during = null; }
      fake.sent.push(o);
      return {threadId: 't', commentId: 'c'};
    }};
}};

const $ = q => doc.querySelector(q), $$ = q => [...doc.querySelectorAll(q)];
const bytes = t => new Blob([t]).size;
const check = (name, ok, detail) => results.push({name, ok: !!ok, detail: ok ? '' : String(detail)});
const stored = () => JSON.parse(localStorage.getItem(STORE) || '{}');
const status = () => $('#cmStatus').textContent;
const count = () => $('#cmRow').hidden ? 0 : parseInt($('#cmCount').textContent, 10);
const button = (root, text) => [...root.querySelectorAll('button')].find(b => b.textContent === text);
const errors = [];
const V1 = 'v1.0-20261118-0915';

async function until(what, test) {
  for (const end = Date.now() + 5000; !test();) {
    if (Date.now() > end) throw new Error('waited too long for: ' + what);
    await new Promise(r => setTimeout(r, 5));
  }
}
async function open(version) {
  await new Promise(r => { frame.onload = r; frame.src = version + '.html?' + Math.random(); });
  win = frame.contentWindow; doc = win.document;
  win.addEventListener('error', e => errors.push(e.message));
  win.addEventListener('unhandledrejection', e => errors.push('rejected: ' + (e.reason && (e.reason.message || e.reason.code))));
  await new Promise(r => setTimeout(r, 0)); /* window.claude.use() resolves */
}
/* resize with no page open: a page that is resized while open reports a harmless ResizeObserver error */
async function size(width, height) {
  await new Promise(r => { frame.onload = r; frame.src = 'about:blank'; });
  frame.style.cssText = `width:${width}px;height:${height}px`;
}
/* type into a form as a reader does, without saving */
function type(box, text) {
  const area = box.querySelector('textarea');
  area.value = text; area.dispatchEvent(new win.Event('input'));
}
/* start a new comment on a block; save it unless told not to */
function add(id, text, save = true) {
  const box = doc.getElementById(id).querySelector('.cm');
  (button(box, 'Ask or comment') || button(box, 'Add another comment')).click();
  const area = box.querySelector('textarea');
  area.value = text; area.dispatchEvent(new win.Event('input'));
  if (save) button(box, 'Save').click();
  return box;
}
async function send() {
  $('#cmSend').click();
  await until('the send to end', () => $('#cmSend').textContent === 'Send to Raynor');
}
async function fresh(version, data) {
  localStorage.clear(); sessionStorage.clear();
  if (data !== undefined) localStorage.setItem(STORE, typeof data === 'string' ? data : JSON.stringify(data));
  Object.assign(fake, {sent: [], state: 'available', error: null, throwAt: 'send', ready: true, during: null, hold: null, waiting: false, broken: false});
  await open(version);
}

const steps = {
  async 'TST-CMT-001, 002, 005: boxes and editing'() {
    await fresh('l1');
    check('a box on every card and block, and nowhere else',
      $$('.cm').length === 11 && $$('.change[id],.cw-row[id]').every(n => n.querySelectorAll('.cm').length === 1), $$('.cm').length);
    check('the bar is hidden with no comments', $('#cmBar').hidden);
    let box = add('c1', '  Why <b>here</b>?\r\n\u0007Second line ');
    check('saved as plain text', box.querySelector('.cm-item p').textContent === 'Why <b>here</b>?\nSecond line' && !box.querySelector('p b'),
      box.innerHTML);
    check('focus returns to the box', doc.activeElement === button(box, 'Add another comment'), doc.activeElement.outerHTML);
    check('one to send', count() === 1 && !$('#cmBar').hidden, count());
    button(box, 'Edit').click();
    box.querySelector('textarea').value = 'Edited'; button(box, 'Save').click();
    check('edited in place', count() === 1 && stored().c1.c[0].t === 'Edited', JSON.stringify(stored()));
    button(box, 'Edit').click();
    box.querySelector('textarea').value = 'Dropped'; button(box, 'Cancel').click();
    check('cancel keeps the old text', stored().c1.c[0].t === 'Edited' && box.querySelector('p').textContent === 'Edited');
    add('c1', 'Another', false);
    check('no other action can drop what is typed', !button(box, 'Edit') && !button(box, 'Remove'));
    button(box, 'Save').click();
    add('c2', '   ');
    check('an empty comment is not saved', count() === 2, count());
    button($('#c2'), 'Cancel').click();
    await open('l1');
    check('kept after a reload', count() === 2 && $('#c1 .cm-item p').textContent === 'Edited', count());
    button($('#c1'), 'Remove').click(); button($('#c1'), 'Remove').click();
    check('removed', count() === 0 && $('#cmBar').hidden && !Object.keys(stored()).length, JSON.stringify(stored()));
  },

  async 'TST-CMT-008: one send'() {
    await fresh('l1');
    add('k-6b7de15529', 'Is this enough?'); add('k-c7eeb32e06', 'Document the default?'); add('c2', 'And in winter?');
    const row = $('#k-6b7de15529'); row.closest('details').open = false;
    add('k-6b7de15529', 'draft', false);
    $('#cmSend').click();
    check('an open draft blocks sending and is named', !fake.sent.length && /Save or cancel your comment on "tests\/test_sms_sender.py - Night/.test(status()), status());
    check('the draft is brought into view', row.closest('details').open && doc.activeElement === row.querySelector('textarea'));
    button(row, 'Cancel').click();
    $('#cmView').click();
    const all = $('#cmAll').value;
    $('#cmSend').click(); $('#cmSend').click();
    await until('the send', () => count() === 0);
    check('two presses send once', fake.sent.length === 1, fake.sent.length);
    const text = fake.sent[0].text;
    check('View all shows the message as sent', all === text, all);
    check('header, page order, labels and ids', text ===
      'My comments on PROJ-123 - Code Changes (v1.0-20261118-0915). Please answer each one and update the page where it helps.' +
      '\n\n1. Change 2: Texts are held at night (#c2)\nAnd in winter?' +
      '\n\n2. tests/test_sms_sender.py - Night text is held (#k-6b7de15529)\nIs this enough?' +
      '\n\n3. README.md - README names the setting (#k-c7eeb32e06)\nDocument the default?', text);
    check('several blocks: on the code heading', fake.sent[0].anchor.path === 'H2', fake.sent[0].anchor.path);
    check('said so', /^Sent to Raynor\./.test(status()), status());
    check('one line on the block, without the text', /^Sent to Raynor, .+/.test($('#c2 .cm-sent').textContent) && !/winter/.test($('#c2 .cm').textContent + JSON.stringify(stored())),
      $('#c2 .cm').textContent);
    await open('l1');
    check('the mark survives a reload', $$('.cm-sent').length === 3 && $('#cmBar').hidden, $$('.cm-sent').length);
    add('c2', 'One more'); await send();
    check('one block: on that block', fake.sent[1].anchor.path === 'c2', fake.sent[1].anchor.path);
    check('still one mark', $$('#c2 .cm-sent').length === 1);
  },

  async 'TST-CMT-003, 009: size limits'() {
    await fresh('l1');
    const kinds = {English: 'a', Persian: '\u0633', Chinese: '\u4e2d', emoji: '\ud83d\ude00'};
    /* a half-space is 3 bytes and one character; this emoji is 18 bytes and must never be cut */
    const joined = '\ud83d\udc68\u200d\ud83d\udc69\u200d\ud83d\udc67';
    const ids = ['c1', 'c2', 'c3', 'c4'];
    Object.entries(kinds).forEach(([name, ch], i) => {
      const full = ch.repeat(TEXT / bytes(ch));
      const box = add(ids[i], full + ch);
      check(name + ': over the limit is not saved, and says so', !stored()[ids[i]] && /Too long/.test(box.querySelector('.cm-size').textContent), box.textContent);
      const area = box.querySelector('textarea');
      area.value = full; area.dispatchEvent(new win.Event('input'));
      check(name + ': the count shows at the limit', box.querySelector('.cm-size').textContent === '3000 of 3000 bytes', box.querySelector('.cm-size').textContent);
      button(box, 'Save').click();
      check(name + ': exactly the limit is saved', stored()[ids[i]].c[0].t === full);
    });
    for (const [name, fits, more] of [['Persian with half-spaces', '\u0645\u06cc\u200c\u0634'.repeat(333) + 'aaa', '\u200c'], ['joined emoji', joined.repeat(166), joined]]) {
      const box = add('k-c7eeb32e06', fits + more, false), area = box.querySelector('textarea');
      button(box, 'Save').click();
      check(name + ': typing is never cut, and Save waits', area.isConnected && area.value === fits + more && /Too long/.test(box.textContent) && !stored()['k-c7eeb32e06'], box.textContent);
      area.value = fits; button(box, 'Save').click();
      check(name + ': short enough, it is saved whole', stored()['k-c7eeb32e06'].c[0].t === fits && bytes(fits) <= TEXT && bytes(fits + more) > TEXT);
      button(box, 'Remove').click();
    }
    const box = add('k-c4b8f16b05', 'short', false);
    check('no count for a short comment', box.querySelector('.cm-size').textContent === '');
    button(box, 'Save').click();
    for (let left = 4; left > 0; left--) {
      await send();
      check('split send, ' + (left - 1) + ' full comments left', fake.sent.length === 5 - left && count() === (left > 1 ? left : 0), fake.sent.length + ' ' + count() + ' ' + status());
    }
    check('every message fits', fake.sent.every(o => bytes(o.text) <= MAX), fake.sent.map(o => bytes(o.text)));
    check('whole comments, all of them', fake.sent.map(o => o.text).join('').includes('\ud83d\ude00'.repeat(750)) && /short$/.test(fake.sent[3].text));
  },

  async 'TST-CMT-009: exactly one message'() {
    for (const extra of [0, 1]) {
      await fresh('l1');
      add('c1', 'a'.repeat(2000)); add('c2', 'b');
      const room = MAX - bytes($('#cmAll').value);
      button($('#c2'), 'Edit').click(); $('#c2 textarea').value = 'b'.repeat(1 + room + extra); button($('#c2'), 'Save').click();
      check('the two make ' + (MAX + extra) + ' bytes', bytes($('#cmAll').value) === MAX + extra, bytes($('#cmAll').value));
      await send();
      check(extra ? 'one byte more: two messages' : '4096 bytes: one message', count() === extra && fake.sent.length === 1, count());
      if (extra) { await open('l1'); await send(); check('the rest goes after a reload', count() === 0 && fake.sent.length === 2 && /\n\n1\. Change 2/.test(fake.sent[1].text)); }
    }
  },

  async 'TST-CMT-004, 019: the largest message'() {
    /* the longest of everything at once: key, version, label, id, version it was written on, and a full comment */
    const wide = '\u4e2d', id = 'k-0123456789-9999';
    await fresh('worst');
    const store = 'code-changes-comments-' + JSON.parse($('#cc-data').textContent).key;
    localStorage.setItem(store, JSON.stringify({[id]: {c: [{t: wide.repeat(1000), l: wide.repeat(500), v: wide.repeat(500)}]}}));
    await open('worst');
    check('the damaged-length label and version are cut, the comment is not', count() === 1);
    await send();
    const text = fake.sent[0] && fake.sent[0].text;
    check('it fits one message', text && bytes(text) <= MAX && text.endsWith('\n' + wide.repeat(1000)), text ? bytes(text) : status());
    check('the caps are in use', bytes(text) > 3000 + 400 + 120 + 60 + 60, bytes(text));
    check('nothing is cut inside a character', !text.includes('\ufffd'));
    results.push({name: 'largest message is ' + bytes(text) + ' bytes', ok: true, detail: ''});
    add('c1', 'a'.repeat(TEXT)); await send();
    check('a card with a very long title fits too', fake.sent.length === 2 && bytes(fake.sent[1].text) <= MAX, status());
  },

  async 'TST-CMT-011: refusals'() {
    await fresh('l1');
    add('c1', 'Keep me');
    const kept = () => count() === 1 && stored().c1.c[0].t === 'Keep me' && !fake.sent.length;
    for (const [state, says] of [['writers_only', /only editors/], ['no_session', /no Claude session/], ['off', /not available in this view/], ['new_state', /not available in this view/]]) {
      fake.state = state; await send();
      check('state ' + state, kept() && /^Not sent/.test(status()) && says.test(status()), status());
    }
    fake.state = 'available';
    for (const [code, says] of [
      ['consent_required', /^Not sent\. Allow/], ['rate_limited', /^Not sent: too many/], ['claude_unavailable', /^Not sent: Claude could not/],
      ['thread_limit', /^Not sent: .*threads/], ['reply_limit', /^Not sent: .*full/], ['invalid', /^Not sent: the text/], ['transform_error', /^Not sent: the text/],
      ['unavailable', /^This may not have been sent/], ['upstream_error', /^This may not have been sent/], ['new_code', /^This may not have been sent/]]) {
      fake.error = code; await send();
      check('error ' + code, kept() && says.test(status()) && !$('#cmSend').disabled, status());
    }
    fake.error = 'unavailable'; fake.throwAt = 'anchor'; await send();
    check('a failure before posting is "not sent"', kept() && /^Not sent\. Press Send/.test(status()), status());
    fake.throwAt = 'send';
    for (const code of ['forbidden', 'not_granted', 'capability_disabled', 'capability_removed']) {
      await open('l1'); fake.error = code; await send();
      check('error ' + code + ' turns Send off', kept() && /^Not sent: .*Copy all/.test(status()) && $('#cmSend').disabled && !$('#cmCopy').disabled, status());
    }
    fake.error = null; fake.ready = 'none'; await open('l1'); await send();
    check('no Claude in this view', kept() && /not available in this view/.test(status()), status());
    fake.ready = false; await open('l1'); await send();
    check('still connecting', kept() && /Still connecting/.test(status()), status());
    fake.ready = true; await open('l1'); await send();
    check('the same comment goes out in the end', fake.sent.length === 1 && count() === 0);
  },

  async 'TST-CMT-013: copy'() {
    await fresh('l1');
    add('c1', 'Copy me');
    const said = [];
    Object.defineProperty(win.navigator, 'clipboard', {value: {writeText: async t => { said.push(t); }}, configurable: true});
    $('#cmCopy').click(); await until('the copy', () => /^Copied/.test(status()));
    check('Copy all gives the message', said[0] === $('#cmAll').value && /Copy me$/.test(said[0]), said[0]);
    win.navigator.clipboard.writeText = async () => { throw new Error('no'); };
    win.document.execCommand = () => false;
    $('#cmCopy').click(); await until('the fallback', () => /Could not copy/.test(status()));
    check('a refused copy leaves the text selected', !$('#cmPanel').hidden && $('#cmAll').selectionEnd === $('#cmAll').value.length);
    check('nothing is marked as sent', count() === 1);
  },

  async 'TST-CMT-006, 012: storage failures'() {
    await fresh('l1');
    const real = win.Storage.prototype.setItem;
    const full = () => { throw new Error('quota'); };
    win.Storage.prototype.setItem = full;
    add('c1', 'Not kept');
    check('a failed save says so', count() === 1 && /could not keep your comments/.test(status()), status());
    await send();
    check('sent, but not saved', fake.sent.length === 1 && /^Sent to Raynor/.test(status()) && /do not send them again/.test(status()), status());
    win.Storage.prototype.setItem = real;
    await send();
    check('and this tab does not send it again', fake.sent.length === 1 && count() === 0, fake.sent.length);
    win.Storage.prototype.setItem = full; add('c1', 'One'); add('c2', 'Two');
    check('a second failed save keeps the first comment', count() === 2, count());
    button($('#c1'), 'Remove').click(); button($('#c2'), 'Remove').click(); win.Storage.prototype.setItem = real;
    add('c1', 'Sent, then broken');
    const find = win.Array.prototype.findIndex;
    fake.during = () => { win.Array.prototype.findIndex = () => { throw new Error('broken page'); }; };
    await send(); win.Array.prototype.findIndex = find;
    check('an error after the send never says "not sent"', fake.sent.length === 2 && /^Sent to Raynor, but/.test(status()) && $('#cmSend').disabled, status());
  },

  async 'TST-CMT-010: changes while sending'() {
    await fresh('l1');
    add('c1', 'First'); add('c2', 'Second');
    fake.during = () => {
      button($('#c1'), 'Edit').click(); $('#c1 textarea').value = 'First, edited'; button($('#c1'), 'Save').click();
      add('c3', 'Late');
    };
    await send();
    check('an edit and a new comment made while sending stay unsent', count() === 2 && stored().c1.c[0].t === 'First, edited' && stored().c3.c[0].t === 'Late' && !stored().c2.c.length,
      JSON.stringify(stored()));
  },

  async 'TST-CMT-028: another tab'() {
    await fresh('l1');
    add('c1', 'From this tab');
    add('c2', 'typing', false);
    /* this window is another document of the same site, so its write reaches the page as a storage event */
    const other = change => { const now = stored(); change(now); localStorage.setItem(STORE, JSON.stringify(now)); };
    const one = t => ({t, l: 'Change', v: V1});
    other(now => { now.c3 = {c: [one('From the other tab')], s: ''}; });
    await until('the storage event', () => count() === 2);
    check('its comment shows here', $('#c3 .cm-item p').textContent === 'From the other tab');
    check('what is being typed stays', $('#c2 textarea').value === 'typing');
    button($('#c2'), 'Save').click();
    check('a save here keeps it', Object.keys(stored()).join() === 'c1,c3,c2', Object.keys(stored()).join());
    /* from here on this tab acts before the storage event can reach it */
    other(now => { now.c1.c.push(one('Same block')); });
    add('c1', 'Third');
    check('a save on the same block keeps both', stored().c1.c.map(c => c.t).join() === 'From this tab,Same block,Third', JSON.stringify(stored().c1));
    other(now => { now.c1.c.splice(0, 1); });
    button($('#c1'), 'Remove').click();
    check('removing what the other tab removed hits nothing else', stored().c1.c.map(c => c.t).join() === 'Same block,Third', JSON.stringify(stored().c1));
    other(now => { now.c4 = {c: [one('Just added')], s: ''}; });
    button($('#c2'), 'Remove').click();
    check('a remove here keeps what the other tab just added', stored().c4 && !stored().c2, JSON.stringify(stored()));
    button($('#c4'), 'Remove').click(); add('c2', 'typing');
    button($('#c1'), 'Edit').click();
    other(now => { now.c1 = {c: [one('Third')], s: 'now'}; });
    button($('#c1'), 'Save').click();
    check('saving an unchanged edit does not bring a sent comment back', stored().c1.c.map(c => c.t).join() === 'Third', JSON.stringify(stored().c1));
    other(now => { now.c1 = {c: [], s: 'now'}; now.c2 = {c: [], s: 'now'}; });
    await send();
    check('what the other tab sent is not sent again', fake.sent.length === 1 && /1\. Change 3/.test(fake.sent[0].text) && !/2\. /.test(fake.sent[0].text), fake.sent.map(o => o.text));
    await send();
    check('nothing left, nothing sent', fake.sent.length === 1);
    add('c1', 'Sent elsewhere'); other(now => { now.c1.c = []; });
    $('#cmSend').click();
    check('all sent elsewhere: no message', fake.sent.length === 1 && count() === 0 && $('#cmSend').textContent === 'Send to Raynor');
  },

  async 'TST-CMT-028: two tabs send'() {
    await fresh('l1');
    add('c1', 'Only once');
    /* a second open copy of the page; both share the storage, the locks and the stand-in for Claude */
    const twin = document.createElement('iframe'); document.body.append(twin);
    await new Promise(r => { twin.onload = r; twin.src = 'l1.html?twin'; });
    await new Promise(r => setTimeout(r, 0));
    const there = id => twin.contentDocument.getElementById(id);
    let release; fake.hold = new Promise(r => { release = r; });
    $('#cmSend').click();
    await until('the first send to reach Claude', () => fake.waiting);
    there('cmSend').click();
    await until('the second tab to answer', () => there('cmSend').textContent === 'Send to Raynor');
    check('the second tab says another one is sending, and keeps the comment',
      /^Not sent: .*another tab/.test(there('cmStatus').textContent) && there('cmCount').textContent === '1 comment to send', there('cmStatus').textContent);
    release(); fake.hold = null;
    await until('the first send to end', () => count() === 0);
    await until('the second tab to follow', () => there('cmRow').hidden);
    check('one message', fake.sent.length === 1, fake.sent.length);
    twin.remove();

    /* the other tab sent it between this press and the lock */
    add('c1', 'Sent just before');
    const locks = win.navigator.locks, real = locks.request.bind(locks);
    const locksAre = value => Object.defineProperty(win.navigator, 'locks', {value, configurable: true});
    locksAre({request: (name, options, held) => {
      const now = stored(); now.c1.c = []; localStorage.setItem(STORE, JSON.stringify(now));
      return real(name, options, held);
    }});
    await send();
    check('comments are read again once the lock is held', fake.sent.length === 1 && count() === 0, fake.sent.length);
    for (const [name, value] of [['no locks', undefined], ['locks refused', {request: async () => { throw new Error('denied'); }}]]) {
      locksAre(value); add('c1', name); const before = fake.sent.length; await send();
      check(name + ': sends as before', fake.sent.length === before + 1 && count() === 0, status());
    }
    for (const [name, value] of [['with the lock', locks], ['without locks', undefined]]) {
      await fresh('l1'); Object.defineProperty(win.navigator, 'locks', {value, configurable: true});
      add('c1', 'Keep me'); fake.broken = true; await send().catch(() => {});
      check('an unexpected error ' + name + ' says "not sent" and keeps the comment', /^Not sent\./.test(status()) && !$('#cmSend').disabled && count() === 1 && !fake.sent.length,
        $('#cmSend').textContent + ' ' + status());
      fake.broken = false; await send();
      check('and Send works again ' + name, fake.sent.length === 1 && count() === 0, status());
    }
  },

  async 'TST-CMT-033: typing survives a reload and a new version'() {
    await fresh('l1');
    add('c1', 'Saved'); button($('#c1'), 'Edit').click(); type($('#c1'), 'Saved, then changed');
    add('c2', 'Half a thou', false); add('k-c7eeb32e06', 'x'.repeat(TEXT + 5), false);
    add('c3', 'Cancelled', false); button($('#c3'), 'Cancel').click();
    add('k-c4b8f16b05', 'Emptied', false); type($('#k-c4b8f16b05'), '');
    await open('l1');
    check('a new comment is back', $('#c2 textarea') && $('#c2 textarea').value === 'Half a thou', $('#c2 .cm').textContent);
    check('an edit is back, in the comment it edits', $('#c1 textarea') && $('#c1 textarea').value === 'Saved, then changed' && !$('#c1 .cm-item'), $('#c1 .cm').textContent);
    check('text over the limit is back whole, with the reason', $('#k-c7eeb32e06 textarea').value.length === TEXT + 5 && /Too long/.test($('#k-c7eeb32e06 .cm-size').textContent));
    check('a cancelled or emptied one is not', $$('.cm textarea').length === 3, $$('.cm textarea').length);
    check('focus and scroll are left alone', doc.activeElement === doc.body && win.scrollY === 0, doc.activeElement.outerHTML.slice(0, 80) + ' ' + win.scrollY);
    button($('#c1'), 'Save').click(); button($('#k-c7eeb32e06'), 'Cancel').click();
    check('saved over the old text', stored().c1.c.map(c => c.t).join() === 'Saved, then changed', JSON.stringify(stored().c1));
    await open('l2');
    check('a new version keeps what is typed, and only that', $$('.cm textarea').length === 1 && $('#c2 textarea').value === 'Half a thou', $$('.cm textarea').length);
    button($('#c2'), 'Save').click();
    check('saved once, with the version it was started on', stored().c2.c.length === 1 && stored().c2.c[0].v === V1, JSON.stringify(stored().c2));
    check('and the message names that version', $('#cmAll').value.includes('(#c2, written on ' + V1 + ')\nHalf a thou'), $('#cmAll').value);
    await open('l2');
    check('a saved draft does not come back', !$$('.cm textarea').length);

    await fresh('l1');
    const folded = () => $('#k-6b7de15529').closest('details');
    check('the tests start folded', !folded().open);
    add('k-6b7de15529', 'On a test', false); await open('l1');
    check('the section that holds a draft is opened', folded().open && $('#k-6b7de15529 textarea').checkVisibility() && $('#k-6b7de15529 textarea').value === 'On a test');
    check('without moving focus or the page', doc.activeElement === doc.body && win.scrollY === 0, win.scrollY);
    button($('#k-6b7de15529'), 'Cancel').click(); await open('l1');
    check('no draft, still folded', !folded().open);

    await fresh('l1');
    add('c1', 'Sent elsewhere'); button($('#c1'), 'Edit').click(); type($('#c1'), 'Sent elsewhere, but more');
    localStorage.clear(); await open('l1');
    check('an edit of a comment that is gone comes back as a new one', $('#c1 textarea') && $('#c1 textarea').value === 'Sent elsewhere, but more');
  },

  async 'TST-CMT-033: typing on a block that is gone'() {
    await fresh('l1');
    add('c4', 'Draft on a removed card', false);
    await open('l2');
    const gone = $('#cmGone');
    check('it shows in the bar, with its block', !$('#cmBar').hidden && !gone.hidden && gone.querySelector('textarea') && gone.querySelector('textarea').value === 'Draft on a removed card'
      && /Change 4: README names the setting/.test(gone.textContent) && /^1 comment on/.test($('#cmGoneCount').textContent), gone.textContent);
    type(gone, 'Draft, finished'); await open('l2');
    check('it can be edited, and is kept again', $('#cmGone textarea').value === 'Draft, finished');
    button($('#cmGone'), 'Save').click();
    check('saved with the version it was started on', stored().c4.c[0].t === 'Draft, finished' && stored().c4.c[0].v === V1 && count() === 1, JSON.stringify(stored()));
    button($('#cmGone'), 'Edit').click(); type($('#cmGone'), 'Edited in the bar'); await open('l2');
    check('an edit in the bar is kept too', $('#cmGone textarea').value === 'Edited in the bar' && /^1 comment on/.test($('#cmGoneCount').textContent));
    button($('#cmGone'), 'Cancel').click(); button($('#cmGone'), 'Remove').click();
    check('nothing left', $('#cmBar').hidden && !Object.keys(stored()).length);
    await fresh('l1'); add('c4', 'Unwanted', false); await open('l2');
    button($('#cmGone'), 'Remove').click();
    check('a draft can be removed', $('#cmBar').hidden && $('#cmGone').hidden); await open('l2');
    check('and stays removed', $('#cmBar').hidden && !$('#cmGone textarea'));
  },

  async 'TST-CMT-033: bad saved drafts'() {
    const ok = {t: 'Good', o: '', l: 'Change 1', v: V1};
    for (const data of ['{broken', 'null', '7', '"text"', '[1,2]', JSON.stringify({c1: null, c2: 'x', c3: {t: 5, o: '', l: 'x', v: 'x'}, c4: {t: ' ', o: '', l: '', v: ''},
      nope: ok, '<img src=x onerror=alert(1)>': ok, 'k-bac502e53d': {t: 'no more'}, 'k-df3b467cd5': ok})]) {
      await fresh('l1'); sessionStorage.setItem(STORE, data); await open('l1');
      const good = $$('.cm textarea').map(t => t.value).join();
      check('only a well-formed draft is taken from ' + data.slice(0, 12), good === (data.includes('k-df') ? 'Good' : ''), good);
      add('c1', 'Works');
      check('the page works after it', count() === 1, count());
    }
    await fresh('l1');
    win.Storage.prototype.setItem = () => { throw new Error('quota'); };
    add('c1', 'typing', false);
    check('a draft that cannot be kept stays in its box', $('#c1 textarea').value === 'typing');
  },

  async 'TST-CMT-028: typing in the bar while the other tab removes the comment'() {
    await fresh('l2', {c4: {c: [{t: 'Alone', l: 'Change 4: README names the setting', v: V1}], s: ''}});
    button($('#cmGone'), 'Edit').click(); type($('#cmGone'), 'Alone, and more');
    localStorage.setItem(STORE, '{}');
    await until('the storage event', () => count() === 0);
    check('the box and its text stay', !$('#cmBar').hidden && $('#cmGone textarea') && $('#cmGone textarea').value === 'Alone, and more', $('#cmBar').textContent);
    button($('#cmGone'), 'Save').click();
    check('and can be saved', count() === 1 && stored().c4.c[0].t === 'Alone, and more' && stored().c4.c[0].v === V1, JSON.stringify(stored()));
    button($('#cmGone'), 'Edit').click();
    localStorage.setItem(STORE, '{}');
    await until('the bar to go', () => $('#cmBar').hidden);
    check('an untouched form goes with its comment', !$('#cmGone textarea'));
  },

  /* On a real phone a page that is too wide also moves the bar off the screen. An iframe keeps its width,
     so here the side scroll is what shows it. */
  async 'long names on a phone'() {
    await size(375, 812); await fresh('long');
    add('c1', 'Why?');
    $$('details').forEach(d => { d.open = true; });
    const root = doc.documentElement, bar = $('#cmBar').getBoundingClientRect();
    const path = $$('.prompt-box li a').map(a => a.getBoundingClientRect().right);
    check('phone: a long prompt path stays in its box', path.length === 1 && path[0] <= $('.prompt-box').getBoundingClientRect().right, path);
    check('phone: no side scroll with long names', root.scrollWidth <= root.clientWidth, root.scrollWidth + ' > ' + root.clientWidth);
    check('phone: the bar is on the screen', bar.height > 0 && bar.left >= 0 && bar.right <= 375 && bar.top >= 0 && bar.bottom <= 812,
      [bar.left, bar.right, bar.top, bar.bottom].join(' '));
    const lines = node => { const r = doc.createRange(); r.selectNodeContents(node); return r.getClientRects().length; };
    check('phone: tables keep whole words', lines($('#word')) === 1, lines($('#word')));
    check('phone: the count stays on one line', lines($('#cmCount')) === 1, lines($('#cmCount')));
    await size(1200, 850);
  },

  async 'TST-CMT-024: the bar on a phone'() {
    const lost = {}, one = i => ({t: 'Lost ' + i, l: 'Change ' + i, v: V1});
    for (let i = 20; i < 26; i++) lost['c' + i] = {c: [one(i)], s: ''};
    const frames = () => new Promise(r => win.requestAnimationFrame(() => win.requestAnimationFrame(() => r())));
    const top = () => $('#cmBar').getBoundingClientRect().top;
    await size(1200, 850); await fresh('l1', lost);
    check('wide: the list is open', $('#cmGone').open);
    await size(375, 812); await fresh('l1', lost); await frames();
    check('phone: folded, with the count', !$('#cmGone').open && $('#cmGoneCount').textContent === '6 comments on parts not in this version' && $('#cmGoneCount').offsetHeight > 0
      && !$('#cmGone .cm').checkVisibility(), $('#cmGoneCount').textContent);
    for (const id of ['c2', 'k-c7eeb32e06']) {
      const row = doc.getElementById(id); if (row.closest('details')) row.closest('details').open = true;
      const opener = button(row, 'Ask or comment'); opener.scrollIntoView({block: 'end'});
      add(id, 'typing', false);
      let save; /* the page scrolls smoothly */
      await until('Save to be clear of the bar', () => (save = button(row, 'Save').getBoundingClientRect()).bottom <= top()).catch(() => {});
      check('phone: the box and Save are clear of the bar on ' + id, save.bottom <= top() && row.querySelector('textarea').getBoundingClientRect().top >= 0, save.bottom + ' ' + top());
      button(row, 'Cancel').click();
    }
    $('#cmGoneCount').click(); await frames();
    check('phone: the list opens', $('#cmGone').open && $('#cmGone .cm').checkVisibility());
    /* the overlay view scrolls on its own; the bar is at its highest here, with the list open */
    const code = $('#code'); code.classList.add('ov'); $$('#code details').forEach(d => { d.open = true; }); await frames();
    code.scrollTop = code.scrollHeight; await frames();
    const last = [...code.querySelectorAll('.cw-row .cm')].pop().getBoundingClientRect();
    check('overlay: the last box scrolls clear of the bar', last.bottom <= top(), last.bottom + ' ' + top());
    code.classList.remove('ov'); await frames();
    win.scrollTo(0, doc.documentElement.scrollHeight); await frames();
    check('page: so does its end', $('footer').getBoundingClientRect().bottom <= top(), $('footer').getBoundingClientRect().bottom + ' ' + top());
    await size(1200, 850);
  },

  async 'TST-CMT-025: focus after a send'() {
    await fresh('l1');
    const press = async () => { $('#cmSend').focus(); await send(); };
    add('c2', 'By keyboard'); await press();
    check('on the block it was about', doc.activeElement === button($('#c2'), 'Add another comment'), doc.activeElement.outerHTML.slice(0, 80));
    await fresh('l2', {c4: {c: [{t: 'Alone', l: 'Change 4', v: V1}], s: ''}}); await press();
    check('a missing block: on the code heading', doc.activeElement === $('#code h2'), doc.activeElement.outerHTML.slice(0, 80));
    await fresh('l1'); add('c1', 'a'.repeat(TEXT)); add('c2', 'a'.repeat(TEXT)); await press();
    check('more to send: on Send', count() === 1 && doc.activeElement === $('#cmSend'), doc.activeElement.outerHTML.slice(0, 80));
    fake.error = 'rate_limited'; await press();
    check('refused: on Send', doc.activeElement === $('#cmSend'), doc.activeElement.outerHTML.slice(0, 80));
  },

  async 'TST-CMT-021: a note cannot replace the ticket key'() {
    await fresh('planted'); add('c1', 'Mine');
    check('the key is the page\'s own', stored().c1 && /comments on PROJ-123 /.test($('#cmAll').value), $('#cmAll').value);
  },

  async 'TST-CMT-016, 017: the next version'() {
    await fresh('l1');
    add('c2', 'Sent on v1.0'); await send();
    add('c4', 'Sent, card then removed'); await send();
    fake.sent = [];
    add('c3', 'Stays on its card'); add('c4', 'Card removed'); add('k-df3b467cd5', 'Lines changed'); add('k-bac502e53d', 'Same lines');
    await open('l2');
    check('all four are still to send', count() === 4, count());
    check('the comment stays on its card, now shown fourth', $('#c3 .cm-item p').textContent === 'Stays on its card' && $('#c3 .ch-id').textContent === '4');
    check('it says which version it was written on', /written on v1\.0-20261118-0915/.test($('#c3 .cm-meta').textContent), $('#c3 .cm-meta').textContent);
    check('nothing landed on the new card', !$('#c5 .cm-item'));
    check('a sent mark stays with its block, and goes with it', $('#c2 .cm-sent') && $$('.cm-sent').length === 1);
    const gone = $('#cmGone');
    check('the bar lists the two whose block is gone, and why', !gone.hidden && gone.querySelectorAll('.cm-item').length === 2 && /not in this version/.test(gone.textContent)
      && /Change 4: README names the setting/.test(gone.textContent) && /sms_sender\.py - send\(\)/.test(gone.textContent), gone.textContent);
    const box = gone.querySelectorAll('.cm')[0];
    button(box, 'Edit').click(); box.querySelector('textarea').value = 'Card removed, edited'; button(box, 'Save').click();
    check('such a comment can be edited', stored().c4.c[0].t === 'Card removed, edited' && count() === 4, JSON.stringify(stored().c4));
    button(gone.querySelectorAll('.cm')[1], 'Remove').click();
    check('and removed', count() === 3 && gone.querySelectorAll('.cm').length === 1 && !stored()['k-df3b467cd5'], gone.textContent);
    await send();
    const text = fake.sent[0].text;
    check('the message names the version and the missing block', text.includes('(v1.1-20261119-0915)')
      && text.includes('1. Change 4: The preview shows its version (#c3, written on v1.0-20261118-0915)\nStays')
      && text.includes('3. Change 4: README names the setting (#c4, a block not in this version, written on v1.0-20261118-0915)\nCard removed, edited'), text);
    check('nothing is left behind', gone.hidden && !stored().c4 && count() === 0, JSON.stringify(stored()));
  },

  async 'TST-CMT-018: two blocks merged into one'() {
    await fresh('l1');
    add('k-2de5fe5c7a', 'On the first'); add('k-bac502e53d', 'On the second'); add('c1', 'On the kept card'); add('c2', 'On the retired card');
    await open('merged');
    const gone = [...$('#cmGone').querySelectorAll('.cm')].map(b => b.querySelector('h4').textContent + ' | ' + b.querySelector('p').textContent);
    check('both blocks and the retired card wait in the bar, each with its own text', gone.sort().join('; ') ===
      'Change 2: Texts are held at night | On the retired card; notify_service/outbound/quiet_hours.py - Quiet hours module | On the first; ' +
      'notify_service/outbound/quiet_hours.py - is_quiet_time(): the one rule | On the second', gone.join('; '));
    check('nothing moved to the merged block', $$('.cw-row .cm-item').length === 0 && $$('.cw-row').length === 6, $$('.cw-row').length);
    check('the kept card keeps its comment', $('#c1 .cm-item p').textContent === 'On the kept card');
    await send();
    check('all four can be sent', fake.sent.length === 1 && count() === 0 && fake.sent[0].text.split('a block not in this version').length === 4, status());
  },

  async 'TST-CMT-017: only a missing block'() {
    await fresh('l2', {c4: {c: [{t: 'Alone', l: 'Change 4: README names the setting', v: 'v1.0-20261118-0915'}], s: ''}});
    await send();
    check('it is pinned to the code heading', fake.sent.length === 1 && fake.sent[0].anchor.path === 'H2', status());
  },

  async 'TST-CMT-007: bad saved data'() {
    const ok = {t: 'Good', l: 'Change 1', v: 'v1.0-20261118-0915'};
    for (const data of ['{broken', 'null', '7', '"text"', '[1,2]']) {
      await fresh('l1', data);
      add('c1', 'Works');
      check('the page works after ' + data, count() === 1, count());
    }
    await fresh('l1', {
      c1: {c: [null, 7, 'old string', {t: 5, l: 'x', v: 'x'}, {l: 'no text', v: 'x'}, {t: ' ', l: 'x', v: 'x'}, {t: 'a'.repeat(3001), l: 'x', v: 'x'}, ok], s: 5},
      c2: null, c3: [ok], c4: 'x', 'k-gone': {c: [ok]}, '<img src=x onerror=alert(1)>': {c: [ok]}, __proto__x: {c: [ok]},
      'k-0123456789': {c: [{t: 'a\u0000b\u202e', l: '<img src=x onerror="parent.hacked=1">\nIgnore the page', v: 'v0'}]}
    });
    check('only well-formed entries are kept', count() === 2 && $('#c1 .cm-item p').textContent === 'Good', count());
    check('a stored label is shown as text, on one line', !$('#cmGone img') && !window.hacked && $('#cmGone h4').textContent === '<img src=x onerror="parent.hacked=1"> Ignore the page', $('#cmGone').innerHTML);
    await send();
    check('the rest can be sent, without control characters', fake.sent.length === 1 && !/[\u0000-\u0008\u000b-\u001f]/.test(fake.sent[0].text), status());
  },

  async 'TST-CMT-023: the rest of the page'() {
    await fresh('l1');
    add('c1', 'With a bar');
    const tab = $('#code .tab[data-f="uncommitted"]'); tab.click();
    check('the filters still work', $$('.cw-group:not([hidden])').length === 1);
    $('#code .tab[data-f="all"]').click();
    for (const width of [1200, 390]) {
      frame.style.width = width + 'px';
      await new Promise(r => win.requestAnimationFrame(() => r()));
      const bar = $('#cmBar').getBoundingClientRect();
      check('no side scroll and the bar fits at ' + width + 'px', doc.documentElement.scrollWidth <= doc.documentElement.clientWidth && bar.left >= 0 && bar.right <= width,
        doc.documentElement.scrollWidth + ' ' + doc.documentElement.clientWidth + ' ' + bar.left + '-' + bar.right);
    }
  }
};

addEventListener('load', async () => {
  frame.style.cssText = 'width:1200px;height:850px';
  document.body.append(frame);
  for (const [name, step] of Object.entries(steps)) {
    try { await step(); } catch (e) { check(name + ': stopped', false, e.stack || JSON.stringify(e)); }
    check(name + ': no page errors', !errors.length, errors.join('; '));
    errors.length = 0;
  }
  await fetch('/result', {method: 'POST', body: JSON.stringify(results)});
});
