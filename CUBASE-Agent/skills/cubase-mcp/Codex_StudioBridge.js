// Cubase 14/16 MIDI Remote. Keep the CB14 wire header for existing clients.
var api = require('midiremote_api_v1')
var driver = api.makeDeviceDriver('Codex', 'StudioBridge', 'Local')
var input = driver.mPorts.makeMidiInput('Bridge in')
var output = driver.mPorts.makeMidiOutput('Bridge out')
driver.makeDetectionUnit().detectPortPair(input,output)
  .expectInputNameEquals('Codex Bridge B').expectOutputNameEquals('Codex Bridge B')
var page = driver.mMapping.makePage('Cubase MCP')
var host = page.mHostAccess
var tr = host.mTransport
var chan = host.mTrackSelection.mMixerChannel
var state = {bridge:1, active:false, playing:null, recording:null, track:null, tempo:null}
var ctl = {}
function watch(name,hv,control){
  var c = control || driver.mSurface.makeCustomValueVariable(name)
  ctl[name] = c
  page.makeValueBinding(c,hv)
  hv.mOnProcessValueChange = function(d,m,v){state[name]=v}
}
function button(name,hv,x){
  var b=driver.mSurface.makeButton(x,0,1,1)
  b.setTypePush()
  watch(name,hv,b.mSurfaceValue)
}
button('playing',tr.mValue.mStart,0)
button('stopped',tr.mValue.mStop,1)
watch('recording',tr.mValue.mRecord)
var beginRecording=driver.mSurface.makeCustomValueVariable('StartOwnedRecording')
page.makeCommandBinding(beginRecording,'Transport','Record')
var take=null
function releaseTake(){take=null;state.takeId=''}
tr.mValue.mRecord.mOnProcessValueChange=function(d,m,v){
  state.recording=v
  if(take&&v===1)take.started=true
  if(take&&take.started&&v===0)releaseTake()
}
watch('cycle',tr.mValue.mCycleActive)
watch('click',tr.mValue.mMetronomeActive)
watch('volume',chan.mValue.mVolume)
watch('pan',chan.mValue.mPan)
watch('mute',chan.mValue.mMute)
watch('solo',chan.mValue.mSolo)
var imp=driver.mSurface.makeCustomValueVariable('ImportFile')
page.makeCommandBinding(imp,'File','Import MIDI File')
chan.mOnTitleChange=function(d,m,name){state.track=name}
tr.mTimeDisplay.mOnChangeTempoBPM=function(d,m,bpm){state.tempo=bpm}
function watchTime(name,t){t.mOnChange=function(d,m,v,unit){state[name]=[v,unit]}}
var primary=tr.mTimeDisplay.mPrimary
watchTime('position',primary.mTransportLocator)
watchTime('left',primary.mCycleLocatorLeft)
watchTime('right',primary.mCycleLocatorRight)
var mapping=null,bank=[],bankCtl=[]
if(tr.mTimeDisplay.mSecondary)watchTime('secondary',tr.mTimeDisplay.mSecondary.mTransportLocator)
function addStrip(zone,i){
  var ch=zone.makeMixerBankChannel(), row={slot:i,name:null}, controls={}
  bank.push(row);bankCtl.push(controls)
  ch.mOnTitleChange=function(d,m,title){
    row.name=title
    if(title&&ch.getUniqueIDString)row.uid=ch.getUniqueIDString(m)
  }
  if(ch.mInstrumentPluginSlot){
    ch.mInstrumentPluginSlot.mOnChangePluginIdentity=function(d,m,a,b,c,e){
      row.instrument=[a,b,c,e]
    }
  }
  function bind(key,hv){
    var v=driver.mSurface.makeCustomValueVariable('strip'+i+'_'+key)
    page.makeValueBinding(v,hv)
    hv.mOnProcessValueChange=function(d,m,x){row[key]=x}
    controls[key]=v
  }
  bind('selected',ch.mValue.mSelected)
  bind('armed',ch.mValue.mRecordEnable)
  bind('mute',ch.mValue.mMute)
  bind('solo',ch.mValue.mSolo)
}
if(host.mMixConsole){
  var zone=host.mMixConsole.makeMixerBankZone('Codex channels')
  zone.includeAudioChannels().includeInstrumentChannels().includeMIDIChannels().includeSamplerChannels().includeGroupChannels().includeFXChannels().includeVCAChannels().includeOutputChannels()
  for(var n=0;n<160;n++)addStrip(zone,n)
  state.bankSize=bank.length
}
state.bridge=4
releaseTake()
var racks=[],direct=null,createInstrument=null
function connectSlot(n,slot){
  var item={n:n,slot:slot,identity:null,controls:{}}
  racks[n]=item
  slot.mOnChangePluginIdentity=function(d,m,a,b,c,e){item.identity=[a,b,c,e]}
  function bindSlot(key,val){
    if(!val)return
    var v=driver.mSurface.makeCustomValueVariable('rack'+n+'_'+key)
    item.controls[key]=v
    page.makeValueBinding(v,val)
    val.mOnProcessValueChange=function(d,m,x){item[key]=x}
  }
  bindSlot('bypass',slot.mBypass)
  bindSlot('editor',slot.mEdit)
  bindSlot('write',slot.mAutomationWrite)
}
if(host.makeDirectAccess && chan.mInsertAndStripEffects){
  try{
    direct=host.makeDirectAccess(chan)
    connectSlot(0,chan.mInstrumentPluginSlot)
    for(var ix=1;ix<=16;ix++){
      var view=chan.mInsertAndStripEffects.makeInsertEffectViewer('Codex Insert '+ix)
      view.accessSlotAtIndex(ix-1)
      connectSlot(ix,view)
    }
    createInstrument=driver.mSurface.makeCustomValueVariable('AddInstrument')
    page.makeCommandBinding(createInstrument,'AddTrack','Instrument')
  }catch(setupError){state.setupError=String(setupError)}
}
page.mOnActivate=function(d,m){
  mapping=m;state.active=true;state.racks=racks.length
  try{if(direct)direct.activate(m)}catch(e){state.setupError=String(e)}
}
page.mOnDeactivate=function(d,m){
  mapping=null;state.active=false;releaseTake()
  if(direct)direct.deactivate(m)
}
function pulse(d,c){c.setProcessValue(d,1);c.setProcessValue(d,0)}
function cursorMs(){
  if(!state.position)return -1
  var p=state.position[0].replace(',','.').split(':')
  if(p.length!==3||p[2].indexOf('.')<0)return -1
  return Math.round((p[0]*3600+p[1]*60+Number(p[2]))*1000)
}
function stopTake(d){
  if(take&&state.recording===1&&state.active)pulse(d,ctl.stopped)
}
// A project-time limit also applies when the MCP client disconnects.
page.mOnIdle=function(d,m){
  if(take&&state.recording===1&&cursorMs()>=take.limit){
    take.limit=Infinity
    stopTake(d)
  }
}
function startTake(d,r){
  var row=bank[r.slot],i,now=cursorMs()
  if(take||state.playing!==0||state.stopped!==1||state.cycle!==0||state.click!==0)return 'transport_busy'
  if(!row||!row.uid||row.uid!==r.uid||row.name!==r.track||state.track!==r.track||row.selected!==1||row.armed!==1||row.mute!==0)return 'target_not_ready'
  if(now<0||typeof r.start!=='number'||Math.abs(now-r.start)>4||typeof r.limit!=='number'||r.limit-now<1000||r.limit-now>40000)return 'invalid_record_window'
  for(i=0;i<bank.length;i++)if(i!==r.slot&&bank[i].name&&bank[i].armed===1)return 'extra_armed_channel'
  if(!/^[0-9a-f]{32}$/.test(r.token))return 'invalid_take'
  take={limit:r.limit}
  state.takeId=r.token
  pulse(d,beginRecording)
  return ''
}
// All object IDs below are scoped to the current selection and mapping.
function requireRack(ok,message){if(!ok)throw Error(message)}
function describeNode(m,id){
  if(!(id>=0))return {id:-1}
  return {id:id,title:direct.getObjectTitle(m,id),type:direct.getObjectTypeName(m,id),
    children:direct.getNumberOfChildObjects(m,id),count:direct.getNumberOfParameters(m,id)}
}
function children(m,id){
  var result=[],count=id>=0?direct.getNumberOfChildObjects(m,id):0
  for(var i=0;i<Math.min(count,128);i++)result.push(direct.getChildObjectID(m,id,i))
  return result
}
function describeSlot(m,item){
  var id=item.slot.getRuntimeID(m)
  return {index:item.n,object:id,identity:item.identity,bypass:item.bypass,editor:item.editor,write:item.write}
}
function collection(m,id){
  var mgr=direct.mPluginManager
  requireRack(mgr&&id>=0,'plugin_manager_unavailable')
  var n=mgr.getNumberOfPluginCollections(m,id)
  requireRack(n>0,'no_collection_for_slot')
  var ix=mgr.getIndexOfActivePluginCollection(m,id)
  if(ix<0||ix>=n)ix=mgr.getIndexOfDefaultPluginCollection(m,id)
  if(ix<0||ix>=n)ix=0
  return mgr.getPluginCollectionByIndex(m,id,ix)
}
function rackRequest(d,r){
  var m=mapping, op=r.action, i, id, item, out=[], row=bank[r.slot]
  requireRack(m&&state.active&&state.playing===0&&state.stopped===1&&state.recording===0&&!take,'stop_transport_first')
  requireRack(direct && !state.setupError,'direct_access_unavailable')
  if(op==='create'){
    requireRack(createInstrument&&r.confirm===true,'confirm_new_track_dialog')
    pulse(d,createInstrument)
    return {dialogRequested:true,created:false}
  }
  requireRack(row&&row.name&&row.uid&&row.uid===r.uid&&row.name===r.track&&row.selected===1&&state.track===row.name&&chan.getUniqueIDString(m)===r.uid,'selected_track_mismatch')
  if(op==='chain'){
    for(i=0;i<racks.length;i++)out.push(describeSlot(m,racks[i]))
    return {track:row.name,uid:row.uid,slots:out}
  }
  item=racks[r.index]
  requireRack(item,'slot_unavailable')
  var info=describeSlot(m,item)
  id=info.object
  if(op==='info')return info
  var offset=r.offset||0,limit=r.limit||5
  requireRack(offset>=0&&offset%1===0&&limit>0&&limit<=12&&limit%1===0,'invalid_page')
  if(op==='inspect'){
    var parent=direct.getBaseObjectID(m)
    if(r.path)for(i=0;i<r.path.length;i++){
      parent=children(m,parent)[r.path[i]]
      requireRack(parent>=0,'invalid_node_path')
    }
    var nodes=children(m,parent)
    for(i=offset;i<Math.min(offset+limit,nodes.length);i++)out.push(describeNode(m,nodes[i]))
    return {root:describeNode(m,parent),slot:info,object:describeNode(m,id),nodes:out,offset:offset}
  }
  if(op==='list'||op==='load'){
    var list=collection(m,id),entries=list.mEntries,match=null,q=(r.query||'').toLowerCase(),total=0
    for(i=0;i<entries.length;i++){
      var x=entries[i]
      if(!x.mPluginUID||!x.mPluginName)continue
      if(x.mPluginUID===r.pluginUID&&x.mPluginName===r.name)match=x
      if(q&&(x.mPluginName+' '+x.mPluginVendor+' '+x.mSubCategories).toLowerCase().indexOf(q)<0)continue
      if(total++>=offset&&out.length<limit)out.push({name:x.mPluginName,vendor:x.mPluginVendor,version:x.mPluginVersion,format:x.mFormatVersion,pluginUID:x.mPluginUID,category:x.mSubCategories})
    }
    if(op==='list')return {collection:list.mName,plugins:out,total:total,offset:offset}
    requireRack(match&&info.identity&&r.object===id&&info.write===0,'unknown_plugin_or_changed_slot_or_automation_write')
    if(info.identity[0]!==''){
      var oldNodes=children(m,id)
      requireRack(item.n===0&&r.confirm===true&&r.previous===info.identity[0]&&r.previous!==r.name&&
        oldNodes.length===1&&r.node===oldNodes[0],'expected_empty_slot')
    }else requireRack(!r.previous&&children(m,id).length===0,'expected_empty_slot')
    requireRack(direct.mPluginManager.trySetSlotPlugin(m,id,match.mPluginUID,false),'host_rejected_plugin')
    return {requested:true}
  }
  requireRack(info.identity&&info.identity[0]&&r.name===info.identity[0]&&r.object===id,'plugin_changed')
  if(op==='remove'){
    var currentNodes=children(m,id)
    requireRack(r.index>0&&r.confirm===true&&info.write===0&&currentNodes.length===1&&r.node===currentNodes[0],'only_confirmed_unchanged_insert_removal')
    direct.mPluginManager.resetSlotPlugin(m,id)
    return {requested:true}
  }
  if(op==='bypass'||op==='editor'){
    requireRack((r.value===1||r.value===0)&&typeof info[op]==='number'&&info[op]===r.expected,'control_changed')
    requireRack(op==='editor'||info.write===0,'automation_write_enabled_or_unknown')
    if(info[op]!==r.value)item.controls[op].setProcessValue(d,r.value)
    return {requested:true}
  }
  requireRack(op==='params'||op==='set','invalid_rack_action')
  var ids=children(m,id)
  if(r.node!==undefined){
    requireRack(ids.indexOf(r.node)>=0,'plugin_child_changed')
    id=r.node
  }else if(ids.length===1)id=ids[0]
  else throw Error('inspect_plugin_children_first')
  requireRack(id>=0,'empty_slot')
  var count=direct.getNumberOfParameters(m,id)
  requireRack(op!=='set'||offset<count,'param_out_of_range')
  var filter=op==='params'?(r.query||'').toLowerCase():''
  for(i=offset;i<Math.min(count,offset+(filter?256:limit))&&out.length<limit;i++){
    var tag=direct.getParameterTagByIndex(m,id,i)
    var label=direct.getParameterTitle(m,id,tag,128)
    if(filter&&label.toLowerCase().indexOf(filter)<0)continue
    var p={index:i,tag:tag,title:label,
      value:direct.getParameterProcessValue(m,id,tag),display:direct.getParameterDisplayValue(m,id,tag),
      units:direct.getParameterDisplayUnits(m,id,tag),automatable:direct.isParameterAutomatable(m,id,tag)}
    if(op==='set'){
      requireRack(r.node===id&&r.tag===tag&&r.title===p.title&&info.write===0&&!direct.getParameterEditLockState(m,id,tag),'parameter_changed_or_locked')
      requireRack(typeof r.expected==='number'&&Math.abs(r.expected-p.value)<0.00001&&typeof r.value==='number'&&r.value>=0&&r.value<=1,'expected_current_normalized_value')
      direct.setParameterProcessValue(m,id,tag,r.value)
      return {requested:true,previous:p}
    }
    out.push(p)
  }
  return {plugin:info,node:id,count:count,offset:offset,next:i<count?i:null,parameters:out,children:ids.slice(0,24)}
}
function apply(d,r) {
  if(r.op==='status')return ''
  if(r.op==='snapshot')return state.active?'':'inactive'
  if(r.op==='finishTake'){
    if(!state.active||!take||state.takeId!==r.token)return 'not_own_take'
    if(state.recording===1)stopTake(d)
    else if(state.playing===0)releaseTake()
    return ''
  }
  if(!state.active || state.recording!==0)return 'inactive_or_record_state_unsafe'
  if(r.op==='startTake')return startTake(d,r)
  if(take)return 'take_pending'
  if(r.op==='seek'){
    var field=r.secondary?'secondary':'position'
    if(!mapping||state.playing!==0||!state[field]||state[field][1]!==r.unit||typeof r.time!=='string'||!/^[-0-9.:, ]{1,32}$/.test(r.time))return 'unsafe_seek'
    ;(r.secondary?tr.mTimeDisplay.mSecondary:primary).mTransportLocator.setTime(mapping,r.time)
  }else if(r.op==='strip'){
    var row=bank[r.slot]
    if(!row||!row.name||row.name!==r.track||state.playing!==0)return 'channel_changed_or_playing'
    if(['selected','mute','solo'].indexOf(r.key)<0||typeof row[r.key]!=='number'||(r.value!==0&&r.value!==1)||(r.key==='selected'&&r.value!==1))return 'invalid_strip'
    if(row[r.key]!==r.value)bankCtl[r.slot][r.key].setProcessValue(d,r.value)
  }else if(r.op==='play'||r.op==='stop'){
    if(state.playing===null)return 'unknown_transport'
    if((r.op==='play')!==(state.playing>0))pulse(d,r.op==='play'?ctl.playing:ctl.stopped)
  }else if(r.op==='import'){
    if(state.playing!==0)return 'stop_first'
    pulse(d,imp)
  }else if(r.op==='set'){
    if(['volume','pan','solo','mute','cycle','click'].indexOf(r.key)<0 || typeof r.value!=='number'||!(r.value>=0 && r.value<=1))return 'invalid_control'
    if(r.key!=='click' && r.key!=='cycle' && (!state.track || state.track!==r.track))return 'track_changed'
    if(state[r.key]!==r.value)ctl[r.key].setProcessValue(d,r.value)
  }else return 'unknown_request'
  return ''
}
input.mOnSysex=function(d,a){
  if(a.length<16 || a.length>2048 || a[0]!==240 || a[1]!==125 || a[a.length-1]!==247)return
  var s='',i
  for(i=2;i<a.length-1;i++)s+=String.fromCharCode(a[i])
  if(s.substr(0,5)!=='CB14?')return
  try {
    var r=JSON.parse(s.substr(5))
    if(!/^[a-f0-9]{16}$/.test(r.id))return
    var err=''
    var reply=state
    try {
      if(r.op==='rack')reply=rackRequest(d,r)
      else err=apply(d,r)
    }catch(e){err=String(e)}
    if(r.op==='snapshot'&&!err){
      if(typeof r.offset!=='number'||r.offset<0||r.offset>=bank.length||r.offset%4!==0)return
      reply={channels:bank.slice(r.offset,r.offset+4),size:bank.length}
    }
    var body='CB14!'+r.id+JSON.stringify({state:reply,error:err}).replace(/[^ -~]/g,function(c){return '\u005cu'+('0000'+c.charCodeAt(0).toString(16)).slice(-4)})
    if(body.length>7900)body='CB14!'+r.id+'{"state":{},"error":"response_too_large_use_smaller_page"}'
    var bytes=[240,125]
    for(i=0;i<body.length;i++)bytes.push(body.charCodeAt(i))
    bytes.push(247)
    output.sendMidi(d,bytes)
  }catch(e){console.log(String(e))}
}
