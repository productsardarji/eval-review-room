// Offline test of index.html: jsdom for the page, Python DuckDB for the SQL (DuckDB-WASM needs a real browser).
//   cd tests/page && npm install jsdom@24 && node test_page.js ../..
const fs = require('fs'), path = require('path'), {spawn} = require('child_process'), readline = require('readline');
const {JSDOM} = require('jsdom');
const ROOT = path.resolve(process.argv[2] || path.join(__dirname, '..', '..'));
const py = spawn('python3', [path.join(__dirname, 'bridge.py')]);
const pending = new Map(); let nid = 0;
readline.createInterface({input: py.stdout}).on('line', l => { const m = JSON.parse(l); const p = pending.get(m.id); pending.delete(m.id); m.err ? p.rej(new Error(m.err)) : p.res(m.ok); });
const call = msg => new Promise((res, rej) => { const id = ++nid; pending.set(id, {res, rej}); py.stdin.write(JSON.stringify({...msg, id}) + '\n'); });
const html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8').replace('<script type="module">', '<script>');
const errors = [];
const dom = new JSDOM(html, {runScripts: 'dangerously', url: 'http://localhost/eval-review-room/', pretendToBeVisual: true,
  beforeParse(w) {
    w.__ERR_TEST_DB__ = {version: 'v1.1 (python bridge)', init: async () => {}, register: (name, text) => call({op: 'register', name, text}),
      query: sql => call({op: 'query', sql})};
    w.fetch = async f => {
      const p = path.join(ROOT, String(f).replace(/^https?:\/\/[^/]+\/eval-review-room\//, ''));
      if (!fs.existsSync(p)) return {ok: false, text: async () => ''};
      return {ok: true, text: async () => fs.readFileSync(p, 'utf8')};
    };
    w.console.error = (...a) => errors.push(a.map(String).join(' '));
  }});
const w = dom.window, $ = s => w.document.querySelector(s), $$ = s => [...w.document.querySelectorAll(s)];
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function until(f, ms = 60000) { const t = Date.now(); while (!f()) { if (Date.now() - t > ms) throw new Error('timeout'); await sleep(50); } }
let ok = 0, bad = 0;
const check = (name, cond, detail = '') => { cond ? ok++ : bad++; console.log(`${cond ? 'pass' : 'FAIL'}  ${name}${detail ? '  (' + detail + ')' : ''}`); };
async function settle() { const n = w.__ERR_DONE__ || 0; await until(() => (w.__ERR_DONE__ || 0) > n); await sleep(30); }
const gateFails = g => [...$$('#gateTable tr')].some(r => r.cells[0].textContent.startsWith(g) && r.textContent.includes('Fail'));
const slide = async (id, v) => { const s = $('#' + id); s.value = String(v); s.dispatchEvent(new w.Event('input')); await settle(); };
(async () => {
  try {
    await until(() => w.__ERR_READY__ || $('#answer .err'));
    check('page loads with no error', !$('#answer .err') && !errors.length, errors.join(' | ') || $('#answer').textContent);
    check("opens on candidate B: Don't ship", /^Don't ship B\./.test($('#answer').textContent), $('#answer').textContent);
    check('10 gates shown', $$('#gateTable tr').length === 11);
    check('B fails hard gates G1, G2, G3', ['G1', 'G2', 'G3'].every(gateFails));
    check('scorecard lists 4 versions', $$('#scoreTable tr').length === 5);
    check('badge counts data', /60<\/b> golden questions/.test($('#badge').innerHTML), $('#badge').textContent);
    check('disagreements listed', $$('#disTable [data-q]').length > 5, String($$('#disTable [data-q]').length));
    check('monthly bars for 4 versions', $$('#monthBars .bar').length === 4);
    check('category table filled', $$('#catTable tr').length === 14);
    // v2: the room's own success metrics and the release-by-release replay
    const mtext = id => $$('#metricTable tr').find(r => r.cells[0].textContent.includes(id));
    check('success metrics: 8 rows', $$('#metricTable tr').length === 9, String($$('#metricTable tr').length));
    check('main metric M1 not met: 3.13 h to 2.07 h against 1.57 h', /3\.13 h/.test(mtext('M1').textContent) && /2\.07 h/.test(mtext('M1').textContent)
          && /1\.57 h/.test(mtext('M1').textContent) && /Not met/.test(mtext('M1').textContent), mtext('M1').textContent.replace(/\s+/g, ' '));
    check('S1 kappa on newest release met: 0.11 to 0.65', /0\.11/.test(mtext('S1').textContent) && /0\.65/.test(mtext('S1').textContent) && /Met/.test(mtext('S1').textContent));
    check('every guardrail holds', ['G1', 'G2', 'G3', 'G4'].every(g => /Met$/.test(mtext(g).cells[4].textContent)));
    check('metric summary says 6 of 8', /meets 6 of 8/.test($('#metricNote').textContent), $('#metricNote').textContent);
    const rel = v => $$('#releaseTable tr').find(r => r.cells[0].textContent.startsWith(v));
    check('replay: 3 candidate releases', $$('#releaseTable tr').length === 4);
    check('replay: v1 judge alone gets B3 wrong, v2 gets it right', /✗/.test(rel('B3').cells[3].textContent) && !/✗/.test(rel('B3').cells[4].textContent)
          && !/✗/.test(rel('B3').cells[5].textContent), rel('B3').textContent.replace(/\s+/g, ' '));
    check('replay: B3 reviews 47 to 31', /47 → 31/.test(rel('B3').cells[6].textContent));
    check('per-category table marks earned spot checks', $$('#walkTable .good').length > 0 && /always/.test($('#walkTable').textContent));
    await slide('spot_share', 1);
    check('spot share 100% means no hours saved', /3\.13 h/.test(mtext('M1').cells[2].textContent), mtext('M1').cells[2].textContent);
    await slide('spot_share', 0);
    check('spot share 0% still reviews one per trusted category and all hard questions', /1\.87 h/.test(mtext('M1').cells[2].textContent), mtext('M1').cells[2].textContent);
    await slide('spot_share', 0.25); await slide('trust_min_agree', 0.5);
    check('looser trust bar lets more categories in', Number(rel('B3').cells[6].textContent.split('→')[1]) < 31, rel('B3').cells[6].textContent);
    $('#reset').click(); await settle();
    check('v2 column in disagreements', /agrees with people/.test($('#disTable').textContent));
    $('[data-cand="B2"]').click(); await settle();
    check("B2: Don't ship, fails 2", /^Don't ship B2\. It fails 2 of 10/.test($('#answer').textContent), $('#answer').textContent);
    check('B2 fails monthly cost', gateFails('G10'));
    check('B2 story button pressed', $('[data-cand="B2"]').getAttribute('aria-pressed') === 'true');
    const before = $('#monthBars').textContent;
    await slide('minutes_per_handoff', 1); await slide('agent_hourly', 15);
    check('cheaper hand-offs lower the monthly bars', $('#monthBars').textContent !== before && /1 minute per/.test($('#monthLead').textContent));
    check('B2 still costs more than live (live hand-offs get cheaper too)', gateFails('G10'));
    $('#reset').click(); await settle();
    $('[data-cand="B3"]').click(); await settle();
    check('B3: Ship, and judge alone would have blocked', /^Ship B3\. It passes all 10 gates against live A\. Trusting the AI judge alone would have blocked it\./.test($('#answer').textContent), $('#answer').textContent);
    check('candidate select follows story', $('#candidate').value === 'B3');
    await slide('max_p95_ms', 1500);
    check('tighter time limit blocks B3', /^Don't ship B3/.test($('#answer').textContent) && gateFails('G8'));
    check('output label updates', $('#o_max_p95_ms').textContent === '1.50 s', $('#o_max_p95_ms').textContent);
    await slide('min_kappa', 0.1);
    check('lower kappa bar trusts the judge', /could stand in for people/.test($('#trustLead').textContent), $('#trustLead').textContent);
    $('#baseline').value = 'B'; $('#baseline').dispatchEvent(new w.Event('change')); await settle();
    check('baseline can change', /against live B|Don't ship B3/.test($('#answer').textContent), $('#answer').textContent);
    $('#reset').click(); await settle();
    check('reset goes back to A vs B', $('#candidate').value === 'B' && $('#baseline').value === 'A' && /^Don't ship B\./.test($('#answer').textContent));
    $('#disTable [data-q]').click(); await sleep(500);
    check('disagreement shows both answers', $$('#disView .ans').length === 2, $('#disView').textContent.slice(0, 120));
    $('#memoBox').open = true; $('#memoBox').dispatchEvent(new w.Event('toggle')); await sleep(200);
    check('memo built', /Ship decision: B vs live A/.test($('#memo').textContent) && /Call: Don't ship/.test($('#memo').textContent), $('#memo').textContent.slice(0, 100));
    $('#runEvals').click(); await settle();
    const rows = $$('#evalTable tr').slice(1);
    const fails = rows.filter(r => r.cells[3].textContent === 'Fail').map(r => r.cells[0].textContent);
    check('every eval passes in the page', rows.length >= 20 && !fails.length, `${rows.length} rows, failed: ${fails.join(',')}`);
    check('settings restored after what-ifs', $('#candidate').value === 'B' && /^Don't ship B\./.test($('#answer').textContent));
    check('query log shown', Number($('#qcount').textContent) > 10);
    check('no console errors', !errors.length, errors.join(' | '));
    if (process.env.DUMP) for (const id of ['#metricTable', '#metricNote', '#releaseTable', '#walkTable', '#trustStats']) console.log('\n--- ' + id + '\n' + ($$(id + ' tr').length ? $$(id + ' tr').map(r => [...r.cells].map(c => c.textContent.replace(/\s+/g, ' ').trim()).join(' | ')).join('\n') : $(id).textContent.replace(/\s+/g, ' ')));
  } catch (e) { bad++; console.log('FAIL  harness: ' + e.message + ' | ' + errors.join(' | ')); }
  console.log(`\n${ok} of ${ok + bad} page checks pass`);
  py.kill(); process.exit(bad ? 1 : 0);
})();
