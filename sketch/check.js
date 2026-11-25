#!/usr/bin/env node
// Checks sketch/index.html in headless Chromium.
//
//   node sketch/check.js <out-dir>
//
// 1. Renders the built-in loop offline through the same engine the page plays live:
//    the whole song order, then one note per instrument sound, and writes WAVs to
//    <out-dir> for bridge/measure.py and bridge/spectrum.py.
// 2. Drives the page at phone and tablet size: Play in both modes, the sound check,
//    tapping notes into a grid, undo, sections, song order, tracks, the song data box,
//    and a reload to see the sketch come back from the device's storage.
//
// A pass here says the page works in Chromium. It says nothing about how it sounds,
// nothing about Safari on iOS, and nothing about the cloud save, which only exists
// inside the published page. Those are checked on the device.

const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

(async () => {
  const out = path.resolve(process.argv[2] || '.');
  fs.mkdirSync(out, { recursive: true });
  const url = 'file://' + path.join(__dirname, 'index.html');
  const problems = [];
  const expect = (ok, what) => { if (!ok) problems.push(what); };

  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  page.on('console', m => { if (m.type() === 'error') problems.push('console: ' + m.text()); });
  page.on('pageerror', e => problems.push('pageerror: ' + e.message));
  await page.goto(url);
  await page.waitForFunction(() => window.SketchKit);
  const save = (name, r) => {
    fs.writeFileSync(path.join(out, name + '.wav'), Buffer.from(r.wavBase64, 'base64'));
    console.log((name + '.wav').padEnd(26), 'peak', (20 * Math.log10(r.peak)).toFixed(1).padStart(6), 'dBFS', r.seconds.toFixed(1).padStart(6), 's');
  };

  // ---- 1. offline renders
  save('song', await page.evaluate(() => window.SketchKit.render({})));
  const sounds = await page.evaluate(() => {
    const I = window.SketchKit.INSTRUMENTS, list = [];
    Object.keys(I).forEach(inst => Object.keys(I[inst].presets).forEach(preset => {
      const rows = I[inst].rows;
      const pitches = rows ? rows.map(r => r[0]) : [Math.round((I[inst].lo + I[inst].hi) / 2)];
      list.push({ inst, preset, pitches });
    }));
    return list;
  });
  for (const s of sounds) {
    // one hit of each row, or one mid-range note, velocity 100, crackle off, dry
    const r = await page.evaluate(s => {
      const notes = s.pitches.map((p, i) => [p, i * 2, 1, 100]);
      return window.SketchKit.render({ tail: 2, song: {
        tempo: 120, swing: 50, tape: { wobble: 0, tone_hz: 12000, crackle: -61 },
        tracks: [{ id: 't', instrument: s.inst, preset: s.preset, reverb: -40, delay: -40 }],
        sections: [{ id: 'a', bars: Math.ceil(s.pitches.length / 2), notes: { t: notes } }], arrangement: ['a'] } });
    }, s);
    save('one-' + s.inst + '-' + s.preset, r);
  }

  // ---- 2. the page, driven
  const dbg = () => page.evaluate(() => window.SketchKit.debug());
  const songNow = () => page.evaluate(() => window.SketchKit.getSong());
  const count = async (sec, track) => (await songNow()).sections.find(s => s.id === sec).notes[track].length;

  await page.click('#play');
  await page.waitForTimeout(1200);
  const a = await dbg();
  await page.waitForTimeout(800);
  const b = await dbg();
  console.log('loop section:', JSON.stringify(a), await page.textContent('#status'));
  expect(a.ctx === 'running', 'audio context is ' + a.ctx);
  expect(a.playing && a.beat !== b.beat, 'transport did not advance in section mode');
  await page.click('details.check summary');
  await page.waitForTimeout(300);
  const meter = await page.textContent('#meter-out');
  console.log('meter while playing:', meter);
  expect(/dBFS/.test(meter), 'meter shows "' + meter + '" while playing');

  await page.click('#mode-song');
  await page.evaluate(() => { const s = window.SketchKit.getSong(); s.tempo = 180; window.SketchKit.setSong(s); });
  await page.waitForTimeout(6500);                       // 4 bars at 180 BPM is 5.3 s
  const c = await dbg();
  console.log('play song:', JSON.stringify(c));
  expect(c.mode === 'song' && c.arr >= 1, 'song mode did not move to the next entry in the order');
  await page.click('#play');
  await page.click('#undo');                             // tempo back to 78
  expect((await songNow()).tempo === 78, 'undo did not restore the tempo');
  await page.click('#mode-section');

  await page.click('#tone-test');
  await page.waitForTimeout(300);
  expect(/dBFS/.test(await page.textContent('#meter-out')), 'test tone did not reach the meter');
  await page.click('#file-test');
  await page.waitForSelector('#file-slot audio', { timeout: 90000 });
  await page.waitForFunction(() => document.querySelector('#file-slot audio').duration > 0, null, { timeout: 15000 });
  const dur = await page.evaluate(() => document.querySelector('#file-slot audio').duration);
  console.log('file player:', dur.toFixed(1), 's');
  expect(dur > 20, 'rendered file is ' + dur + ' s');
  await page.evaluate(() => document.querySelector('#file-slot audio').pause());

  // tap a note in and out of the bass grid
  await page.click('.lane[data-track="bass"] .lane-head .btn:has-text("Edit")');
  await page.waitForSelector('.ed-grid canvas');
  const before = await count('a', 'bass');
  const box = await page.locator('.ed-grid canvas').boundingBox();
  const tap = { position: { x: 5 * (box.width / 64) + 3, y: 18 + 30 * 2 + 10 } };
  await page.locator('.ed-grid canvas').click(tap);
  expect(await count('a', 'bass') === before + 1, 'tapping an empty square did not add a note');
  await page.locator('.ed-grid canvas').click(tap);
  expect(await count('a', 'bass') === before, 'tapping the note did not remove it');
  await page.click('#undo');
  expect(await count('a', 'bass') === before + 1, 'undo did not bring the note back');
  await page.click('#undo');
  expect(await count('a', 'bass') === before, 'undo did not return to the start');
  console.log('grid: add, remove, undo ok (' + before + ' bass notes)');

  // sections and order
  await page.click('#sec-dup');
  let s = await songNow();
  expect(s.sections.length === 3 && s.sections[2].name === 'C', 'duplicate did not make section C');
  await page.selectOption('#sec-bars', '8');
  await page.fill('#sec-name', 'Bridge'); await page.locator('#sec-name').blur();
  await page.click('#arr-add');
  s = await songNow();
  expect(s.sections[2].bars === 8 && s.sections[2].name === 'Bridge', 'section rename or bar change did not stick');
  expect(s.arrangement.length === 5 && s.arrangement[4] === s.sections[2].id, 'section was not added to the order');
  await page.click('#arr-left');
  expect((await songNow()).arrangement[3] === s.sections[2].id, 'move earlier did not move the entry');
  await page.click('#arr-del');
  expect((await songNow()).arrangement.length === 4, 'remove did not shorten the order');
  await page.click('#sec-new');
  await page.click('#sec-del');
  expect((await songNow()).sections.length === 3, 'new then delete did not return to three sections');

  // tracks
  await page.selectOption('#add-inst', 'pluck');
  await page.click('#add-track');
  s = await songNow();
  const added = s.tracks[s.tracks.length - 1];
  expect(s.tracks.length === 6 && added.instrument === 'pluck', 'add track did not add a pluck');
  await page.waitForSelector('.ed-grid canvas');
  await page.locator('.ed-grid canvas').click({ position: { x: 40, y: 18 + 30 * 3 + 10 } });
  expect((await songNow()).sections.find(x => x.id === (s.sections[0].id)).notes[added.id].length === 1, 'could not tap a note into the new track');
  await page.selectOption('.ed-sound select[aria-label="Sound"]', 'muted');
  expect((await songNow()).tracks[5].preset === 'muted', 'sound change did not stick');

  // song data box: out, change, back in
  await page.fill('#title', 'Check sketch'); await page.locator('#title').blur();
  await page.click('details.data summary');
  await page.waitForFunction(() => document.getElementById('data-text').value.length > 2);
  const text = await page.inputValue('#data-text');
  const parsed = JSON.parse(text);
  expect(parsed.title === 'Check sketch' && parsed.tracks.length === 6, 'song data box does not hold the sketch');
  parsed.title = 'Loaded sketch';
  await page.fill('#data-text', JSON.stringify(parsed));
  await page.click('#data-load');
  expect((await songNow()).title === 'Loaded sketch', 'load from text did not load');
  await page.fill('#data-text', '{"oops":');
  await page.click('#data-load');
  expect(/Not loaded/.test(await page.textContent('#data-msg')) && (await songNow()).title === 'Loaded sketch', 'bad text was not refused cleanly');

  // stored form survives a round trip, and the sketch survives a reload
  const same = await page.evaluate(() => {
    const K = window.SketchKit, s1 = K.getSong();
    return JSON.stringify(K.normalizeSong(JSON.parse(JSON.stringify(K.wireSong(s1))))) === JSON.stringify(s1);
  });
  expect(same, 'the stored form does not round-trip');
  expect(!(await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)), 'page scrolls sideways at 390 px');
  await page.screenshot({ path: path.join(out, 'phone.png'), fullPage: true });
  await page.reload();
  await page.waitForFunction(() => window.SketchKit);
  expect((await songNow()).title === 'Loaded sketch', 'the sketch did not come back after a reload');
  console.log('sections, order, tracks, song data, reload ok');

  // tablet, landscape: grid fits without zoom
  await page.setViewportSize({ width: 1180, height: 820 });
  await page.click('.lane[data-track="keys"] .lane-head .btn:has-text("Edit")');
  await page.waitForTimeout(200);
  expect(!(await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)), 'page scrolls sideways at 1180 px');
  await page.screenshot({ path: path.join(out, 'tablet.png'), fullPage: true });
  await browser.close();

  if (problems.length) { console.log('FAIL\n' + problems.join('\n')); process.exit(1); }
  console.log('ok');
})();
