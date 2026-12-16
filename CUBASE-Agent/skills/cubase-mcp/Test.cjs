const fs = require('fs'), vm=require('vm'), assert=require('node:assert/strict'), cp=require('child_process');
const hp=()=>({}), values=names=>Object.fromEntries(names.split(' ').map(k=>['m'+k,hp()]));
let chan={mValue:values('Mute Solo Volume Pan')},tr={mValue:values('Start Stop Record CycleActive MetronomeActive'),mTimeDisplay:{mPrimary:values('TransportLocator CycleLocatorLeft CycleLocatorRight')}};
let input={},packet,imp=0;
const page={mHostAccess:{mTransport:tr,mTrackSelection:{mMixerChannel:chan}},makeValueBinding(s,h){s.setProcessValue=(d,v)=>h.mOnProcessValueChange(d,{},v)},makeCommandBinding(s,cat,cmd){s.setProcessValue=(d,v)=>{imp+=v}}};
let driver={mSurface:{makeCustomValueVariable:hp,makeButton(){return {setTypePush(){},mSurfaceValue:{}}}},mPorts:{makeMidiInput:()=>input,makeMidiOutput:()=>({sendMidi:(d,b)=>packet=b})},makeDetectionUnit:()=>({detectPortPair(){return this},expectInputNameEquals(){return this},expectOutputNameEquals(){}}),mMapping:{makePage:()=>page}};
const ctx={require:k=>({makeDeviceDriver:()=>driver}),console};
const strips=[];
const zone={makeMixerBankChannel(){
 const ch={mValue:values('Selected RecordEnable Mute Solo'),mInstrumentPluginSlot:{},getUniqueIDString:()=> 'test-uid'};
 strips.push(ch);return ch;
}};
for(const type of ['Audio','Instrument','MIDI','Sampler','Group','FX','VCA','Output'])zone['include'+type+'Channels']=()=>zone;
page.mHostAccess.mMixConsole={makeMixerBankZone:()=>zone};
vm.runInNewContext(fs.readFileSync('Codex_StudioBridge.js','utf8'),ctx);
function send(op,more={}){
const id='abcde12345f60001',msg=JSON.stringify({op,id,...more}).replace(/[^\x20-\x7e]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'));
packet=null;input.mOnSysex({},[240,125,...Buffer.from('CB14?'+msg),247]);
assert(packet&&packet.slice(1,-1).every(b=>b<128));assert.equal(packet[0],240);assert.equal(packet.at(-1),247);
const s=Buffer.from(packet.slice(2,-1)).toString();assert(s.startsWith('CB14!'+id));return JSON.parse(s.slice(21));
}
assert(send('play').error);
page.mOnActivate({},{});tr.mValue.mRecord.mOnProcessValueChange({},{},0);
tr.mValue.mStart.mOnProcessValueChange({},{},0);
tr.mTimeDisplay.mOnChangeTempoBPM({},{},92.5);
chan.mOnTitleChange({}, {},'钢琴 1');
assert.equal(send('status').state.track,'钢琴 1');assert.equal(send('status').state.tempo,92.5);
assert(send('set',{key:'mute',track:'Other',value:1}).error);
assert.equal(send('set',{key:'mute',track:'钢琴 1',value:1}).state.mute,1);
assert(!send('import').error);assert.equal(imp,1);
assert.equal(strips.length,160);
const first=strips[0];
first.mOnTitleChange({},{},'曲笛');
first.mInstrumentPluginSlot.mOnChangePluginIdentity({},{},'Flute','Vendor','1','VST');
first.mValue.mSolo.mOnProcessValueChange({},{},0);
assert.equal(send('snapshot',{offset:0}).state.channels[0].instrument[0],'Flute');
assert(send('strip',{slot:0,track:'Wrong',key:'solo',value:1}).error);
assert(!send('strip',{slot:0,track:'曲笛',key:'solo',value:1}).error);
assert.equal(send('snapshot',{offset:0}).state.channels[0].solo,1);
const cursor=tr.mTimeDisplay.mPrimary.mTransportLocator;
cursor.mOnChange({}, {}, '0:00:01.000','秒');
cursor.setTime=(m,t)=>cursor.mOnChange({},m,t,'秒');
assert.equal(send('seek',{unit:'秒',time:'0:00:02.000'}).state.position[0],'0:00:02.000');
const begin={token:'a'.repeat(32),slot:0,uid:'test-uid',track:'曲笛',start:2000,limit:7000};
const hostValue=(key,value)=>tr.mValue['m'+key].mOnProcessValueChange({},{},value);
hostValue('Stop',1);hostValue('CycleActive',0);hostValue('MetronomeActive',0);
chan.mOnTitleChange({}, {},'曲笛');
for(const prop of ['Selected','RecordEnable','Mute'])first.mValue['m'+prop].mOnProcessValueChange({},{},prop==='Mute'?0:1);
assert(send('startTake',{...begin,uid:'mismatch'}).error);
assert(send('startTake',{...begin,start:0}).error);
strips[1].mOnTitleChange({},{},'other');
strips[1].mValue.mRecordEnable.mOnProcessValueChange({},{},1);
assert.equal(send('startTake',begin).error,'extra_armed_channel');
strips[1].mValue.mRecordEnable.mOnProcessValueChange({},{},0);
let stops=0;
ctx.beginRecording.setProcessValue=(d,v)=>{if(v===1){hostValue('Record',0);hostValue('Record',1)}};
ctx.ctl.stopped.setProcessValue=(d,v)=>{if(v===1){stops++;hostValue('Record',0)}};
assert.equal(send('startTake',begin).state.takeId,begin.token);
assert(send('finishTake',{token:'b'.repeat(32)}).error);
assert.equal(stops,0);
assert.equal(send('finishTake',begin).state.recording,0);
assert.equal(stops,1);
assert(!send('startTake',begin).error);
cursor.mOnChange({}, {},'0:00:07.010','秒');page.mOnIdle({},{});
assert.equal(stops,2);
assert(send('finishTake',begin).error);
console.log('Take UID, multiple arms, time limits, owner and auto-stop passed');
tr.mValue.mRecord.mOnProcessValueChange({},{},1);assert(send('stop').error);
assert(send('seek',{unit:'秒',time:'0:00:03.000'}).error);
assert(send('strip',{slot:0,track:'曲笛',key:'solo',value:0}).error);
assert(send('play').error);assert(send('import').error);
console.log('Mock API: SysEx nonce, UTF-16 escaping, track guard, record lock and import action passed');
// Simulate Direct Access. None of the insert or parameter writes below reach a DAW.
hostValue('Record',0);
chan.getUniqueIDString=()=> 'test-uid';
const writes=[],loading=[],removed=[];
let locked=false,level=.5;
const manager={
 getNumberOfPluginCollections:()=>1,getIndexOfActivePluginCollection:()=>0,
 getPluginCollectionByIndex:()=>({mName:'Default',mEntries:[
  {mPluginName:'Delay',mPluginUID:'fx1',mPluginVendor:'Local'},
  {mPluginName:'Pipa',mPluginUID:'ins1',mPluginVendor:'Local'}]}),
 trySetSlotPlugin:(m,id,uid)=>{loading.push([id,uid]);return true},
 resetSlotPlugin:(m,id)=>removed.push(id)
};
ctx.direct={mPluginManager:manager,
 getNumberOfChildObjects:(m,id)=>id===102?0:1,getChildObjectID:(m,id)=>id+100,
 getNumberOfParameters:()=>300,getParameterTagByIndex:(m,id,i)=>i+1000,
 getParameterTitle:(m,id,tag)=>tag===1281?'Output Level':'参数 '+tag,
 getParameterProcessValue:()=>level,getParameterDisplayValue:()=>level*100+'%',
 getParameterDisplayUnits:()=>'',isParameterAutomatable:()=>true,getParameterEditLockState:()=>locked,
 setParameterProcessValue:(m,id,tag,v)=>{writes.push([id,tag,v]);level=v}
};
for(let i=0;i<3;i++){
 const slot={getRuntimeID:()=>100+i,mBypass:hp(),mEdit:hp(),mAutomationWrite:hp()};
 ctx.connectSlot(i,slot);
 slot.mOnChangePluginIdentity({}, {},['Flute','Delay',''][i],'Local','1','VST');
 for(const value of [slot.mBypass,slot.mEdit,slot.mAutomationWrite])value.mOnProcessValueChange({},{},0);
}
const selected={slot:0,uid:'test-uid',track:'曲笛',index:1,object:101,name:'Delay'};
const rack=(action,opts={})=>send('rack',{...selected,action,...opts});
assert.equal(rack('chain').state.slots.length,3);
assert.match(rack('params',{uid:'other'}).error,/selected_track_mismatch/);
assert.match(rack('params',{object:0}).error,/plugin_changed/);
assert.match(rack('params',{node:200}).error,/plugin_child_changed/);
assert.match(rack('params',{limit:13}).error,/invalid_page/);
const query=rack('params',{query:'level'}).state;
assert.equal(query.next,256);assert.equal(query.parameters.length,0);
assert.equal(rack('params',{offset:query.next,query:'LEVEL'}).state.parameters[0].tag,1281);
const change={node:201,title:'Output Level',offset:281,tag:1281,value:.3,expected:.5};
for(const wrong of [{tag:0},{node:200},{title:'Gain'},{value:1.1},{expected:.4}])assert(rack('set',{...change,...wrong}).error);
locked=true;assert(rack('set',change).error);locked=false;
ctx.racks[1].write=1;
assert(rack('set',change).error);
assert(rack('bypass',{value:1,expected:0}).error);
ctx.racks[1].write=0;
hostValue('Start',1);assert(rack('set',change).error);hostValue('Start',0);
hostValue('Record',1);assert(rack('set',change).error);hostValue('Record',0);
assert.equal(writes.length,0);
assert.equal(rack('set',change).state.previous.value,.5);
assert.deepEqual(writes,[[201,1281,.3]]);
assert(rack('set',change).error);
assert.equal(rack('bypass',{value:1,expected:0}).state.requested,true);
assert.equal(rack('info').state.bypass,1);
assert(rack('bypass',{value:1,expected:0}).error);
assert.equal(rack('list',{query:'PIPA'}).state.plugins[0].pluginUID,'ins1');
assert(rack('load',{pluginUID:'fx1'}).error);
assert(rack('load',{index:2,object:102,pluginUID:'incorrect'}).error);
assert(rack('load',{index:2,object:102,pluginUID:'fx1'}).state.requested);
const swap={index:0,object:100,node:200,previous:'Flute',name:'Pipa',pluginUID:'ins1'};
assert(rack('load',swap).error);
assert(rack('load',{...swap,node:201,confirm:true}).error);
assert(rack('load',{...swap,confirm:true}).state.requested);
assert.deepEqual(loading,[[102,'fx1'],[100,'ins1']]);
assert(rack('remove',{node:201}).error);
assert(rack('remove',{node:205,confirm:true}).error);
assert(rack('remove',{node:201,confirm:true}).state.requested);
assert.deepEqual(removed,[101]);
console.log('Direct Access: selected object, paging, locked/stale values, automation, bypass, insert, replace and remove passed');
const call=(i,name,params)=>({id:i,jsonrpc:'2.0',method:name,params});
const req=[call(1,'initialize',{protocolVersion:'2025-06-18'}),{jsonrpc:'2.0',method:'notifications/initialized'},call(2,'tools/list',{}),call(3,'tools/call',{name:'cubase_diagnostics'}),call(4,'tools/call',{name:'cubase_midi_create',arguments:{bpm:90,notes:[[0,1,60,80],[0.5,1,60,80]]}}),call(5,'tools/call',{name:'cubase_transport',arguments:{action:'nonsense'}}),call(6,'ping',{})];
const replies=cp.execFileSync(process.argv[2]||'.\\CubaseMCP.exe',{input:req.map(x=>JSON.stringify(x)).join('\n')+'\n',encoding:'utf8',timeout:10000}).trim().split(/\r?\n/).map(x=>JSON.parse(x));
assert.equal(replies.length,6);assert.equal(replies[0].result.protocolVersion,'2025-06-18');assert.equal(replies[0].result.serverInfo.version,'3.0.0');
const allTools=replies[1].result.tools;
assert.equal(allTools.length,36);assert.equal(new Set(allTools.map(t=>t.name)).size,36);
for(const {inputSchema:s} of allTools){
 assert.equal(s.additionalProperties,false);
 for(const field of s.required)assert(Object.hasOwn(s.properties,field));
}
assert(!replies[2].result.isError);assert(replies[3].result.isError);assert(replies[4].result.isError);assert.deepEqual(replies[5].result,{});
console.log('stdio handshake, 36 tool schemas, notification, invalid MIDI, refused transport, ping passed');
// Generate a test fixture with the server under test. No session MIDI is needed.
const path=require('node:path');
const program=path.resolve(process.argv[2]||'CubaseMCP.exe');
const fixture=call(1,'tools/call',{name:'cubase_midi_create',arguments:{
  bpm:92.5,notes:[[0,1,60,80],[1,0.5,67,64],[2,1,64,78]]
}});
const created=JSON.parse(cp.execFileSync(program,{
  input:JSON.stringify(fixture)+'\n',encoding:'utf8',timeout:10000
})).result;
assert.equal(created.isError,false,created.content[0].text);
const midiPath=JSON.parse(created.content[0].text).path;
const file=path.basename(midiPath);
assert.equal(path.dirname(midiPath),path.join(path.dirname(program),'MIDI'));
assert.match(file,/^Sketch_\d{8}_\d{6}_[0-9a-f]{6}\.mid$/);
const midi=fs.readFileSync(midiPath);
assert.equal(midi.toString('ascii',0,4),'MThd');assert.equal(midi.readUInt16BE(12),480);assert.equal(midi.readUInt32BE(18),midi.length-22);assert.equal(midi.subarray(-3).toString('hex'),'ff2f00');assert(Math.abs(60e6/midi.readUIntBE(26,3)-92.5)<.001)
console.log('SMF valid, 480 PPQ, 92.5 BPM');
const timed={track:'test',slot:0,channel:1,notes:[[0,1,60,80]],input_confirmed:true,start_seconds:5};
const cases=[
 ['take_listen',{...timed,mode:'record',uid:'test-uid'}],
 ['take_listen',{...timed,mode:'preview',uid:'test-uid',input_confirmed:false}],
 ['midi_perform',timed],
 ['midi_perform',{...timed,during_recording:true,offset_ms:51}],
 ['midi_perform',{...timed,during_recording:true,bar:3}],
 ['midi_read',{file,track:0}],
 ['midi_diff',{before:file,after:file}],
 ['midi_read',{file:'../work/file.mid'}],
 ['listen',{seconds:0}],
 ['midi_perform',{track:'test',slot:0,channel:1,notes:[[0,1,60,80]],input_confirmed:false}]
];
const payload=cases.map(([name,args],i)=>JSON.stringify(call(i+1,'tools/call',{name:'cubase_'+name,arguments:args}))).join('\n')+'\n';
const out=cp.execFileSync(process.argv[2]||'.\\CubaseMCP.exe',{input:payload,encoding:'utf8',timeout:10000}).trim().split(/\r?\n/).map(x=>JSON.parse(x).result);
assert.match(out.shift().content[0].text,/range_confirmed/);
assert.match(out.shift().content[0].text,/input_confirmed/);
assert.match(out.shift().content[0].text,/running recording/);
assert.match(out.shift().content[0].text,/Offset requires/);
assert.match(out.shift().content[0].text,/Choose bar/);
assert.deepEqual(out.map(x=>x.isError),[false,false,true,true,true]);
assert(JSON.parse(out[0].content[0].text).events.some(e=>e[1]===9&&e[5]>0));
assert.deepEqual(JSON.parse(out[1].content[0].text).changes,[]);
console.log('Mixer, seek, MIDI read/diff, path, capture duration and routing guards passed');
// No live DAW calls. Invalid requests must fail before the transport check.
const localCases=[
 ['instrument_catalog',{}],
 ['preset_search',{extension:'nki',query:'Elysium Harp',limit:1}],
 ['preset_search',{extension:'mcp',limit:1}],
 ['preset_search',{limit:101}],
 ['instrument_catalog',{refresh:true,roots:[]}],
 ['fx_insert',{...selected,pluginUID:'demo',action:'load'}],
 ['fx_remove',{...selected,confirm:true}],
 ['fx_set',{...selected,node:201,parameter:1,tag:42,title:'Gain',value:.3}],
 ['instrument_audition',{...selected,mode:'record',channel:1,input_confirmed:true,notes:[[0,1,60,80]]}]
];
const batch=localCases.map(([tool,args],i)=>JSON.stringify(call(i+1,'tools/call',{name:'cubase_'+tool,arguments:args}))).join('\n')+'\n';
const checked=cp.execFileSync(process.argv[2]||'.\\CubaseMCP.exe',{input:batch,encoding:'utf8',timeout:20000}).trim().split(/\r?\n/).map(x=>JSON.parse(x).result);
assert.deepEqual(checked.map(x=>x.isError),[false,false,false,true,true,true,true,true,true]);
const [inventory,harp,preset]=checked.slice(0,3).map(x=>JSON.parse(x.content[0].text));
assert.equal(inventory.total,Object.values(inventory.formats).reduce((s,v)=>s+v,0));
assert.equal(inventory.files+(inventory.formats.mcp||0),inventory.total);
assert.equal(harp.presets.length,Math.min(1,harp.total));
if(harp.total)assert.match(harp.presets[0].file,/\.nki$/i);
if(preset.total)assert.match(preset.presets[0].id,/^[a-f0-9]{32}$/);
for(const [i,re] of [[3,/limit/],[4,/folders/],[5,/Unexpected argument/],[6,/node/],[7,/expected/],[8,/Unexpected argument/]])assert.match(checked[i].content[0].text,re);
console.log('Catalog search, pagination, format totals, preset IDs, invalid arguments and preview-only guard passed');
