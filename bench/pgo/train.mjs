// Runs an instrumented build over public, generated pages. See README.md. No recordings, no live addresses.
//   LLVM_PROFILE_FILE=DIR/%4m.profraw node bench/pgo/train.mjs INSTRUMENTED [--jobs 7]
import { execFile, spawn } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { generate } from '../../tests/corpus/generate.mjs';
import { serve } from '../../tests/lab/server.mjs';

const REPO = path.resolve(import.meta.dirname, '../..'), JS = path.join(REPO, 'bench/js');
const read = (f) => fs.readFileSync(path.join(JS, f), 'utf8');
const defJobs = typeof os.availableParallelism === 'function' ? os.availableParallelism() : os.cpus().length;
const [bin] = process.argv.slice(2), at = process.argv.indexOf('--jobs'), jobs = at > 0 ? +process.argv[at + 1] : Math.max(1, defJobs);
if (!bin) throw Error('expected an instrumented executable');

async function ensureFixtures() {
  const lockPath = path.join(JS, 'fixtures.lock');
  if (!fs.existsSync(lockPath)) return;
  const dir = path.join(JS, 'fixtures');
  fs.mkdirSync(dir, { recursive: true });
  const lines = fs.readFileSync(lockPath, 'utf8').trim().split(/\r?\n/).filter(Boolean);
  await Promise.all(lines.map(async (line) => {
    const [name, url, sha] = line.trim().split(/\s+/);
    const dest = path.join(dir, `${name}.js`);
    if (fs.existsSync(dest)) {
      const digest = crypto.createHash('sha256').update(fs.readFileSync(dest)).digest('hex');
      if (digest === sha) return;
    }
    const res = await fetch(url, { signal: AbortSignal.timeout(30000) });
    if (!res.ok) throw Error(`fixture download failed (${name}): HTTP ${res.status}`);
    const buf = Buffer.from(await res.arrayBuffer());
    const digest = crypto.createHash('sha256').update(buf).digest('hex');
    if (digest !== sha) throw Error(`fixture sha256 mismatch for ${name}: expected ${sha}, got ${digest}`);
    const tmp = `${dest}.tmp.${process.pid}`;
    fs.writeFileSync(tmp, buf);
    fs.renameSync(tmp, dest);
  }));
}
await ensureFixtures();

// A stylesheet with the mix large sites ship: utility classes, components, states, media queries, custom properties.
function sheet(n) {
  const out = [':root{--gap:8px;--ink:#223;--card:#fff;--line:rgba(0,0,0,.12)}*,*::before,*::after{box-sizing:border-box}body{margin:0;font:16px/1.5 sans-serif;color:var(--ink)}'];
  const props = ['margin-top', 'padding', 'gap', 'font-size', 'border-radius', 'width', 'line-height', 'letter-spacing'];
  for (let i = 0; i < n; i++) {
    const v = i % 40, p = props[i % props.length];
    switch (i % 10) {
      case 0: case 1: case 2: case 3: out.push(`.u-${i}{${p}:${v / 4}rem}`); break;
      case 4: out.push(`.card-${i}>.title:not(:last-child),.card-${i} .title a:hover{color:hsl(${i % 360} 50% 40%);font-weight:600}`); break;
      case 5: out.push(`.nav-${i} li:nth-child(2n+1) a[href^="/p"]{display:flex;gap:var(--gap);border:1px solid var(--line)}`); break;
      case 6: out.push(`@media (min-width:${400 + (i % 6) * 200}px){.md-${i}{display:grid;grid-template-columns:repeat(${2 + i % 4},1fr);${p}:${v}px}}`); break;
      case 7: out.push(`.btn-${i}::before{content:"";position:absolute;inset:0;background:linear-gradient(90deg,#fff${i % 10},transparent)}`); break;
      case 8: out.push(`[data-state="s${i}"] .item.active~.item,[data-kind=k${i}]{transition:opacity .2s ease,transform .3s;opacity:.${1 + i % 9}}`); break;
      default: out.push(`.list-${i} .row:first-child,.is-open .panel-${i}{box-shadow:0 1px ${v}px var(--line);background:var(--card)}`);
    }
  }
  return out.join('\n');
}
// What page scripts do beside the framework: state, markup, observers, timers, forced reads, storage, text work.
const APP = `
class Store{constructor(){this.items=new Map();this.subs=new Set()}on(f){this.subs.add(f);return()=>this.subs.delete(f)}set(k,v){this.items.set(k,{...this.items.get(k),...v,at:Date.now()});for(const f of this.subs)f(k,this.items.get(k))}get(k){return this.items.get(k)}}
const store=new Store(),log=[],esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
function merge(a,...r){for(const o of r)for(const k in o)if(Object.prototype.hasOwnProperty.call(o,k))a[k]=o[k]&&typeof o[k]==='object'&&!Array.isArray(o[k])?merge(a[k]||{},o[k]):o[k];return a}
function card(i){const c=merge({},{id:i,tags:['a'+i%7,'b'+i%5],price:{value:i*1.25,unit:'EUR'}},{title:'Item '+i});
 return \`<article class="card card-\${i*10+4} u-\${i} u-\${i+20} md-\${i*10+6}" data-kind="k\${i*10+8}" data-id="\${c.id}"><h3 class="title"><a href="/p/\${i}">\${esc(c.title)}</a></h3><p class="u-\${i%40}">\${c.tags.map(esc).join(', ')} <b>\${c.price.value.toFixed(2)}</b></p><button class="btn btn-\${i*10+7}" type="button">Add</button></article>\`}
const host=document.createElement('main');host.className='is-open';document.body.appendChild(host);
host.innerHTML=Array.from({length:120},(_,i)=>card(i)).join('');
const seen=new WeakMap();
new MutationObserver(l=>{for(const m of l)for(const n of m.addedNodes)seen.set(n,(seen.get(n)||0)+1)}).observe(host,{childList:true,subtree:true,attributes:true});
host.addEventListener('click',e=>{const b=e.target.closest('.card');if(b){b.classList.toggle('active');store.set(b.dataset.id,{open:b.classList.contains('active')})}});
store.on((k,v)=>log.push(k+':'+JSON.stringify(v)));
const cards=[...document.querySelectorAll('.card')];
cards.forEach((c,i)=>{if(i%6===0)c.querySelector('button').dispatchEvent(new MouseEvent('click',{bubbles:true}))});
for(let i=0;i<cards.length;i+=8){const r=cards[i].getBoundingClientRect(),s=getComputedStyle(cards[i]);cards[i].style.setProperty('--h',Math.round(r.height)+'px');if(s.display==='none'||cards[i].offsetWidth<0)throw Error('hidden');cards[i].setAttribute('aria-label',cards[i].textContent.trim().slice(0,20))}
let n=0;function tick(t){host.style.transform='translateY('+(n%3)+'px)';for(const c of cards.slice(n*4,n*4+4)){c.classList.toggle('list-'+(n*10+9));c.firstChild.firstChild.textContent+=n}if(++n<20)requestAnimationFrame(tick)}
requestAnimationFrame(tick);
(async()=>{for(let i=0;i<30;i++){await null;await new Promise(r=>setTimeout(r,i%3));store.set('job'+i%5,JSON.parse(JSON.stringify({i,list:cards.slice(0,9).map((c,j)=>({j,id:c.dataset.id}))})))}const words=document.body.innerText.toLowerCase().split(/\\W+/).filter(Boolean),count=words.reduce((m,w)=>(m[w]=(m[w]||0)+1,m),{});document.title=Object.entries(count).sort((a,b)=>b[1]-a[1]||(a[0]<b[0]?-1:1)).slice(0,5).map(x=>x.join('=')).join(' ')})();`;
const LIST = `var root=document.getElementById('root');function list(h){var rows=[];for(var i=0;i<100;i++)rows.push(h('li',{key:i,className:'row u-'+i,'data-i':i},'row '+i));return h('ul',null,rows)}
function checkList(){if(root.firstChild.childNodes.length!==100)throw Error('short list')}\n`;

const files = new Map([['/app.css', ['text/css', sheet(3000)]], ['/app.js', ['text/javascript', APP]]]);
for (const lib of ['react', 'react-dom', 'vue', 'jquery', 'lodash']) files.set(`/${lib}.js`, ['text/javascript', read(`fixtures/${lib}.js`)]);
const page = (scripts, extra = '') => ['text/html; charset=utf-8', `<!doctype html><meta charset=utf-8><title>Training</title><link rel=stylesheet href=/app.css><body class="u-3 nav-15"><div id=root></div>${scripts.map((s) => `<script src="${s}"></script>`).join('')}${extra}`];
for (const lib of ['react', 'vue', 'jquery', 'lodash']) {
  files.set(`/mount-${lib}.js`, ['text/javascript', LIST + read(`render/${lib}.js`)]);
  files.set(`/${lib}.html`, page([`/${lib}.js`, ...(lib === 'react' ? ['/react-dom.js'] : []), `/mount-${lib}.js`, '/app.js']));
}
files.set('/rows.html', ['text/html; charset=utf-8', fs.readFileSync(path.join(REPO, 'tests/bench/rows.html'), 'utf8')]);
const octane = 'function BenchmarkSuite(){}function Benchmark(){}function alert(m){throw Error(m)}\n';
files.set('/kernels.html', page([], fs.readdirSync(path.join(JS, 'kernels')).map((f) => `<script>(0,eval)(${JSON.stringify(read('kernels/' + f)).replaceAll('</', '<\\/')})</script>`).join('')
  + `<script>${octane}${read('fixtures/richards.js')};runRichards()</script><script>${octane}${read('fixtures/deltablue.js')};deltaBlue()</script>`));
const mcpItems = Array.from({ length: 500 }, (_, i) =>
  `<div class="item" data-i="${i}"><a href="#i${i}">Item ${i}</a><button id="b${i}" type="button" onclick="this.dataset.c=(+this.dataset.c||0)+1;document.getElementById('out').textContent='clicked-'+${i}">Act ${i}</button></div>`
).join('');
files.set('/mcp-train.html', ['text/html; charset=utf-8',
  `<!doctype html><meta charset=utf-8><title>MCP Train</title><link rel=stylesheet href=/app.css><body><form><input id="q" type="text" placeholder="Query"><button id="go" type="button" onclick="document.getElementById('out').textContent=document.getElementById('q').value">Go</button></form><div id="out">init</div><div id="grid">${mcpItems}</div></body>`]);

const own = http.createServer((q, r) => { const f = files.get(q.url); r.writeHead(f ? 200 : 404, { 'content-type': f ? f[0] : 'text/plain' }); r.end(f ? f[1] : ''); });
await new Promise((ok) => own.listen(0, '127.0.0.1', ok));

const site = await serve(), base = `http://127.0.0.1:${own.address().port}`;
const work = [];
for (const name of ['react', 'vue', 'jquery', 'lodash']) {
  for (let i = 0; i < 4; i++) work.push({ own: true, args: [`${base}/${name}.html`, '--width', String([390, 768, 1280, 1920][i])] });
}
work.push({ own: true, args: [`${base}/rows.html`] }, { own: true, args: [`${base}/kernels.html`] });
for (const p of generate().pages.filter((_, i) => i % 3 === 0)) {
  work.push({ own: false, args: [site.url(p), '--width', String(p.width), '--height', String(p.height)] });
}

let failed = 0;
async function trainRenders() {
  let next = 0;
  await Promise.all(Array.from({ length: jobs }, async () => {
    while (next < work.length) {
      const item = work[next++];
      const cmdArgs = ['render', item.args[0], '--json', '--outputs', 'screenshot,markdown,html,text', '--timeout', '20000', ...item.args.slice(1)];
      if (item.own) {
        await new Promise((ok) => execFile(bin, cmdArgs, { maxBuffer: 64 << 20 }, (e, out) => {
          const notes = e ? [e.message] : JSON.parse(out).notes || [];
          if (notes.length) { failed++; console.error(item.args[0], notes.join(' ').slice(0, 300)); }
          ok();
        }));
      } else {
        // Single-URL render runs in-process and flushes LLVM PGO counters cleanly via atexit;
        // stdio:'ignore' avoids piping/buffering ~250 MB of unused JSON+base64 PNG output in Node.
        await new Promise((ok) => {
          const child = spawn(bin, cmdArgs, { stdio: 'ignore' });
          child.once('close', () => ok());
          child.once('error', () => ok());
        });
      }
    }
  }));
}

// Also train the interactive MCP server path concurrently (goto, snapshot, delta snapshot,
// elements, find, click on a 500-item DOM, fill, screenshot, tabs) so PGO profiles geom_hit,
// control_input, cdp_capture, and tools_* hot instead of cold-size (-pgso).
async function trainMcp() {
  const proc = spawn(bin, ['mcp', '--allow-private-networks', '--window-size', '1280x800'], { stdio: ['pipe', 'pipe', 'ignore'] });
  let buf = '', seq = 1;
  const waiters = new Map();
  proc.stdout.setEncoding('utf8');
  proc.stdout.on('data', (chunk) => {
    buf += chunk;
    for (let nl = buf.indexOf('\n'); nl >= 0; nl = buf.indexOf('\n')) {
      const line = buf.slice(0, nl).trim();
      buf = buf.slice(nl + 1);
      if (!line) continue;
      try {
        const msg = JSON.parse(line);
        const w = waiters.get(msg.id);
        if (w) { waiters.delete(msg.id); w(msg); }
      } catch {}
    }
  });
  const rpc = (method, params = {}) => new Promise((res, rej) => {
    const id = seq++;
    const timer = setTimeout(() => { waiters.delete(id); rej(Error(`MCP timeout: ${method}`)); }, 15000);
    waiters.set(id, (m) => { clearTimeout(timer); res(m); });
    proc.stdin.write(JSON.stringify({ jsonrpc: '2.0', id, method, params }) + '\n');
  });
  const call = async (name, args = {}) => {
    const resp = await rpc('tools/call', { name, arguments: args });
    if (resp.error || resp.result?.isError) {
      throw Error(`MCP train call ${name} failed: ${JSON.stringify(resp).slice(0, 300)}`);
    }
    return resp;
  };
  try {
    await rpc('initialize', { protocolVersion: '2025-03-26', capabilities: {}, clientInfo: { name: 'pgo-train', version: '1.0' } });
    await rpc('tools/list', {});
    await call('goto', { url: `${base}/mcp-train.html` });
    await call('snapshot', {});
    await call('markdown', {});
    await call('elements', {});
    await call('find', { selector: '#b250' });
    for (let i = 0; i < 10; i++) await call('click', { selector: `#b${i * 40}` });
    await call('fill', { selector: '#q', value: 'hello world' });
    await call('click', { selector: '#go' });
    await call('snapshot', { delta: true });
    await call('screenshot', {});
    for (let i = 0; i < 10; i++) await call('evaluate', { expression: 'document.getElementById("out").textContent' });
    await call('tabs', { action: 'open' });
    await call('goto', { url: `${base}/react.html` });
    await call('snapshot', {});
    await call('screenshot', {});
    await call('tabs', { action: 'close' });
  } finally {
    proc.stdin.end();
    await new Promise((ok) => { proc.once('exit', ok); setTimeout(() => { proc.kill(); ok(); }, 3000); });
  }
  console.log('MCP PGO training: ok');
}

await Promise.all([trainRenders(), trainMcp()]);
console.log(`${work.length} pages, ${failed} failed`);
process.exit(failed ? 1 : 0);
