"""Self-contained, offline contact sheet with a client-side ZIP export."""

from base64 import b64encode
from html import escape


def write_review(path, cards, missing):
    with path.open("w", encoding="utf-8") as out:
        out.write(HEADER)
        if missing:
            out.write(f"<p>未提取到 · {escape(missing)}</p>")
        out.write("<main>")
        for sample, image in cards:
            src = b64encode(image.read_bytes()).decode("ascii")
            char = escape(sample.char, quote=True)
            flag = "需检查" if sample.clipped else ""
            out.write(f'<article data-flag="{flag}"><label><input type="checkbox" checked>'
                      f'文档 {sample.source} · 页 {sample.page}</label>'
                      f'<img loading="lazy" alt="" src="data:image/png;base64,{src}">'
                      f'<input type="text" aria-label="字符" value="{char}">'
                      f'<small>{flag}</small></article>')
        out.write(FOOTER)


HEADER = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Inkweave · 校对台</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f6f6f3;color:#202823;font:14px system-ui,"Microsoft YaHei",sans-serif;--green:#116653;--line:#dddfda}
button,input,select{font:inherit;color:inherit;border:1px solid var(--line);background:white;border-radius:8px;padding:9px 13px;min-width:0}
button,select{cursor:pointer}button:hover{border-color:#77a397;background:#f2f9f5}button:disabled{opacity:.4;cursor:default}
header,.flex,footer{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header{background:white;padding:15px 3%;border-bottom:1px solid var(--line)}
.logo{font:bold 25px Georgia;letter-spacing:-1px;color:#124d40;display:flex;align-items:center;gap:9px}
.push{margin-left:auto}small,.muted,output{color:#647069;font-size:13px}
.primary,.primary:hover{background:var(--green);color:white;border-color:transparent;font-weight:600}
section{display:grid;grid-template-columns:245px minmax(0,1fr);max-width:1540px;margin:auto}
aside{padding:24px 18px;background:#fff;border-right:1px solid var(--line);height:calc(100dvh - 72px);display:flex;flex-direction:column;gap:13px}
#list{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;overflow:auto;padding:2px 5px 8px 0;align-content:start}
#list button{padding:7px 0 10px;font-size:18px;position:relative;border-color:transparent;background:#f6f6f3}
#list button.kept:after{content:"";position:absolute;bottom:4px;left:45%;width:6px;height:3px;background:#418472;border-radius:5px}
#list button.active{background:#155e50;color:white}#list button.active:after{background:white}#list button:hover{border-color:#318677}
main{display:none}section>div{padding:clamp(18px,3.5vw,56px);min-width:0}
h1{font-size:25px;margin:0}p{line-height:1.7}
#cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,172px),1fr));gap:16px;margin:26px 0}
.tile{background:white;border:1px solid var(--line);border-radius:15px;padding:13px;min-width:0;box-shadow:0 3px 8px #252c2210}
.tile.on{border-color:#529783;box-shadow:0 0 0 1px #529783}
.paper{cursor:pointer}.ref .paper{cursor:default}.ref>small:first-child{display:flex;align-items:center;height:37px}.paper{width:100%}.tag{position:absolute;right:4px;top:4px;z-index:2;font-size:12px;color:#975519;background:#fff3dc;padding:3px 7px;border-radius:5px}
.paper{position:relative;display:grid;place-items:center;background:#faf9f3;border-radius:8px;margin:14px 0;aspect-ratio:1;height:auto;max-height:270px;overflow:hidden}
.paper:before,.paper:after{content:"";position:absolute;width:100%;border-top:1px dashed #dfded4}
.paper:after{transform:rotate(90deg)}.paper img{position:absolute;max-height:76%;max-width:76%;z-index:1;width:77%;height:77%;object-fit:contain}
.tile button{width:100%;font-weight:600}.on button{background:#e2f3ec;color:#11624e;border-color:transparent}
.tile input{width:48px;text-align:center;padding:5px;font-size:18px}
.ref{background:#edece6;border-color:transparent;box-shadow:none}.ref .paper{background:transparent;color:#45483f}
.ref strong{font:clamp(65px,8vw,128px) SimSun,serif;z-index:1}
footer{border-top:1px solid var(--line);padding-top:18px}
#strip{display:flex;gap:12px;flex-wrap:wrap;align-items:center;padding:16px 0}
#strip img{height:38px;width:38px;object-fit:contain}
@media(max-width:840px){section{display:block}aside{height:auto;padding:12px 18px;display:grid;grid-template-columns:1fr 1fr;gap:8px;border-bottom:1px solid var(--line)}
#list{display:flex;grid-column:1/-1}#list button{flex:0 0 42px}
aside b,aside small,header .muted{display:none}#cards{grid-template-columns:1fr 1fr;gap:10px;margin:14px 0}.tile{padding:9px}.tile .flex{gap:4px}.tile input{width:36px}.tile small{font-size:11px}header{gap:7px}.logo{font-size:20px}
footer .muted{width:100%;order:2}#strip{gap:6px}}
</style>
<header><div class="logo"><svg width="29" height="29" viewBox="0 0 32 32"><rect width="32" height="32" rx="9" fill="#155e50"/><path d="M6 21Q17 3 12 18T21 13T24 21" fill="none" stroke="white" stroke-width="2.4" stroke-linecap="round"/></svg>Inkweave</div>
<span class="muted">字样校对</span><output class="push"></output><button id="save" class="primary">导出 ZIP ↓</button></header>
<section><aside><b>字符索引</b><input type="search" placeholder="搜索汉字、数字或字母" aria-label="搜索字符">
<select id="filter" aria-label="筛选字组"><option>全部字符</option><option>有风险提示</option><option>已收录</option><option>未收录</option></select>
<small id="total"></small><div id="list"></div></aside>
<div><div class="flex"><h1 id="title"></h1><small id="pos"></small><button class="push" id="undo">↶ 撤销</button></div>
<p class="muted">点击手写样本切换收录。识别错了，可在样本上方改字。橙色提示表示可能切到邻字。</p>
<div id="cards"></div>
<footer><span class="muted" id="status">← → 切换字符　数字键 1–9 选取样本</span>
<button class="push" id="prev">← 上一个</button><button id="next" class="primary">下一个 →</button></footer>
<p class="muted" id="hint"></p><b>已收录预览</b><div id="strip"></div>
<p class="muted">导出包含全部收录的样本。筛选按原始识别字符分组，修改后的标签用于导出。</p>
<div class="flex"><button id="all">收录筛选结果</button><button id="clear">取消收录筛选结果</button></div>
</div></section>"""


FOOTER = """</main><script>

const $ = id => document.getElementById(id);
const query = document.querySelector('input[type=search]');
const items = Array.from(document.querySelectorAll('article'), card => ({
  card, check:card.querySelector('input'), text:card.querySelector('input[type=text]'),
  char:card.querySelector('input[type=text]').value, src:card.querySelector('img').src
}));
const groups = new Map();
for (const i of items) {
  if (!groups.has(i.char)) groups.set(i.char, []);
  groups.get(i.char).push(i);
}
const selected = i => i.check.checked;
const labels = [...groups.keys()].sort(new Intl.Collator('zh-CN').compare);
const edits = [];
let visible = [], current = labels.find(c => /[一-鿿]/.test(c) && groups.get(c).filter(selected).length >= 3)
  || labels.find(c => groups.get(c).some(selected));
let hash = 2166136261;
for (const c of document.querySelector('main').innerHTML)
  hash = Math.imul(hash ^ c.codePointAt(0), 16777619);
const key = 'inkweave-v2-' + hash;
const valid = s => typeof s === 'string' && [...s.trim()].length === 1;
const snapshot = () => items.map(i => [selected(i), i.text.value]);
function restore(rows) {
  if (!Array.isArray(rows) || rows.length !== items.length ||
      !rows.every(r => Array.isArray(r) && typeof r[0] === 'boolean' && valid(r[1]))) return;
  items.forEach((i,n) => [i.check.checked, i.text.value] = rows[n]);
}
try { restore(JSON.parse(localStorage.getItem(key))); } catch {}
function persist() {
  try {
    localStorage.setItem(key, JSON.stringify(snapshot()));
    $('hint').textContent = '进度已保存在此浏览器 · 换设备前请导出';
  } catch {
    $('hint').textContent = '浏览器禁止本地保存，关闭或刷新前请导出 ZIP。';
  }
}
function change(fn) {
  edits.push([snapshot(),current]);
  if (edits.length > 100) edits.shift();
  fn();
  persist();
  refresh();
}
function el(parent,tag,value='',cls='') {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = value;
  parent.append(node);
  return node;
}
function matches(i) {
  return [true, !!i.card.dataset.flag, selected(i), !selected(i)][$('filter').selectedIndex];
}
function toggle(i) { change(() => i.check.checked = !selected(i)); }
function renderCard(i,n) {
  const tile = el($('cards'),'div','','tile' + (selected(i) ? ' on' : ''));
  const top = el(tile,'div','','flex');
  el(top,'small',i.card.querySelector('label').textContent);
  const input = el(top,'input','','push');
  input.value = i.text.value;
  input.setAttribute('aria-label','样本 '+(n+1)+' 的导出字符');
  input.onkeydown = e => {
    if (e.isComposing) return;
    if (e.key === 'Escape') input.value = i.text.value;
    if (['Escape','Enter'].includes(e.key)) input.blur();
  };
  input.onchange = () => {
    const v = input.value.trim();
    if (!valid(v)) {
      input.value = i.text.value;
      return alert('请输入一个字符，已恢复原值。');
    }
    input.value = v;
    if (v === i.text.value) return;
    edits.push([snapshot(),current]);
    if (edits.length > 100) edits.shift();
    i.text.value = v;
    $('undo').disabled = false;
    persist();
  };
  const paper = el(tile,'div','','paper');
  const img = el(paper,'img');
  img.src = i.src;
  img.alt = current+' 的样本 '+(n+1);
  paper.onclick = () => toggle(i);
  if (i.card.dataset.flag) el(paper,'span','需检查','tag');
  const btn = el(tile,'button',(selected(i) ? '✓ 已收录' : '＋ 收录')+'　'+(n+1));
  btn.setAttribute('aria-pressed',selected(i));
  btn.onclick = paper.onclick;
}
function refresh() {
  const prev = visible.indexOf(current);
  const q = query.value.trim();
  visible = labels.filter(c => (!q || q.includes(c)) && groups.get(c).some(matches));
  if (!visible.includes(current)) current = visible[Math.max(0,Math.min(prev,visible.length-1))];
  const pos = visible.indexOf(current);
  const kept = items.filter(selected);
  document.querySelector('output').textContent = '已收录 '+kept.length+' / '+items.length;
  $('total').textContent = visible.length+' 个字符 · 绿点表示已有收录';
  $('list').replaceChildren();
  for (const c of visible) {
    const b = el($('list'),'button',c,groups.get(c).some(selected) ? 'kept' : '');
    b.onclick = () => { current = c; refresh(); };
    if (c === current) b.classList.add('active');
  }
  const list = $('list'), active = list.querySelector('.active');
  if (active) {
    const r = active.getBoundingClientRect(), p = list.getBoundingClientRect();
    list.scrollTop += Math.min(0,r.top-p.top)+Math.max(0,r.bottom-p.bottom);
    list.scrollLeft += Math.min(0,r.left-p.left)+Math.max(0,r.right-p.right);
  }
  $('title').textContent = current ? '校对「'+current+'」' : '没有匹配的字符';
  $('pos').textContent = (pos+1)+' / '+visible.length;
  $('prev').disabled = pos <= 0;
  $('next').disabled = pos >= visible.length-1;
  $('undo').disabled = !edits.length;
  $('cards').replaceChildren();
  if (current) {
    const ref = el($('cards'),'div','','tile ref');
    el(ref,'small','印刷参考');
    el(el(ref,'div','','paper'),'strong',current);
    el(ref,'small','U+'+current.codePointAt(0).toString(16).toUpperCase().padStart(4,'0'));
    groups.get(current).forEach(renderCard);
  } else {
    el($('cards'),'button','清空筛选').onclick = resetFilters;
  }
  $('strip').replaceChildren();
  const preview = [...new Set([current,...visible,...labels])].filter(c => groups.get(c)?.some(selected));
  for (const c of preview.slice(0,14)) {
    const i = groups.get(c).find(selected);
    const img = el($('strip'),'img');
    img.src = i.src;
    img.alt = i.text.value;
  }
  if (!kept.length) $('strip').textContent = '还没有收录样本';
  $('save').disabled = !kept.length;
}
function resetFilters() { query.value = ''; $('filter').selectedIndex = 0; refresh(); }
query.oninput = $('filter').onchange = refresh;
$('undo').onclick = () => {
  if (!edits.length) return;
  const [rows,c] = edits.pop();
  restore(rows);
  current = c;
  persist();
  if (!groups.get(c).some(matches) || (query.value && !query.value.includes(c))) resetFilters();
  else refresh();
};
for (const id of ['clear','all']) $(id).onclick = () => {
  const keep = id === 'all';
  const batch = visible.flatMap(c => groups.get(c)).filter(i => matches(i) && selected(i) !== keep);
  if (!batch.length) return alert('没有需要更改的样本');
  if (confirm('确定'+(keep?'收录':'取消收录')+batch.length+' 个样本？'))
    change(() => batch.forEach(i => i.check.checked = keep));
};
function step(d) {
  const c = visible[visible.indexOf(current)+d];
  if (c) { current = c; refresh(); }
}
$('prev').onclick = () => step(-1);
$('next').onclick = () => step(1);
document.addEventListener('keydown',e => {
  if (e.isComposing || e.target.matches('input,select') || e.altKey) return;
  if (e.ctrlKey || e.metaKey) {
    if (e.key === 'z') { e.preventDefault(); $('undo').click(); }
    return;
  }
  if (e.key === 'ArrowRight') step(1);
  if (e.key === 'ArrowLeft') step(-1);
  const i = groups.get(current)?.[Number(e.key)-1];
  if (i && !e.repeat) toggle(i);
});
refresh();
persist();

// ZIP store mode, ASCII names derived only from Unicode code points.
function archive(files) {
  const chunks = [], directory = [];
  let size = 0, indexSize = 0;
  function le(n, count) {
    return Array.from({length:count}, (_, i) => (n >>> (8*i)) & 255);
  }
  if (files.length > 65535) throw Error('请分批导出');
  for (const {name,data} of files) {
    let crc = -1;
    for (const byte of data) {
      crc ^= byte;
      for (let i=0;i<8;i++) crc = (crc>>>1) ^ ((crc&1) ? 0xedb88320 : 0);
    }
    const filename = new TextEncoder().encode(name);
    const common = [20,0,0,0,0,0,0,0,33,0,...le(~crc,4),
      ...le(data.length,4),...le(data.length,4),...le(filename.length,2),0,0];
    const local = Uint8Array.from([80,75,3,4,...common,...filename]);
    const central = Uint8Array.from([80,75,1,2,20,0,...common,
      0,0,0,0,0,0,0,0,0,0,...le(size,4),...filename]);
    chunks.push(local,data);
    directory.push(central);
    size += local.length + data.length;
    indexSize += central.length;
  }
  if (size+indexSize > 0xffffffff) throw Error('请分批导出');
  const end = Uint8Array.from([80,75,5,6,0,0,0,0,...le(files.length,2),
    ...le(files.length,2),...le(indexSize,4),...le(size,4),0,0]);
  return new Blob([...chunks,...directory,end],{type:'application/zip'});
}
document.getElementById('save').onclick = () => {
  const counts = new Map(), files = [];
  for (const {card,check,text} of items) {
    if (!check.checked) continue;
    const char = text.value.trim();
    if (Array.from(char).length !== 1) {
      current = items.find(i => i.card === card).char; resetFilters();
      return alert('每份字样必须对应一个字符');
    }
    const n = (counts.get(char) || 0) + 1;
    counts.set(char,n);
    const code = char.codePointAt(0).toString(16).toUpperCase().padStart(4,'0');
    const data = atob(card.querySelector('img').src.split(',')[1]);
    files.push({name:'U+'+code+'-'+String(n).padStart(2,'0')+'.png',
                data:Uint8Array.from(data,c=>c.charCodeAt(0))});
  }
  if (!files.length) return alert('请至少选一个字样');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(archive(files));
  a.download = 'glyphs.zip'; a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),30000);
};
</script></html>"""
