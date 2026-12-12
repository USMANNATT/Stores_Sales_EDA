// Project 2 HistGradientBoostingRegressor. Category splits use 32-bit masks.
function predictUnits(model, features) {
  let log = model.base;
  for (const tree of model.trees) {
    let node = tree[0];
    while (Array.isArray(node)) {
      const [index, split, left, right] = node;
      const v = features[index];
      const takeLeft = index < 6 ? split[v >>> 5] & (1 << (v & 31)) : v <= split;
      node = tree[takeLeft ? left : right];
    }
    log += node;
  }
  return Math.max(0, Math.expm1(log));
}

function forecastStore(model, number, detail, random = null) {
  const s = model.stores[number], families = model.categories[1];
  const raw = [...s.identity];
  raw.splice(1, 0, families[0]);
  const identity = raw.map((v,i) => model.categories[i].indexOf(v));
  if (identity.includes(-1)) throw Error('Unrecognized store');
  const pools = Array.from({length:33}, () => Array.from({length:7}, () => []));
  for (const r of detail) {
    if (r.date > '2017-08-15' || r.onpromotion == null) continue;
    const family = families.indexOf(r.family);
    if (family >= 0 && Number.isFinite(+r.onpromotion))
      pools[family][new Date(r.date).getUTCDay()].push(+r.onpromotion);
  }
  const day = 86400000, national = model.national.map(d => Date.parse(d));
  const results = [];
  for (let t=Date.UTC(2017,7,16); t<Date.UTC(2018,0,1); t+=day) {
    const d=new Date(t), key=d.toISOString().slice(0,10), dom=d.getUTCDate();
    const weekday=(d.getUTCDay()+6)%7, doy=(t-Date.UTC(2017,0,1))/day+1;
    const next=national.find(v=>v>=t) ?? national[national.length-1];
    const prev=national.filter(v=>v<=t).pop();
    const calendar=[2017,d.getUTCMonth()+1,dom,weekday,doy,Math.floor((doy+5)/7),
      (t-Date.UTC(2013,0,1))/day,+(weekday>=5),+(dom===15||new Date(t+day).getUTCDate()===1),
      +(dom===1),(359-doy+365)%365,0,+model.national.includes(key),+s.regional.includes(key),
      +s.local.includes(key),+model.events.includes(key),+model.work.includes(key),model.oil,
      Math.max(0,Math.min(30,(next-t)/day)),Math.min(30,(t-prev)/day)];
    const values=families.map((f,i)=>{
      const pool=pools[i][d.getUTCDay()];
      if (!pool.length) throw Error('Incomplete store history');
      const promo=s.promos[results.length]?.[i] ?? (random ? pool[Math.floor(random()*pool.length)]
        : Math.round(pool.reduce((a,b)=>a+b,0)/pool.length));
      identity[1]=i;
      return predictUnits(model,[...identity,promo,Math.log1p(promo),...calendar]);
    });
    results.push({key,values});
  }
  return results;
}
