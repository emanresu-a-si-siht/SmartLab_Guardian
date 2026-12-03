// Execute the actual exported JS filters. Lifecycle operations below model the tenant's alarm store.
import fs from 'node:fs';
import assert from 'node:assert/strict';
const rc=JSON.parse(fs.readFileSync(new URL('../coreiot/SmartLab.rulechain.json',import.meta.url))).metadata;
const recipe=JSON.parse(fs.readFileSync(new URL('../coreiot/notification.json',import.meta.url)));
const active=new Set(), log=[];
function deliver(device,msg,msgType='POST_TELEMETRY_REQUEST'){
  const visit=i=>{
    const node=rc.nodes[i];
    if(node.type.endsWith('FilterNode')){
      const pred=Function('msg','metadata','msgType',node.configuration.jsScript);
      const label=pred(msg,{deviceName:device},msgType)?'True':'False';
      rc.connections.filter(e=>e.fromIndex===i&&e.type===label).forEach(e=>visit(e.toIndex));
    }else{
      const type=node.configuration.alarmType,k=device+'/'+type;
      if(node.type.endsWith('CreateAlarmNode')){
        const event=active.has(k)?'Updated':'Created';active.add(k);
        log.push([type,event]);
        if(recipe.triggerOn.includes(event)&&recipe.alarmTypes.includes(type))log.push([type,'notification_expected']);
      }else if(active.delete(k))log.push([type,'Cleared']);
    }
  };
  visit(rc.firstNodeIndex);
}
for(const t of [31,32,29,null,27,31])deliver('SLG-Sensor',{role:'sensor',temperature:t,dhtValid:t!==null});
assert.deepEqual(log.map(e=>e[1]),['Created','notification_expected','Updated','Cleared','Created','notification_expected']);
console.log('PASS | 31, 32, 29, null, 27, 31 °C |',JSON.stringify(log));
const prior=log.length;
deliver('Other',{role:'sensor',temperature:32,dhtValid:true});
deliver('SLG-Sensor',{role:'sensor',temperature:32,dhtValid:true},'POST_ATTRIBUTES_REQUEST');
assert.equal(log.length,prior);
console.log('PASS | Other origin and attribute-only messages ignored');
for(const val of [true,true,false])deliver('SLG-Control',{role:'controller',alarmActive:val,sensorOnline:!val});
for(const type of ['SLG_INTRUSION','SLG_RF_OFFLINE'])
  assert.deepEqual(log.filter(x=>x[0]===type).map(x=>x[1]),['Created','Updated','Cleared']);
console.log('PASS | Intrusion and RF-offline create/update/clear. No live notification delivery tested.');
