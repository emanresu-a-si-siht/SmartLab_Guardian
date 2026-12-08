// Static artifact checks; run node tests/dashboard_v2.mjs from repository root.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'));
const v1=read('coreiot/SmartLab.dashboard.json'),v2=read('coreiot/SmartLab.dashboard.v2.json'),w=read('coreiot/SmartLab.overview.v2.widget.json');
const c=v2.configuration, old=v1.configuration;
assert.notEqual(v1.title,v2.title);
assert.deepEqual(c.entityAliases,old.entityAliases);
const custom=Object.values(c.widgets).find(x=>x.typeFullFqn==='tenant.'+w.fqn);
assert.ok(custom);
for(const [id,item] of Object.entries(old.widgets)){assert.equal(c.widgets[id].typeFullFqn,item.typeFullFqn);assert.deepEqual(c.widgets[id].config.datasources,item.config.datasources);}
const l=c.states.default.layouts.main.widgets;
for(const [id,p] of Object.entries(l)){assert.ok(c.widgets[id]);assert.ok(p.row>=0&&p.col>=0&&p.col+p.sizeX<=24);for(const [other,q] of Object.entries(l)){if(other===id)continue;assert.ok(p.col+p.sizeX<=q.col||q.col+q.sizeX<=p.col||p.row+p.sizeY<=q.row||q.row+q.sizeY<=p.row,'overlap '+id+' '+other);}}
assert.equal(custom.config.datasources.length,2);
assert.deepEqual(custom.config.datasources.map(d=>c.entityAliases[d.entityAliasId].filter.entityNameFilter),['SLG-Sensor','SLG-Control']);
const sandbox={self:{ctx:{}},Date};vm.createContext(sandbox);
vm.runInContext(w.descriptor.controllerScript,sandbox);
assert.equal(typeof sandbox.self.onInit,'function');
assert.equal(typeof sandbox.self.onDestroy,'function');
vm.runInContext(`
const now=Date.now(), id='00000000-0000-0000-0000-000000000001';
targets={controller:id};
readings={controller:Object.fromEntries(Object.entries({mode:'MANUAL',maintenance:false,sensorOnline:false,alarmActive:false,lightOn:false,fanOn:false,ventOpen:false,manualOfflineSupported:true}).map(([k,v])=>[k,[now,v]]))};
`,sandbox);
const load=()=>vm.runInContext('conditions().load',sandbox);
assert.equal(load(),true);
vm.runInContext("readings.controller.manualOfflineSupported[1]=false",sandbox);assert.equal(load(),false);
vm.runInContext("readings.controller.sensorOnline[1]=true",sandbox);assert.equal(load(),true);
vm.runInContext("readings.controller.maintenance[1]=true",sandbox);assert.equal(load(),false);
vm.runInContext("readings.controller.maintenance[1]=false;readings.controller.mode[1]='AUTO'",sandbox);assert.equal(load(),false);
vm.runInContext("readings.controller.mode[1]='MANUAL';readings.controller.mode[0]=Date.now()-30000",sandbox);assert.equal(load(),false);
console.log('Dashboard V2 static and fail-safe policy checks passed');
