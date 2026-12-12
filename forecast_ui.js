{
 const model=PAYLOAD.forecast, labels=model.categories[1];
 const month=$('fcMonth'), daily=$('fcDate'), family=$('fcFamily'), mode=$('fcMode');
 let results, period, chosen;
 $('fcStore').textContent=$('storeTitle').textContent;
 options(month,['2017-08','2017-09','2017-10','2017-11','2017-12'],'2017-09',
   k=>monthName(k)+(k==='2017-08'?' · 16–31':''));
 options(family,labels,labels[0]);
 function stock(){
   if(!chosen)return;
   const i=labels.indexOf(family.value), demand=$('fcSpan').selectedIndex?chosen.values[i]:sum(period.map(r=>r.values[i]));
   const available=$('fcStock').valueAsNumber, buffer=$('fcBuffer').valueAsNumber;
   const valid=available>=0 && buffer>=0 && buffer<=100;
   $('fcOrder').textContent='Forecast demand: '+fmt(demand)+' units · '+(valid?
     'Additional stock suggested: '+fmt(Math.max(0,Math.ceil(demand*(1+buffer/100)-available)))+' units':
     'Enter nonnegative stock and a buffer from 0 to 100%.');
 }
 function update(){
   if(!results)return;
   chosen=results.find(r=>r.key===daily.value);
   $('fcResults').hidden=!chosen;
   $('fcStatus').textContent=chosen?'':'Select a date within the forecast range.';
   if(!chosen)return;
   month.value=md(chosen.key);
   period=results.filter(r=>md(r.key)===month.value);
   const series=period.map(r=>({label:r.key,short:r.key.slice(-2),value:sum(r.values),color:r===chosen?'#a78bfa':null}));
   const total=sum(series.map(r=>r.value)), peak=series.reduce((a,b)=>a.value>b.value?a:b);
   $('fcTotal').textContent=fmt(total);
   $('fcPeriod').textContent='Units · '+month.selectedOptions[0].text;
   $('fcDay').textContent=fmt(sum(chosen.values));
   $('fcDayLabel').textContent='Units · '+chosen.key;
   $('fcAverage').textContent=fmt(total/series.length);
   $('fcPeak').textContent=fmt(peak.value);
   $('fcPeakLabel').textContent='Peak units · '+peak.label;
   line($('fcChart'),series);
   $('fcTable').innerHTML=labels.map((f,i)=>({f,d:chosen.values[i],m:sum(period.map(r=>r.values[i]))}))
     .sort((a,b)=>b.m-a.m).map(r=>`<tr><td>${esc(r.f)}</td><td>${fmt(r.d)}</td><td>${fmt(r.m)}</td></tr>`).join('');
   stock();
 }
 function compute(){
   $('fcDraw').hidden=mode.value!=='sample';
   try {
     results=forecastStore(model,store.store_nbr,PAYLOAD.detail,mode.value==='sample'?Math.random:null);
     update();
   } catch(e){
     results=chosen=null;
     $('fcResults').hidden=true;
     $('fcStatus').textContent='Forecast unavailable. Check store history and model inputs.';
     console.error(e);
   }
 }
 $('fcOpen').onclick=()=>{show('forecast');if(!results)compute();};
 $('fcBack').onclick=()=>show('dash');
 mode.onchange=$('fcDraw').onclick=compute;
 month.onchange=()=>{daily.value=month.value+(month.value==='2017-08'?'-16':'-01');update();};
 daily.onchange=update;
 family.onchange=()=>{$('fcStock').value='';stock();};
 for(const id of ['fcBuffer','fcStock','fcSpan'])$(id).oninput=stock;
}
