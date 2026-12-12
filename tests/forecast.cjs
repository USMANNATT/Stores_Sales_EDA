// Run from the repository root with node tests/forecast.cjs.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const model = require('../forecast.json');
const context = {};
vm.runInNewContext(fs.readFileSync('forecast.js','utf8'), context);
assert.equal(Object.keys(model.stores).length, 54);
const history = model.categories[1].flatMap(family =>
  Array.from({length:14}, (_,i) => ({
    family, date:'2017-08-'+String(i+1).padStart(2,'0'), onpromotion:i<7?0:10
  })));
const a = context.forecastStore(model,1,history,()=>0);
const b = context.forecastStore(model,1,history,()=>0.99);
assert.equal(a.length,138);
assert.equal(a[0].key,'2017-08-16');
assert.equal(a.at(-1).key,'2017-12-31');
assert.deepEqual(a.slice(0,16),b.slice(0,16));
assert.notDeepEqual(a[16],b[16]);
assert.ok(a.every(day=>day.values.length===33 && day.values.every(v=>Number.isFinite(v)&&v>=0)));
assert.throws(()=>context.forecastStore(model,1,[]),/Incomplete/);
console.log('Forecast checks passed');
