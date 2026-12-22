'use strict';

const atlas = ATLAS_PUBLIC;
const main = document.getElementById('main');
const economySelect = document.getElementById('economy-search');
const theme = document.getElementById('theme');
const format = new Intl.NumberFormat('zh-CN', {minimumFractionDigits: 1, maximumFractionDigits: 1});
const sectors = {
  agr: '第一产业 · 农林牧渔业',
  ind: '第二产业 · 工业及建筑业',
  srv: '第三产业 · 服务业',
  hospitality: '住宿和餐饮',
  mfg: '制造业',
};
const colors = ['#2c566f', '#367488', '#409493', '#66b29a', '#a0ce9f', '#d3e9a5'];
const thresholds = [10, 50, 200, 1000, 5000];
const labels = ['美国', '加拿大', '巴西', '英国', '俄罗斯', '中国', '印度', '日本', '澳大利亚', '南非'];
const marked = ['USA', 'CAN', 'BRA', 'GBR', 'RUS', 'CHN', 'IND', 'JPN', 'AUS', 'ZAF'];
const labelPoints = new Map(marked.map((iso, i) => [iso, labels[i]]));
let zoom = 1;

const esc = value => String(value).replace(/[&<>"']/g, x => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[x]);
const country = iso => atlas.names[iso]?.[0] ?? '全球';
const value = (iso, metric, period) => atlas.values[iso]?.[metric]?.[period] ?? null;
const number = n => n === null ? '资料不足' : format.format(n);
const title = node => Object.hasOwn(sectors,node) ? sectors[node] : Object.hasOwn(atlas.industries,node) ? atlas.industries[node].name : undefined;
const money = n => n === null ? '资料不足' : number(n)+' 十亿美元';
const allOptions = Object.entries(atlas.names).sort((a,b) => a[1][0].localeCompare(b[1][0], 'zh-CN'));

function state() {
  const query = new URLSearchParams(location.hash.slice(1));
  const code = query.get('axCo');
  const iso = Object.hasOwn(atlas.names, code) ? code : 'WLD';
  const candidate = query.get('axNode');
  const node = iso !== 'WLD' && title(candidate) ? candidate : 'root';
  const supplied = query.get('period');
  const year = Number(query.get('y'));
  const index = supplied === null ? (year >= 2001 && year <= 2025 ? Math.floor((year-2001)/5) : 4) : Number(supplied);
  const period = Number.isInteger(index) && index >= 0 && index < atlas.periods.length ? index : 4;
  const branch = query.get('branch');
  return {iso, node, period, branch: atlas.industries[node]?.branches.includes(branch) ? branch : ''};
}

function route(iso, node, period, branch = '') {
  const params = new URLSearchParams({p:'world', axCo:iso, axNode:node, period});
  if (branch) params.set('branch', branch);
  return '#' + params.toString();
}
function tile(text, href, note='') {
  return '<a class="public-tile" href="'+esc(href)+'"><strong>'+esc(text)+'</strong>'+(note?'<small>'+esc(note)+'</small>':'')+'</a>';
}
function sourceLink(metric) {
  const info = atlas.metrics[metric];
  return '<a href="https://data.worldbank.org/indicator/'+info.code+'">世界银行 WDI · '+info.code+'</a>';
}

economySelect.add(new Option('全球地图', 'WLD'));
for (const [iso, names] of allOptions) economySelect.add(new Option(names[0]+' · '+iso, iso));
economySelect.addEventListener('change', () => { location.hash = route(economySelect.value, 'root', state().period); });

function applyTheme(dark) {
  document.body.classList.toggle('dark', dark);
  document.documentElement.classList.toggle('dark', dark);
  theme.setAttribute('aria-pressed', String(dark));
}
try { applyTheme(localStorage.getItem('atlas-pages-theme') === 'dark'); } catch {}
theme.addEventListener('click', () => {
  const dark = !document.body.classList.contains('dark');
  applyTheme(dark);
  try { localStorage.setItem('atlas-pages-theme', dark ? 'dark' : 'light'); } catch {}
});

function periodSelect(period) {
  return '<label class="public-period">时期 <select class="ax-sel" id="period">'+atlas.periods.map((label,i) =>
    '<option value="'+i+'"'+(period === i?' selected':'')+'>'+label+'</option>').join('')+'</select></label>';
}
function periods(iso, node, period, branch) {
  return '<nav class="public-periods" aria-label="选择时期">'+atlas.periods.map((label,i) =>
    '<a class="ax-btn" href="'+esc(route(iso,node,i,branch))+'"'+(i===period?' aria-current="true"':'')+'>'+label+'</a>').join('')+'</nav>';
}
function kpi(label, text) {
  return '<div class="ax-kpi"><span>'+esc(label)+'</span><strong>'+esc(text)+'</strong></div>';
}
function geo(iso, period) {
  const [x,y] = AXMAP.positions[iso];
  const path = AXMAP.paths[iso];
  const n = value(iso,'gdp',period);
  const color = n === null ? 'url(#axMissing)' : colors[thresholds.filter(v => n >= v).length];
  const desc = country(iso)+' · '+number(n)+(n === null ? '' : ' 十亿美元');
  return '<g class="ax-geo" role="link" data-iso="'+iso+'" tabindex="'+(iso === 'CHN'?'0':'-1')+'" aria-label="'+esc(desc)+'" fill="'+color+'"><title>'+esc(desc)+'</title>'+
    (path?'<path d="'+path+'" fill-rule="evenodd"/>':'')+
    (AXMAP.areas[iso]<2?'<circle cx="'+x+'" cy="'+y+'" r="2.4"/>':'')+'</g>';
}
function globe({period}) {
  const shapes = Object.keys(AXMAP.positions).filter(iso=>Object.hasOwn(atlas.names, iso)).sort((a,b)=>AXMAP.areas[b]-AXMAP.areas[a]);
  const count = Object.keys(atlas.names).filter(iso=>value(iso,'gdp',period)!==null).length;
  const labelLayer = [...labelPoints].map(([iso,label])=>{
    const [x,y] = AXMAP.positions[iso];
    return '<text x="'+x+'" y="'+y+'">'+label+'</text>';
  }).join('');
  return '<div class="ax-titlebar"><div><h1>全球经济地图</h1>'+periodSelect(period)+'</div></div>'+
    '<section class="ax-worldcard"><div class="ax-space"><div class="ax-space-top"><div class="ax-world-stats">'+
    kpi('全球 GDP · 十亿美元',number(value('WLD','gdp',period)))+
    kpi('实际 GDP 平均年增速',number(value('WLD','growth',period))+'%')+
    kpi('有值经济体',count+' / '+Object.keys(atlas.names).length)+'</div></div>'+
    '<div class="ax-map-body"><div id="axGeoCanvas"><svg id="axMap" viewBox="0 0 1200 554" role="group" aria-label="全球经济地图。方向键切换经济体，回车进入。">'+
    '<defs><pattern id="axMissing" patternUnits="userSpaceOnUse" width="5" height="5" patternTransform="rotate(45)"><rect width="5" height="5" fill="#23374b"/><path d="M0 0v5" stroke="#73879b" stroke-width="1.45"/></pattern></defs>'+
    '<g id="axGeo"><path class="ax-gridlines" d="'+AXMAP.graticule+'"/><path d="'+(AXMAP.paths['-']??'')+'" class="ax-na" fill="#23374b"/>'+
    shapes.map(iso=>geo(iso,period)).join('')+'<g class="ax-labels" aria-hidden="true">'+labelLayer+'</g></g></svg></div>'+
    '<div class="ax-zoom"><button class="ax-btn" data-zoom="in" aria-label="放大">+</button><button class="ax-btn" data-zoom="out" aria-label="缩小">−</button><button class="ax-btn" data-zoom="reset" aria-label="还原">↺</button></div></div>'+
    '<div class="ax-space-bottom"><div class="public-map-key" aria-label="GDP 色阶">'+
    colors.map(c=>'<i style="background:'+c+'"></i>').join('')+'<span>GDP 低 → 高 · 条纹为资料不足</span></div><span class="ax-hint">选择经济体查看产业结构</span></div>'+
    '</div>'+periods('WLD','root',period)+'</section>'+
    '<p class="public-muted">'+sourceLink('gdp')+' · 五年均值，地图仅作统计定位</p>'+
    '<section class="public-card"><h2>重点经济体</h2><div class="public-grid">'+atlas.focus.map(iso=>tile(country(iso),route(iso,'root',period),iso+' · '+money(value(iso,'gdp',period)))).join('')+'</div></section>';
}

function chart(iso, metric, period) {
  const values = atlas.values[iso][metric];
  const max = Math.max(1,...values.filter(Number.isFinite).map(Math.abs));
  return '<section class="public-card"><h2>'+atlas.metrics[metric].label+'</h2><p class="public-muted">五年平均 · '+atlas.metrics[metric].unit+'</p>'+
    '<ol class="public-series">'+values.map((n,i)=>'<li'+(i===period?' aria-current="true"':'')+'><span>'+atlas.periods[i]+'</span><span class="bar-space" aria-hidden="true"><i class="bar-fill" style="width:'+Math.abs(n??0)/max*100+'%"></i></span><strong>'+number(n)+'</strong></li>').join('')+
    '</ol><p>'+sourceLink(metric)+'</p></section>';
}
function topics(iso, period, parent) {
  const manufacturing = new Set(['d06','d07','d08','d09','d10','d11','d12','d13','d14','d24']);
  const entries = Object.entries(atlas.industries).filter(([id,info])=>parent==='mfg'?manufacturing.has(id):info.parent===parent);
  return entries.map(([id,info])=>tile(info.name,route(iso,id,period),info.branches.join('、'))).join('');
}
function directory(iso, period) {
  return '<section class="public-card"><h2>细分行业目录</h2><input class="ax-sel public-search" id="industry-search" type="search" aria-label="搜索细分行业" placeholder="搜索行业或业务，如半导体、快餐">'+
    '<div class="public-directory-groups">'+Object.keys(sectors).filter(k=>k!=='mfg').map(key=>'<section><h3>'+title(key)+'</h3><div class="public-grid">'+topics(iso,period,key)+'</div></section>').join('')+'</div><p id="no-industry" hidden>没有匹配的行业。</p></section>';
}
function details({iso,node,period,branch}) {
  const inquiry = atlas.industries[node];
  const parent = inquiry?.parent ?? (node==='mfg'?'ind':node==='hospitality'?'srv':'root');
  const nav = '<nav class="public-crumbs" aria-label="浏览路径"><a href="'+esc(route('WLD','root',period))+'">全球地图</a><span aria-hidden="true">›</span><a href="'+esc(route(iso,'root',period))+'">'+country(iso)+'</a>'+
    (parent!=='root'?'<span aria-hidden="true">›</span><a href="'+esc(route(iso,parent,period))+'">'+title(parent)+'</a>':'')+
    (node!=='root'?'<span aria-hidden="true">›</span><span>'+esc(title(node))+'</span>':'')+'</nav>';
  const heading = branch || title(node) || country(iso);
  let content;
  if (node==='root') {
    content = chart(iso,'gdp',period)+'<section class="public-card"><h2>产业结构</h2><div class="public-grid">'+['agr','ind','srv','mfg'].map(key=>tile(title(key),route(iso,key,period),money(value(iso,key,period)))).join('')+'</div></section>'+directory(iso,period);
  } else if (inquiry) {
    content = '<section class="public-card"><h2>'+esc(branch?'公开数据':'细分业务')+'</h2><p class="public-muted">暂无该层级的公开数值。上级产业汇总可用于查看整体规模。</p><div class="public-grid">'+
      (branch?tile('返回 '+inquiry.name,route(iso,node,period)):inquiry.branches.map(item=>tile(item,route(iso,node,period,item))).join(''))+'</div></section>';
  } else {
    content = (node==='hospitality'?'<p class="public-muted">暂无住宿和餐饮的同口径公开汇总。</p>':chart(iso,node,period))+
      '<section class="public-card"><h2>细分行业</h2><div class="public-grid">'+
      (node==='ind'?tile('制造业',route(iso,'mfg',period),'工业的公开子项'):'')+
      (node==='srv'?tile('住宿和餐饮',route(iso,'hospitality',period)):'')+
      topics(iso,period,node)+'</div></section>';
  }
  const rail = '<aside class="ax-rail public-rail" aria-label="产业导航">'+['root','agr','ind','srv','mfg','hospitality'].map(id=>
    '<a href="'+esc(route(iso,id,period))+'"'+(id===node?' aria-current="page"':'')+'>'+esc(title(id)??'经济体概览')+'</a>').join('')+'</aside>';
  return '<div class="ax-layout">'+rail+'<div class="ax-slot">'+nav+'<div class="ax-titlebar"><div><h1>'+esc(heading)+'</h1>'+periodSelect(period)+'</div></div>'+content+'</div></div>';
}

function bindMap(period) {
  const map = document.getElementById('axMap');
  if (!map) return;
  const shapes = [...map.querySelectorAll('[data-iso]')];
  map.addEventListener('click', e => {
    const shape = e.target.closest('[data-iso]');
    if (shape) location.hash = route(shape.dataset.iso,'root',period);
  });
  map.addEventListener('keydown', e=>{
    const index = shapes.indexOf(e.target);
    if (index<0) return;
    if (e.key==='Enter'||e.key===' ') {
      e.preventDefault();
      location.hash = route(e.target.dataset.iso,'root',period);
    }
    const step = ['ArrowRight','ArrowDown'].includes(e.key)?1:['ArrowLeft','ArrowUp'].includes(e.key)?-1:0;
    if (step) {
      e.preventDefault();
      const next = shapes[(index+step+shapes.length)%shapes.length];
      e.target.tabIndex = -1;
      next.tabIndex = 0;
      next.focus();
    }
  });
  function drawZoom() {
    const width=1200/zoom, height=554/zoom;
    map.setAttribute('viewBox',[(1200-width)/2,(554-height)/2,width,height].join(' '));
  }
  drawZoom();
  main.querySelectorAll('[data-zoom]').forEach(button=>button.addEventListener('click',()=>{
    zoom = button.dataset.zoom==='reset'?1:Math.min(3,Math.max(1,zoom+(button.dataset.zoom==='in'?.35:-.35)));
    drawZoom();
  }));
}
function render() {
  const current = state();
  const {iso,node,period,branch} = current;
  const home = iso==='WLD';
  economySelect.value = iso;
  document.body.classList.toggle('ax-front',home);
  main.className = home?'wrap ax-stage':'wrap ax-stage ax-subpage';
  main.innerHTML = home?globe(current):details(current);
  document.title = (home?'全球经济地图':branch||title(node)||country(iso))+' · 全球产业观察';
  document.getElementById('period').addEventListener('change', e=>{location.hash=route(iso,node,Number(e.target.value),branch);});
  document.getElementById('industry-search')?.addEventListener('input',e=>{
    const term=e.target.value.trim().toLocaleLowerCase();
    let found=false;
    for (const group of main.querySelectorAll('.public-directory-groups section')) {
      let seen=false;
      for (const link of group.querySelectorAll('a')) {
        link.hidden = !link.textContent.toLocaleLowerCase().includes(term);
        seen ||= !link.hidden;
      }
      group.hidden = !seen;
      found ||= seen;
    }
    document.getElementById('no-industry').hidden=found;
  });
  bindMap(period);
}
document.querySelector('.ax-skip').addEventListener('click', e=>{e.preventDefault();main.focus();});
window.addEventListener('hashchange',()=>{
  render();
  main.focus({preventScroll:true});
});
render();
