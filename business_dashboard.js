(() => {
'use strict';
const $ = id => document.getElementById(id);
const fmt = n => n == null || !Number.isFinite(n) ? '—' : Number(n).toLocaleString('en-US', {maximumFractionDigits: 1});
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct = n => n == null || !Number.isFinite(n) ? '—' : `${n >= 0 ? '+' : ''}${(100*n).toFixed(1)}%`;
const avg = a => a.length ? a.reduce((x,y)=>x+y,0)/a.length : null;
const ratio = (a,b) => a != null && b != null && b !== 0 ? a/b-1 : null;
const sum = a => a.reduce((x,y)=>x+(Number(y)||0),0);
const date = s => new Date(`${s}T12:00:00Z`);
const md = s => s.slice(0,7);
const monthName = key => new Intl.DateTimeFormat('en', {month:'long',year:'numeric',timeZone:'UTC'}).format(date(`${key}-01`));
const shift = (key,n) => { const d=date(`${key}-01`); d.setUTCMonth(d.getUTCMonth()+n); return d.toISOString().slice(0,7); };
const daysIn = key => {const [y,m]=key.split('-').map(Number);return new Date(Date.UTC(y,m,0)).getUTCDate();};
const months = new Map(), days = new Map(), families = new Set();
for (const r of PAYLOAD.detail) {
  const k=md(r.date); if(!months.has(k)) months.set(k,[]); months.get(k).push(r);
  if(!days.has(r.date)) days.set(r.date,[]); days.get(r.date).push(r); families.add(r.family);
}
const keys=[...months.keys()].sort(), familyList=[...families].sort();
if(!keys.length){$('story').textContent='No sales records are available for this store.';return;}
let current=keys[keys.length-1], selected='', product=familyList[0], selectedDay=null;
const store=PAYLOAD.store, comparison=PAYLOAD.monthly;
$('storeTitle').textContent=`Store ${store.store_nbr} · ${store.city}`;
const records = key => months.get(key)||[];
const dates = key => [...new Set(records(key).map(r=>r.date))].sort();
const total = (key,f='') => sum(records(key).filter(r=>!f||r.family===f).map(r=>r.sales));
const perDay = (key,f='') => {const n = f ? dayTotals(key,f).length : dates(key).length;return n ? total(key,f)/n : null;};
const change = (key,f='') => ratio(perDay(key,f), perDay(shift(key,-1),f));
const familyTotals = key => familyList.map(f=>({name:f, value:dayTotals(key,f).length ? total(key,f) : null, change:change(key,f)})).filter(r=>r.value!==null).sort((a,b)=>b.value-a.value);
function options(el,vals,value,label=x=>x) { el.innerHTML=vals.map(v=>`<option value="${esc(v)}">${esc(label(v))}</option>`).join('');el.value=value; }
function dayTotals(key,f='') { return dates(key).flatMap(d=>{const rows=days.get(d)||[],valid=rows.filter(r=>!f||r.family===f);return f && !valid.length ? [] : [{date:d,rows,sales:sum(valid.map(r=>r.sales))}];}); }
function bars(el, rows) {
 const max=Math.max(0,...rows.map(r=>r.value??0));
 el.innerHTML=rows.map((r,i)=>`<div class="hr ${i<3?'t3':''} ${r.change!=null&&r.change<0?'neg':''}" ${r.family ? `data-family="${esc(r.family)}"` : ''}><span>${esc(r.name)}</span><div class="ht"><i style="width:${max&&r.value!=null?Math.max(0,r.value/max*100):0}%"></i></div><span class="hv">${esc(r.display??fmt(r.value))}</span><span class="dl">${esc(r.change==null?'':pct(r.change))}</span></div>`).join('');
}

/* Real sales-share donut; all 33 family names remain clickable in the list. */
function familyDonut(el, rows) {
 const all=rows.filter(r=>Number.isFinite(r.value)&&r.value>=0).sort((a,b)=>b.value-a.value);
 const grand=sum(all.map(r=>r.value)), main=all.slice(0,6);
 const remainder=sum(all.slice(6).map(r=>r.value));
 const colors=['#22d3ee','#a78bfa','#34d399','#fbbf24','#fb7185','#60a5fa','#64748b'];
 const segments=main.map((r,i)=>({name:r.name,value:r.value,color:colors[i]}));
 if(remainder>0)segments.push({name:'Other families',value:remainder,color:colors[6]});
 const R=78,C=2*Math.PI*R;let used=0;
 const rings=segments.map(r=>{
   const amount=grand>0?r.value/grand*C:0;
   const part='<circle cx="114" cy="114" r="'+R+'" fill="none" stroke="'+r.color+'" stroke-width="27" stroke-dasharray="'+amount+' '+(C-amount)+'" stroke-dashoffset="'+(-used)+'" transform="rotate(-90 114 114)"><title>'+esc(r.name)+': '+fmt(r.value)+' units</title></circle>';
   used+=amount;return part;
 }).join('');
 const legend=segments.map(r=>'<div class="donut-legend"><i style="background:'+r.color+'"></i><span>'+esc(r.name)+'</span><strong>'+(grand?(r.value/grand*100).toFixed(1):'0.0')+'%</strong></div>').join('');
 const chips=all.map(r=>'<button class="family-chip" type="button" data-family="'+esc(r.name)+'"><span>'+esc(r.name)+'</span><b>'+fmt(r.value)+' units</b></button>').join('');
 el.innerHTML='<div class="donut-layout"><svg class="donut-svg" viewBox="0 0 228 228" role="img" aria-label="Family shares of total sales units">'+
   '<circle cx="114" cy="114" r="'+R+'" fill="none" stroke="#1a2230" stroke-width="27"/>'+rings+
   '<text class="donut-total" x="114" y="105" text-anchor="middle">'+fmt(grand)+'</text>'+
   '<text class="donut-caption" x="114" y="126" text-anchor="middle">sales units</text></svg>'+
   '<div class="donut-list">'+legend+'</div></div>'+
   '<details class="family-details"><summary>View all '+all.length+' families · choose one for daily trends</summary>'+
   '<div class="family-chip-grid">'+chips+'</div></details>';
}
/* Seven-day sales-intensity heatmap rather than seven identical horizontal bars. */
function weekdayHeatmap(el, rows) {
 const max=Math.max(1,...rows.filter(r=>r.value!=null).map(r=>r.value));
 el.innerHTML='<div class="weekday-heatmap">'+rows.map(r=>{
   const valid=r.value!=null && Number.isFinite(r.value);
   const intensity=valid?.12+.75*Math.max(0,r.value/max):0;
   const color=valid?'rgba(34,211,238,'+intensity.toFixed(3)+')':'#161a23';
   return '<div class="weekday-heat-cell" style="background:'+color+'"><span>'+esc(r.name)+'</span>'+
     '<strong>'+(valid?fmt(r.value):'—')+'</strong><small>'+(valid?'units per day':'no records')+'</small></div>';
 }).join('')+'</div>';
}
/* Real store-to-store dot comparison (no fabricated zeros for absent peers). */
function peerDotPlot(el, rows) {
 const present=rows.filter(r=>r.value!=null&&Number.isFinite(r.value));
 const max=Math.max(1,...present.map(r=>r.value)),W=760,H=rows.length*53+53,L=240,R=155;
 const x=v=>L+Math.max(0,v)/max*(W-L-R);
 const grid=[0,.25,.5,.75,1].map(t=>'<line x1="'+x(t*max)+'" x2="'+x(t*max)+'" y1="18" y2="'+(H-24)+'" stroke="#29313d" stroke-dasharray="3 5"/>').join('');
 const symbols=rows.map((r,i)=>{
   const y=i*53+44,valid=r.value!=null&&Number.isFinite(r.value);
   const color=i===0?'#22d3ee':i===1?'#a78bfa':'#34d399';
   return '<g><text x="8" y="'+(y+5)+'">'+esc(r.name)+'</text>'+
     (valid?'<line x1="'+L+'" x2="'+x(r.value)+'" y1="'+y+'" y2="'+y+'" stroke="'+color+'" stroke-opacity=".45" stroke-width="4"/>'+
     '<circle cx="'+x(r.value)+'" cy="'+y+'" r="9" fill="'+color+'"><title>'+esc(r.name)+': '+fmt(r.value)+' units/day</title></circle>':'')+
     '<text x="'+(W-R+38)+'" y="'+(y+5)+'">'+(valid?fmt(r.value):'Unavailable')+'</text></g>';
 }).join('');
 el.innerHTML='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="Units per day, real store comparisons">'+grid+symbols+'</svg>';
}

/* Actual quartiles from the selected month's cleaned sales records.
   Uses a log axis because a few high sales values heavily skew this dataset. */
function boxplot(el, groups) {
 const data=groups.map(g=>({...g,values:g.values.filter(x=>Number.isFinite(x)&&x>=0).sort((a,b)=>a-b)}));
 const quant=(a,p)=>{if(!a.length)return null;const z=(a.length-1)*p,lo=Math.floor(z),hi=Math.ceil(z);return a[lo]+(a[hi]-a[lo])*(z-lo);};
 const series=data.map(g=>({...g,q:[.05,.25,.5,.75,.95].map(p=>quant(g.values,p))}));
 const top=Math.max(1,...series.map(g=>g.q[4]??0)),W=700,H=190,left=135,right=25;
 const x=v=>left+Math.log1p(Math.max(0,v??0))/Math.log1p(top)*(W-left-right);
 const guides=[0,.25,.5,.75,1].map(t=>`<line x1="${left+(W-left-right)*t}" x2="${left+(W-left-right)*t}" y1="20" y2="150" stroke="#29313b" stroke-dasharray="3 5"/>`).join('');
 const items=series.map((g,i)=>{
  const y=56+i*70,q=g.q;
  if(q[2]===null)return `<text x="12" y="${y}">${esc(g.label)} · no observations</text>`;
  const [a,b,c,d,e]=q;
  return `<g class="fade"><text x="10" y="${y-17}">${esc(g.label)} (${fmt(g.values.length)} family-days)</text>
  <line x1="${x(a)}" x2="${x(e)}" y1="${y}" y2="${y}" stroke="${g.color}" stroke-width="3"/>
  <line x1="${x(a)}" x2="${x(a)}" y1="${y-8}" y2="${y+8}" stroke="${g.color}" stroke-width="2"/>
  <line x1="${x(e)}" x2="${x(e)}" y1="${y-8}" y2="${y+8}" stroke="${g.color}" stroke-width="2"/>
  <rect x="${x(b)}" y="${y-14}" width="${Math.max(2,x(d)-x(b))}" height="28" rx="5" fill="${g.color}" fill-opacity=".32" stroke="${g.color}"/>
  <line x1="${x(c)}" x2="${x(c)}" y1="${y-14}" y2="${y+14}" stroke="#fff" stroke-width="3"/>
  <title>Median: ${fmt(c)} units; middle half ${fmt(b)}–${fmt(d)}; 5th–95th: ${fmt(a)}–${fmt(e)}</title></g>`;
 }).join('');
 el.innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Real sales quartile boxplots on a log scale">
 ${guides}${items}<text x="${left}" y="182">Horizontal scale: log(1 + sales units) · whiskers: 5th–95th percentiles</text></svg>`;
}
function line(el, series, color='#22d3ee') {
 if(!series.length){el.innerHTML='<p class="l">No recorded data for this selection.</p>';return;}
 const width=700,height=230,left=50,right=12,top=20,bottom=30,max=Math.max(1,...series.map(x=>x.value||0));
 const x=i=>left+i*(width-left-right)/Math.max(1,series.length-1), y=v=>height-bottom-(Number(v)||0)/max*(height-top-bottom);
 const guides=[0,.25,.5,.75,1].map(t=>`<line x1="${left}" x2="${width-right}" y1="${y(t*max)}" y2="${y(t*max)}" stroke="#24242f"/><text x="${left-6}" y="${y(t*max)+4}" text-anchor="end">${fmt(t*max)}</text>`).join('');
 const points=series.map((r,i)=>`${x(i)},${y(r.value)}`).join(' ');
 const marks=series.map((r,i)=>`<circle cx="${x(i)}" cy="${y(r.value)}" r="4" fill="${r.color||color}"><title>${esc(r.label)}: ${fmt(r.value)} units</title></circle>`).join('');
 const stride=Math.max(1,Math.ceil(series.length/8));const labels=series.map((r,i)=>i%stride===0?`<text x="${x(i)}" y="${height-8}" text-anchor="middle">${esc(r.short||r.label)}</text>`:'').join('');
 el.innerHTML=`<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Sales over time in units">${guides}<polyline points="${points}" fill="none" stroke="${color}" stroke-width="3"/>${marks}${labels}</svg>`;
}
function navigation() {
 const years=[...new Set(keys.map(k=>k.slice(0,4)))];options($('yr'),years,current.slice(0,4));
 $('mo').innerHTML=Array.from({length:12},(_,i)=>{const key=`${current.slice(0,4)}-${String(i+1).padStart(2,'0')}`;return `<button class="tab ${key===current?'on':''}" data-month="${key}" ${months.has(key)?'':'disabled'}>${new Intl.DateTimeFormat('en',{month:'short',timeZone:'UTC'}).format(date(`${key}-01`))}</button>`;}).join('');
 $('mo').querySelectorAll('button').forEach(b=>b.onclick=()=>setMonth(b.dataset.month));
 $('pv').disabled=current===keys[0];$('nx').disabled=current===keys[keys.length-1];
 options($('pym'),years,current.slice(0,4));options($('pmm'),keys.filter(k=>k.slice(0,4)===current.slice(0,4)),current,k=>monthName(k));options($('pps'),familyList,product);
 options($('pr'),['',...familyList],selected,v=>v||'All families');
}
function setMonth(k){if(months.has(k)){current=k;selectedDay=null;render();}}
function move(n){const i=keys.indexOf(current);setMonth(keys[Math.max(0,Math.min(keys.length-1,i+n))]);}
$('pv').onclick=$('ppv').onclick=()=>move(-1);$('nx').onclick=$('pnx').onclick=()=>move(1);
$('yr').onchange=e=>{const k=`${e.target.value}-${current.slice(5)}`;setMonth(months.has(k)?k:keys.find(x=>x.startsWith(e.target.value)));};
$('pym').onchange=e=>{const k=`${e.target.value}-${current.slice(5)}`;setMonth(months.has(k)?k:keys.find(x=>x.startsWith(e.target.value)));};
$('pmm').onchange=e=>setMonth(e.target.value);$('pps').onchange=e=>{product=e.target.value;renderProduct();};
$('pr').onchange=e=>{selected=e.target.value;renderMain();};
$('gtg').onclick=()=>{const open=$('gw').style.display==='none';$('gw').style.display=open?'block':'none';$('gtg').textContent=open?'Hide ▴':'Show ▾';};
function show(page){for(const id of ['dash','prod','ins2']) $(id).style.display=id===page?'block':'none';window.scrollTo(0,0);}
$('goP').onclick=()=>{if(selected)product=selected;renderProduct();show('prod');};$('goI').onclick=()=>{renderInsights();show('ins2');};$('bk').onclick=$('bk2').onclick=()=>show('dash');
function exportCsv(rows){const csv=['Family,Sales units,Change vs previous month per day',...rows.map(r=>`"${r.name.replace(/"/g,'""')}",${r.value},${r.change??''}`)].join('\r\n');const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));a.download=`store-${store.store_nbr}-${current}-families.csv`;a.click();URL.revokeObjectURL(a.href);}
function renderMain(){
 const ds=dayTotals(current),n=ds.length, values=familyTotals(current), best=ds.reduce((a,b)=>!a||b.sales>a.sales?b:a,null),delta=change(current), partial=n<daysIn(current),t=total(current);
 $('story').innerHTML=`<b>${esc(monthName(current))}</b> recorded ${fmt(t)} units across ${n} day${n===1?'':'s'}${partial?` <span class="wa">· partial month (${esc(ds[0]?.date)} to ${esc(ds.at(-1)?.date)})</span>`:''}. Previous-month comparisons use average units per recorded day.`;
 $('k1').textContent=fmt(t);$('k2').textContent=pct(delta);$('l2').textContent='vs previous month per recorded day';$('k3').textContent=best?`${best.date.slice(8)} ${monthName(current).split(' ')[0]}`:'—';$('k4').textContent=values[0]?.name||'—';
 familyDonut($('br'),values);$('br').querySelectorAll('[data-family]').forEach(e=>e.onclick=()=>{selected=e.dataset.family;$('pr').value=selected;renderMain();$('ln').scrollIntoView({behavior:'smooth',block:'center'});});
 const daily=dayTotals(current,selected);line($('ln'),daily.map(r=>({value:r.sales,label:r.date,short:r.date.slice(8)})));
 $('gh').textContent=`📊 ${selected||'Store'} · recent monthly trend`;const recent=keys.filter(k=>k<=current).slice(-12);$('gt').textContent='Average units per recorded day. Partial months use their available days.';line($('gl'),recent.map(k=>({value:perDay(k,selected),label:monthName(k),short:k.slice(5)})),'#a78bfa');
 const prev=shift(current,-1),prevDays=dates(prev).length, d=delta==null?'No comparable prior month':`${pct(delta)} per day vs ${monthName(prev)}`;
 $('ins').innerHTML=`<div class="card"><div class="k">${fmt(n)}</div><div class="l">Recorded days${partial?' · partial month':''}</div></div><div class="card"><div class="k">${fmt(t/n)}</div><div class="l">Average units per recorded day</div></div><div class="card"><div class="k">${esc(d)}</div><div class="l">Previous month has ${prevDays} recorded days</div></div>`;
 const prior=shift(current,-12), priorRows=records(prior).filter(r=>Number(r.date.slice(8))<=Number(ds.at(-1)?.date.slice(8)));const priorDates=new Set(priorRows.map(r=>r.date));
 if(!priorRows.length){$('gk').innerHTML='<p class="l">A prior-year comparison is unavailable for this month.</p>';}
 else {const goal=sum(priorRows.map(r=>r.sales))*1.08, pr=goal?100*t/goal:null;$('gk').innerHTML=`<div class="k">${pr==null?'—':fmt(pr)+'%'}</div><div class="pg"><i style="width:${Math.min(100,pr||0)}%;background:linear-gradient(90deg,#22d3ee,#a78bfa)"></i></div><div class="l">Illustrative goal ${fmt(goal)} units · actual ${fmt(t)} units · ${priorDates.size} matching prior-year days. ${partial?'Partial month: comparison ends on the same day of the month.':''}</div>`;}
 const weekdays=Array.from({length:7},(_,i)=>{const a=ds.filter(r=>date(r.date).getUTCDay()===i);return {name:['Sun','Mon','Tue','Wed','Thu','Fri','Sat'][i],value:avg(a.map(x=>x.sales))};});weekdayHeatmap($('wdc'),weekdays);$('wdt').textContent='Cell intensity shows average units per recorded weekday. Brighter = more units.';
 const ranked=values.filter(v=>v.change!=null).sort((a,b)=>b.change-a.change);$('mvl').innerHTML=ranked.length?`<div class="sh up">▲ Rising fastest</div>${ranked.slice(0,3).map(x=>`<div class="mv"><span>${esc(x.name)}</span><b>${pct(x.change)}</b></div>`).join('')}<div class="sh down">▼ Falling fastest</div>${ranked.slice(-3).reverse().map(x=>`<div class="mv"><span>${esc(x.name)}</span><b>${pct(x.change)}</b></div>`).join('')}<p class="l">Change compares average sales per recorded day. Inventory and ordering data are unavailable.</p><button class="btn" id="downloadFamilies">⬇ Download family summary (CSV)</button>`:'<p class="l">Previous-month data is unavailable.</p>';if($('downloadFamilies'))$('downloadFamilies').onclick=()=>exportCsv(values);
}
function renderProduct(){
 $('pps').value=product;const ds=dayTotals(current,product), mean=avg(ds.map(x=>x.sales))||0,high=ds.reduce((a,b)=>!a||b.sales>a.sales?b:a,null),low=ds.reduce((a,b)=>!a||b.sales<a.sales?b:a,null);
 $('pst').innerHTML=`<b>${esc(product)}</b> sold ${fmt(total(current,product))} units in ${esc(monthName(current))} across ${ds.length} recorded days.`;
 $('pk').innerHTML=`<div class="card"><div class="k">${fmt(total(current,product))}</div><div class="l">Units sold</div></div><div class="card"><div class="k">${fmt(mean)}</div><div class="l">Average per recorded day</div></div><div class="card"><div class="k">${esc(high?.date||'—')}</div><div class="l">Highest day · ${fmt(high?.sales)} units</div></div><div class="card"><div class="k">${esc(low?.date||'—')}</div><div class="l">Lowest day · ${fmt(low?.sales)} units</div></div>`;
 const first=date(`${current}-01`).getUTCDay();let html=['Sun','Mon','Tue','Wed','Thu','Fri','Sat'].map(d=>`<div class="ch">${d}</div>`).join('')+'<div></div>'.repeat(first);
 for(let d=1;d<=daysIn(current);d++){const dt=`${current}-${String(d).padStart(2,'0')}`,r=ds.find(x=>x.date===dt);if(!r){html+=`<div class="cd off"><b>${d}</b><span>no data</span></div>`;continue;}const q=mean?r.sales/mean:1,cl=q>=1.3?'g2':q>=1.1?'g1':q>=.9?'n':q>=.7?'r1':'r2';html+=`<button class="cd ${cl} ${dt===selectedDay?'sel':''}" data-day="${dt}"><b>${d}</b><span>${fmt(r.sales)}</span><small>units</small></button>`;}
 $('pcal').innerHTML=html;$('pcal').querySelectorAll('[data-day]').forEach(b=>b.onclick=()=>{selectedDay=b.dataset.day;renderProduct();showDay(selectedDay);});
 if(selectedDay)showDay(selectedDay);else $('pdesc').innerHTML='<p class="l">Choose a recorded day to see its sales, promotions, holiday flags and oil price.</p>';
}
function showDay(d){const row=(days.get(d)||[]).find(r=>r.family===product);if(!row)return;const flags=[row.is_holiday?'Holiday':'',row.is_event?'Event':'',row.is_work_day?'Work day':'',row.is_payday?'Payday flag':''].filter(Boolean);$('pdesc').innerHTML=`<div class="dh"><div><div class="dt">${esc(d)} · ${esc(product)}</div><div class="du">${fmt(row.sales)} units</div></div><span class="pill">${esc(date(d).toLocaleDateString('en',{weekday:'long',timeZone:'UTC'}))}</span></div><p>On promotion: ${Number(row.onpromotion)>0?`${fmt(row.onpromotion)} items`:'none recorded'} · Oil price: ${fmt(row.oil_price)} · ${flags.length?esc(flags.join(', ')):'No holiday or event flag'}</p><p class="l">${esc(row.holiday_description||'No event description recorded.')} These observations describe the day. They do not establish why sales changed.</p>`;}
function renderInsights(){
 const ds=dayTotals(current), n=ds.length, all=records(current), vals=familyTotals(current), delta=change(current), mean=avg(ds.map(x=>x.sales)), sorted=ds.map(x=>x.sales).sort((a,b)=>a-b);
 const quant=p=>sorted.length?sorted[Math.floor((sorted.length-1)*p)]:null,q1=quant(.25),q3=quant(.75),low=q1-1.5*(q3-q1),high=q3+1.5*(q3-q1);
 $('imo').textContent=`📆 ${monthName(current)} · ${n} recorded days`;const links=[['Actions','isA'],['Promotions','isP'],['Holidays','isH'],['Transactions','isT'],['Unusual days','isN'],['Store comparison','isC']];$('jmp').innerHTML=links.map(([name,id])=>`<a class="tab" href="#${id}">${name}</a>`).join('');
 const actions = [];
 const top = vals[0], totalMonth = sum(vals.map(v=>v.value));
 if(top && totalMonth>0) actions.push(['📦','Top product family',
     `<b>${esc(top.name)}</b> made up ${(100*top.value/totalMonth).toFixed(1)}% of recorded sales units. Review shelf availability for this category, but inventory levels are not in the dataset.`]);
 const falling = vals.filter(v=>v.change!=null && v.change < -0.10).sort((a,b)=>a.change-b.change);
 if(falling.length) actions.push(['📉','Falling family to review',
     `<b>${esc(falling[0].name)}</b> sold ${pct(falling[0].change)} per recorded day versus the previous month. Review promotions, calendar patterns and stock records before making decisions.`]);
 const unusual = ds.filter(x=>x.sales<low||x.sales>high);
 if(unusual.length) actions.push(['🚨','Unusual sales days',
     `${unusual.length} recorded day(s) lie beyond the month’s 1.5 × IQR limits. Investigate these dates; a statistical flag does not identify the cause.`]);
 const wd = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
 const weekdayGroups = Array.from({length:7},(_,day)=>ds.filter(x=>date(x.date).getUTCDay()===day));
 const weekdayAvgs = weekdayGroups.map(arr=>avg(arr.map(v=>v.sales)));
 const bestWeek = weekdayAvgs.reduce((best,v,i)=>v!=null && (best<0||v>weekdayAvgs[best])?i:best,-1);
 if(bestWeek>=0) actions.push(['📅','Staffing and availability',
     `<b>${wd[bestWeek]}</b> had the highest average daily sales this month (${fmt(weekdayAvgs[bestWeek])} units). Use the historical pattern to plan staffing and check availability.`]);
 if(delta!=null) actions.push(['📈','Month-over-month change',
     `Storewide sales changed <b>${pct(delta)}</b> per recorded day compared with the previous month. Compare equivalent date ranges for partial months.`]);
 actions.push(['ℹ️','Interpret with care',
     'Suggestions are based on historical unit sales only. Stock levels, prices, margins and staff rosters were not included; no ordering quantities are estimated.']);
 $('iA').innerHTML=actions.map(([icon,label,body],idx)=>
   `<div class="ac" style="animation-delay:${idx*70}ms"><div>${icon}</div><div><b>${esc(label)}</b><br>${body}</div></div>`).join('');
 const promoted=all.filter(r=>Number(r.onpromotion)>0).map(r=>Number(r.sales)),non=all.filter(r=>!(Number(r.onpromotion)>0)).map(r=>Number(r.sales));$('iPt').textContent=`Family-day observations for ${monthName(current)}. Boxes show the middle 50% and white median, with 5th–95th percentile whiskers. The log axis makes skewed sales easier to read. These comparisons describe association and do not prove promotion effects.`;
 boxplot($('iPb'),[
  {label:'Promoted', values:promoted, color:'#a78bfa'},
  {label:'Not promoted', values:non, color:'#64748b'}
 ]);
 const pro=familyList.map(f=>{const a=all.filter(r=>r.family===f),p=a.filter(r=>Number(r.onpromotion)>0).map(r=>Number(r.sales)),q=a.filter(r=>!(Number(r.onpromotion)>0)).map(r=>Number(r.sales));return {name:`${f} (${p.length} days)`,value:avg(p),change:ratio(avg(p),avg(q))};}).filter(r=>r.change!=null).sort((a,b)=>b.value-a.value).slice(0,8);bars($('iPr'),pro);
 const cats=[['Holiday',d=>d.rows.some(r=>r.is_holiday)],['Weekend',d=>[0,6].includes(date(d.date).getUTCDay())],['Payday',d=>d.rows.some(r=>r.is_payday)],['Other weekdays',d=>![0,6].includes(date(d.date).getUTCDay())&&!d.rows.some(r=>r.is_holiday||r.is_payday)]];
 $('iHt').textContent='Daily averages for the selected month. Categories can overlap; these are associations, not proven causes.';bars($('iHb'),cats.map(([name,p])=>{const matched=ds.filter(p);return {name:`${name} (${matched.length})`,value:avg(matched.map(x=>x.sales))};}));
 const christmas=dayTotals('2016-12').filter(x=>Number(x.date.slice(8))>=17&&Number(x.date.slice(8))<=31);line($('iHl'),christmas.map(x=>({value:x.sales,label:x.date,short:x.date.slice(8)})),'#a78bfa');
 const tx=ds.map(d=>{const r=d.rows[0];return {date:d.date,value:Number(r.transactions),method:r.transactions_fill_method,missing:!!r.transactions_missing};}).filter(r=>Number.isFinite(r.value));const obs=tx.filter(x=>!x.missing),imp=tx.filter(x=>x.missing);
 $('iTt').textContent='Transaction counts are store-day values repeated across families. Each date is counted once. Missing source counts were filled during cleaning.';
 $('iTk').innerHTML=`<div class="card"><div class="k">${fmt(sum(obs.map(x=>x.value)))}</div><div class="l">Observed transactions · ${obs.length} days</div></div><div class="card"><div class="k">${fmt(sum(imp.map(x=>x.value)))}</div><div class="l">Imputed transactions · ${imp.length} days</div></div>`;line($('iTc'),tx.map(x=>({value:x.value,label:`${x.date} · ${x.missing?'imputed':'observed'} · ${x.method||''}`,short:x.date.slice(8),color:x.missing?'#fbbf24':'#22d3ee'})));
 const out=ds.filter(x=>x.sales<low||x.sales>high).sort((a,b)=>Math.abs(b.sales-mean)-Math.abs(a.sales-mean));$('iNt').textContent=`${out.length} days fall outside the 1.5 × IQR range for this month. Flags identify unusual values, not their causes.`;line($('iNc'),ds.map(x=>({value:x.sales,label:x.date,short:x.date.slice(8)})));$('iNl').innerHTML=out.length?out.map(x=>`<div class="mv"><span>${esc(x.date)}</span><b>${fmt(x.sales)} units</b></div>`).join(''):'<p class="l">No days flagged.</p>';

 // Only real stores from the actual city and state can be chosen as peers.
 // Benchmarks are computed on the same month and normalized by recorded days.
 const comp=comparison.filter(r=>r.month===current);
 const ownStore=Number(store.store_nbr);
 const target=comp.find(r=>Number(r.store_nbr)===ownStore);
 const per=r=>r && Number(r.recorded_days)>0 ? Number(r.sales)/Number(r.recorded_days) : null;
 const peers=comp.filter(r=>Number(r.store_nbr)!==ownStore && r.state===store.state)
                 .sort((a,b)=>Number(b.city===store.city)-Number(a.city===store.city) ||
                               Number(a.store_nbr)-Number(b.store_nbr));
 const peerPicker=$('peerStore');
 const priorSelection=peerPicker.value;
 peerPicker.innerHTML=peers.length
   ? peers.map(r=>`<option value="${Number(r.store_nbr)}">Store ${Number(r.store_nbr)} · ${esc(r.city)}, ${esc(r.state)}${r.city===store.city?' · Same city':''}</option>`).join('')
   : '<option value="">No other recorded store in this state</option>';
 peerPicker.disabled=!peers.length;
 if(peers.some(r=>String(r.store_nbr)===priorSelection)) peerPicker.value=priorSelection;

 function updatePeerComparison() {
   const chosen=peers.find(r=>String(r.store_nbr)===peerPicker.value);
   const other=comp.filter(r=>Number(r.store_nbr)!==ownStore);
   const inCity=other.filter(r=>r.city===store.city).map(per).filter(Number.isFinite);
   const inState=other.filter(r=>r.state===store.state).map(per).filter(Number.isFinite);
   const chain=other.map(per).filter(Number.isFinite);
   const cityMean=avg(inCity),stateMean=avg(inState),chainMean=avg(chain);
   $('iCt').textContent=`Selected period: ${monthName(current)}. ${chosen?
      'Peer Store '+chosen.store_nbr+' is in '+chosen.city+', '+chosen.state+'.':
      'No other store has a record in the same state for this period.'}
      City and state averages exclude your own store; the chain benchmark uses the remaining ${chain.length} stores.
      Values are units per recorded day; missing peer groups show “—”, not zero.`;
   peerDotPlot($('iCm'),[
       {name:`Store ${ownStore} (yours)`,value:per(target)},
       {name:chosen?`Store ${chosen.store_nbr} · ${chosen.city}`:'Selected peer',value:per(chosen)},
       {name:`${store.city} peers (${inCity.length})`,value:cityMean},
       {name:`${store.state} peers (${inState.length})`,value:stateMean},
       {name:`Other stores (${chain.length})`,value:chainMean}
   ]);
 }
 peerPicker.onchange=updatePeerComparison;
 updatePeerComparison();

}
function render(){navigation();renderMain();renderProduct();}
render();
})();
