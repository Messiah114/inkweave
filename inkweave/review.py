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
<title>Inkweave · 字样校对</title>
<style>
body{background:#f6f5ee;color:#173830;font:15px system-ui;margin:0 auto;padding:2vw;max-width:1180px}
nav{display:flex;align-items:center;gap:10px;flex-wrap:wrap;position:sticky;top:0;background:#f6f5ee;padding:12px 0}
button,input{font:inherit;border:1px solid #aac4b8;padding:7px;border-radius:5px}
button{background:#165844;color:white;cursor:pointer}input{accent-color:#165844}
main{display:grid;grid-template-columns:repeat(auto-fill,minmax(144px,1fr));gap:10px}
article{padding:10px;background:white;border:1px solid #e0e2db;border-radius:10px;text-align:center}
article:has(:invalid){border-color:red}article:has(:not(:checked)[type=checkbox]){opacity:.45}
img{width:100%;height:78px;object-fit:contain;display:block;margin:12px 0}
article input[type=text]{width:2em;text-align:center;font-size:19px}
small{color:#9e400d;margin-left:5px}label{cursor:pointer;font-size:13px}
</style>
<h1>Inkweave · 字样校对</h1>
<p>取消勾选误切的样本，或直接改正下方的单字。橙色提示可能截断或混入邻字。所有字样都需目视检查。</p>
<p>筛选只影响显示。下载包含全部勾选项。刷新会丢失修改，请先下载。</p>
<nav><input type="search" placeholder="按字符筛选" aria-label="按字符筛选">
<label><input id="flag" type="checkbox">只看需检查</label>
<button id="clear">取消当前筛选项</button><button id="all">勾选当前筛选项</button>
<button id="save">下载字库 ZIP</button><output></output></nav>"""


FOOTER = """</main><script>
const items = Array.from(document.querySelectorAll('article'), card => ({
  card, check:card.querySelector('input'), text:card.querySelector('input[type=text]')
}));
const query = document.querySelector('input[type=search]');
const flag = document.getElementById('flag');
function refresh() {
  for (const {card,text} of items) {
    card.hidden = (flag.checked && !card.dataset.flag) ||
      (query.value !== '' && !query.value.includes(text.value));
  }
  document.querySelector('output').textContent =
    '已选 ' + items.filter(i => i.check.checked).length + ' / ' + items.length;
}
query.oninput = flag.onchange = refresh;
for (const i of items) i.check.onchange = refresh;
for (const id of ['clear','all']) document.getElementById(id).onclick = () => {
  for (const i of items) if (!i.card.hidden) i.check.checked = id === 'all';
  refresh();
};
refresh();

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
      query.value = ''; flag.checked = false; refresh(); text.focus();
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
