using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.IO;
using System.Threading;
using System.Globalization;
using Map=System.Collections.Generic.Dictionary<string,object>;

partial class Server {
 // All live actions except AddTrack address the currently selected, identified channel.
 const string Addr="slot,track,uid";
 const string Guard=" Selected channel only. Use slot, track name and uid from a fresh project_snapshot. Stop first.";
 static readonly Dictionary<string,object> Studio=DefineStudio();
 static object[] StudioTools(){return Studio.Values.ToArray();}
 static Dictionary<string,object> DefineStudio(){
  var t=new Dictionary<string,object>();
  Action<string,string,string,string> add=(name,help,fields,mandatory)=>{
    string full="cubase_"+name;
    t.Add(full,Tool(full,help,fields,mandatory));
  };
  string addr=Fields("slot:integer","track:string","uid:string");
  string rack=addr+","+Fields("index:integer");
  string target=rack+","+Fields("object:integer","name:string");
  string paging=Fields("offset:integer","limit:integer");
  string lists=addr+","+paging+","+Fields("query:string","live:boolean");
  string settings=target+","+Fields("node:integer","parameter:integer","tag:integer","title:string","expected:number","value:number");
  string paramHelp=" Read current page before editing. Parameter value is normalized 0..1. Echo node, parameter (index), tag, title and expected old value.";
  string required=Addr+",index,object,name";
  string setRequired=required+",node,parameter,tag,title,expected,value";
  string preset=target+","+Fields("file:string","confirm:boolean","id:string");
  add("instrument_list","List local instrument candidates or use live=true for host-approved slot UIDs on a selected instrument channel.",lists,"");
  add("fx_list","List local effects, or live=true for Cubase's real insert menu. Optional index 1..16.",lists+","+Fields("index:integer"),"");
  add("instrument_catalog","Index local preset files under explicit library roots or read inventory. No plug-in loading or external access.",
    Fields("refresh:boolean")+@", ""roots"":{""type"":""array"",""items"":{""type"":""string""},""maxItems"":80}","");
  add("preset_search","Search indexed local preset paths. Filter by extension, e.g. nki, vstpreset, nksf. Files are candidates only.",paging+","+Fields("query:string","extension:string"),"");
  add("instrument_create","Request Cubase Add Instrument Track dialog. Confirm with UI, check new channel with project_snapshot. Never auto-confirm dialogs.",Fields("confirm:boolean"),"confirm");
  add("instrument_info","Read selected instrument, its runtime object, vendor, version and editor state. No internal patch inference."+Guard,addr,Addr);
  add("fx_chain","Read instrument (index 0) plus inserts (1..16) with identities, bypass, editor and write state."+Guard,addr,Addr);
  add("instrument_load","Load index 0 by live name + pluginUID and current slot object. To deliberately replace a synth, include previous name, previous node and confirm=true. Re-read snapshot after renaming."+Guard,
    target+","+Fields("pluginUID:string","previous:string","node:integer","confirm:boolean"),required+",pluginUID");
  add("fx_insert","Fill EMPTY insert only. Use exact name and pluginUID from live fx_list, object from chain. Index 1..16."+Guard,
    target+","+Fields("pluginUID:string"),required+",pluginUID");
  add("fx_remove","Discard only the verified insert and its settings. Requires explicit confirm=true plus current child node from fx_parameters."+Guard,target+","+Fields("node:integer","confirm:boolean"),required+",node,confirm");
  add("fx_bypass","Set insert bypass at index 1..16. Value 1=bypassed, 0=active. Echo expected current flag."+Guard,target+","+Fields("value:integer","expected:integer"),required+",value,expected");
  add("plugin_editor","Open (value 1) or close (0) the editor. Echo expected current flag. Index 0=instrument, 1..16=inserts."+Guard,target+","+Fields("value:integer","expected:integer"),required+",value,expected");
  foreach(string k in new[]{"plugin_parameters","fx_parameters"})
    add(k,"Page through exposed parameters. "+(k=="fx_parameters"?"Index 1..16=inserts.":"Index 0=instrument, 1..16=inserts.")+" Optional child node. Offset zero-based, limit 1..12. Optional query searches up to 256 titles per page, continue at next."+Guard,target+","+Fields("node:integer","query:string")+","+paging,required);
  foreach(string k in new[]{"plugin_set","fx_set"})
    add(k,"Set one exposed parameter, verify and return previous value."+paramHelp+Guard,settings,setRequired);
  foreach(string k in new[]{"preset_load","fx_preset"})
    add(k,"Apply a saved MCP parameter preset by id with confirm=true. For indexed native files use file: opens verified editor for UI loading, does NOT claim loaded."+Guard,preset,required);
  add("preset_save","Save named subset of host parameters as a local MCP preset. Does not save samples or private plug-in state."+Guard,
    target+","+Fields("label:string")+@", ""parameters"":{""type"":""array"",""items"":{""type"":""integer""},""minItems"":1,""maxItems"":64}",required+",label,parameters");
  var preview=Fields("track:string","slot:integer","uid:string","channel:integer","input_confirmed:boolean","tail:integer")
   +@", ""notes"":{""type"":""array"",""items"":{""type"":""array"",""items"":{""type"":""number""},""minItems"":4,""maxItems"":4}}, ""cc"":{""type"":""array"",""items"":{""type"":""array"",""items"":{""type"":""number""},""minItems"":3,""maxItems"":3}}";
  add("instrument_audition","Preview only. Use current instrument object and name from instrument_info. Confirm exclusive input on the only armed instrument including hidden tracks. Notes [beat,duration,pitch,velocity], CC [beat,controller,value]. Returns MOTU WAV. No timeline recording."+Guard,preview+","+Fields("object:integer","name:string","node:integer"),Addr+",object,name,channel,input_confirmed,notes");
  add("fx_compare","A/B via MOTU. Supply seconds for playback OR notes, channel and input_confirmed for stopped preview. Returns raw and RMS-matched pairs. Safe monitoring level, cycle and automation write off."+Guard,
    preview+","+Fields("index:integer","object:integer","name:string","seconds:integer","start_seconds:number","confirm:boolean"),required+",confirm");
  return t;
 }
 static string TextArg(Map a,string key){
  object v;if(!a.TryGetValue(key,out v)||!(v is string)||String.IsNullOrWhiteSpace((string)v)||((string)v).Length>360)throw new Exception("Expected "+key);
  return (string)v;
 }
 static int OptInt(Map a,string k,int def,int min,int max){return a.ContainsKey(k)?IntArg(a,k,min,max):def;}
 static string OptText(Map a,string k){return a.ContainsKey(k)?TextArg(a,k):"";}
 static Map[] Maps(object value){return ((IEnumerable)value).Cast<Map>().ToArray();}
 static string[] Identity(Map info){
  object id;if(!info.TryGetValue("identity",out id)||id==null)throw new Exception("Unknown plugin identity");
  return ((IEnumerable)id).Cast<string>().ToArray();
 }
 static Map Rack(Map a,string action){
  var r=new Map{{"op","rack"},{"action",action}};
  if(action!="create"){
   r["slot"]=IntArg(a,"slot",0,159);r["track"]=TextArg(a,"track");r["uid"]=TextArg(a,"uid");
   r["index"]=OptInt(a,"index",0,0,16);
  }
  // Never pass arbitrary client keys (especially action or op) through the bridge.
  foreach(var k in new[]{"object","name","node","expected","value","offset","limit","query","pluginUID","previous","title","tag","confirm"})
   if(a.ContainsKey(k))r[k]=a[k];
  return Cable.Request(r);
 }
 static Map VerifySlot(Map a){
  var info=Rack(a,"info");
  if(!Equals(info["object"],a["object"])||Identity(info)[0]!=TextArg(a,"name"))throw new Exception("Plugin changed. Refresh fx_chain.");
  return info;
 }
 static Map ReadParams(Map a,int offset,int limit){
  var r=new Map(a){{"offset",offset},{"limit",limit}};
  return Rack(r,"params");
 }
 static Map WaitSlot(Map a,Func<Map,bool> check){
  for(int n=0;n<15;n++){
   Thread.Sleep(n==0?100:180);
   Map now=Rack(a,"info");
   if(check(now))return now;
  }
  throw new Exception("No matching readback. Check fx_chain before retrying; change may have occurred.");
 }
 static object SwitchRack(Map a,string key){
  int expected=IntArg(a,"expected",0,1),value=IntArg(a,"value",0,1);
  var before=VerifySlot(a);
  if(!Equals(before[key],expected))throw new Exception("Control differs from expected");
  if(expected==value)return new {changed=false,after=before};
  Rack(a,key);
  var after=WaitSlot(a,x=>Equals(x["object"],a["object"])&&Identity(x)[0]==(string)a["name"]&&Equals(x[key],value));
  return new {changed=true,before,after};
 }
 static object SetPlugin(Map a){
  int index=IntArg(a,"parameter",0,1000000);
  double value=Number(a["value"]),old=Number(a["expected"]);
  if(!(value>=0&&value<=1&&old>=0&&old<=1))throw new Exception("Expected normalized values in [0,1]");
  var r=new Map(a);r["offset"]=index;r["limit"]=1;
  TextArg(r,"title");IntArg(r,"node",0,int.MaxValue);
  var before=Rack(r,"set");
  Map p=null;
  for(int n=0;n<6;n++){
   Thread.Sleep(80);
   p=Maps(Rack(r,"params")["parameters"]).Single();
   if(!Equals(p["tag"],a["tag"])||!Equals(p["title"],a["title"]))throw new Exception("Parameter changed after write");
   if(Math.Abs(Number(p["value"])-value)<0.00001)break;
  }
  return new {previous=before["previous"],requested=value,actual=p,verified=Math.Abs(Number(p["value"])-value)<0.00001};
 }
 static void CheckStudioArgs(string tool,Map a){
  var schema=(Map)Parse(js.Serialize(Studio["cubase_"+tool]))["inputSchema"];
  var props=(Map)schema["properties"];
  foreach(string k in (IEnumerable)schema["required"])if(!a.ContainsKey(k))throw new Exception("Missing "+k);
  foreach(var kv in a){
   if(!props.ContainsKey(kv.Key))throw new Exception("Unexpected argument "+kv.Key);
   string type=(string)((Map)props[kv.Key])["type"];
   object v=kv.Value;
   if(type=="string"){TextArg(a,kv.Key);continue;}
   if(type=="integer"){IntArg(a,kv.Key,int.MinValue,int.MaxValue);continue;}
   if(type=="number"){Number(v);continue;}
   if((type=="boolean"&&v is bool)||(type=="array"&&v is IList))continue;
   throw new Exception("Expected "+type+" for "+kv.Key);
  }
 }
 static object StudioCall(string tool,Map a){
  CheckStudioArgs(tool,a);
  if(tool=="instrument_catalog"||tool=="preset_search")return CatalogCall(tool,a);
  bool list=tool=="fx_list"||tool=="instrument_list";
  if(list&&!Equals(Get(a,"live"),true))return LocalPlugins(a,tool=="fx_list");
  using(var gate=new Mutex(false,@"Local\CodexStudioPluginAccess")){
   bool held=false;
   try{
    try{held=gate.WaitOne(0);}catch(AbandonedMutexException){held=true;}
    if(!held)throw new Exception("Another Studio operation in progress");
    var s=Idle();
    if(!Equals(s["bridge"],4)||!Equals(Get(s,"racks"),17))throw new Exception("Refresh StudioBridge 4 in MIDI Remote. "+Get(s,"setupError"));
    if(tool=="instrument_create"){RequireFlag(a,"confirm");return Rack(a,"create");}
    if(tool=="instrument_audition"){
     IntArg(a,"object",0,int.MaxValue);
     var args=new Map(a);args["mode"]="preview";args["index"]=0;
     VerifySlot(args);
     args["auditionObject"]=a["object"];return TakeListen(args);
    }
    if(tool=="instrument_info"){a["index"]=0;return Rack(a,"info");}
    if(tool=="fx_chain")return Rack(a,"chain");
    if(list){
     a["index"]=tool=="fx_list"?OptInt(a,"index",1,1,16):0;
     a["limit"]=OptInt(a,"limit",6,1,12);a["offset"]=OptInt(a,"offset",0,0,100000);
     return Rack(a,"list");
    }
    int index=IntArg(a,"index",tool.StartsWith("fx_")?1:0,tool=="instrument_load"?0:16);
    TextArg(a,"name");IntArg(a,"object",0,int.MaxValue);
    if(tool=="fx_insert"||tool=="instrument_load"){
      TextArg(a,"pluginUID");
      var before=Rack(a,"info");
      if(!Equals(before["object"],a["object"]))throw new Exception("Slot changed");
      if(Identity(before)[0]!=""){
       if(index!=0||Identity(before)[0]!=OptText(a,"previous"))throw new Exception("Destination not empty or changed");
       RequireFlag(a,"confirm");IntArg(a,"node",0,int.MaxValue);
      }
      Rack(a,"load");
      return WaitSlot(a,x=>Equals(x["object"],before["object"])&&Identity(x)[0]==(string)a["name"]);
    }
    if(tool=="fx_remove"){
     RequireFlag(a,"confirm");
     var p=ReadParams(a,0,1);
     if(!Equals(p["node"],a["node"]))throw new Exception("Effect instance changed");
     Rack(a,"remove");
     return WaitSlot(a,x=>Equals(x["object"],a["object"])&&Identity(x)[0]=="");
    }
    if(tool=="fx_bypass"||tool=="plugin_editor")return SwitchRack(a,tool=="fx_bypass"?"bypass":"editor");
    if(tool=="plugin_parameters"||tool=="fx_parameters"){
      a["offset"]=OptInt(a,"offset",0,0,1000000);a["limit"]=OptInt(a,"limit",6,1,12);
      return Rack(a,"params");
    }
    if(tool=="plugin_set"||tool=="fx_set")return SetPlugin(a);
    if(tool=="fx_compare")return CompareFx(a,s);
    return PresetCall(tool,a);
   }finally{if(held)gate.ReleaseMutex();}
  }
 }
 static object Get(Map a,string k){object v;return a.TryGetValue(k,out v)?v:null;}
 static object CompareFx(Map a,Map state){
  RequireFlag(a,"confirm");
  bool preview=a.ContainsKey("notes");
  if(preview&&(a.ContainsKey("seconds")||a.ContainsKey("start_seconds")))throw new Exception("Choose preview notes or timeline seconds");
  if(preview){
   RequireFlag(a,"input_confirmed");
   IntArg(a,"channel",1,16);
   TakeTarget(a,state);
  }else if(a.ContainsKey("cc")||a.ContainsKey("channel")||a.ContainsKey("input_confirmed"))throw new Exception("For a MIDI preview supply notes");
  int seconds=preview?0:IntArg(a,"seconds",2,45),tail=OptInt(a,"tail",2,0,preview?4:5);
  if(!Equals(state["cycle"],0))throw new Exception("Disable cycle");
  double original=Seconds(Position(state)[0]);
  double start=a.ContainsKey("start_seconds")?Target(a,state):original;
  var before=VerifySlot(a);
  if(!Equals(before["write"],0))throw new Exception("Disable automation write");
  int previous=IntArg(before,"bypass",0,1),current=previous;
  var opts=new Map{{"seconds",seconds},{"start_seconds",start},{"tail",tail}};
  Action<int> mode=delegate(int next){
   var r=new Map(a);r["expected"]=current;r["value"]=next;
   SwitchRack(r,"bypass");current=next;
  };
  var audition=new Map(a);audition["mode"]="preview";audition["tail"]=tail;
  if(preview)audition["auditionObject"]=a["object"];
  Func<object> capture=()=>preview?TakeListen(audition):Listen(opts);
  object dry=null,wet=null;
  try{
   mode(1);Thread.Sleep(350);dry=capture();
   if(!Equals(VerifySlot(a)["bypass"],1))throw new Exception("Bypass changed during first playback");
   mode(0);Thread.Sleep(650);wet=capture();
   if(!Equals(VerifySlot(a)["bypass"],0))throw new Exception("Bypass changed during playback");
  }finally{
   var now=VerifySlot(a);
   if(!Equals(now["bypass"],previous)){
    current=IntArg(now,"bypass",0,1);mode(previous);
   }
   if(Math.Abs(Seconds(Position(Idle())[0])-original)>0.003)throw new Exception("Check transport cursor");
  }
  var pair=MatchAudio((string)Parse(js.Serialize(dry))["path"],(string)Parse(js.Serialize(wet))["path"]);
  return new {bypassed=dry,active=wet,restored=true,originalBypass=previous,matched=pair};
 }
 // MotuProbe writes a fixed-format stereo PCM16 WAV. Preserve both originals.
 static object MatchAudio(string dry,string wet){
  var audio=new[]{File.ReadAllBytes(dry),File.ReadAllBytes(wet)};
  var levels=new double[2];var peaks=new int[2];var gains=new double[2];
  var files=new string[2];
  for(int i=0;i<2;i++){
   var b=audio[i];double sum=0;
   if(b.Length<=44||BitConverter.ToInt32(b,40)!=b.Length-44)throw new Exception("Incomplete A/B WAV");
   for(int j=44;j<b.Length;j+=2){
    int v=BitConverter.ToInt16(b,j);sum+=(double)v*v;peaks[i]=Math.Max(peaks[i],Math.Abs(v));
   }
   levels[i]=Math.Sqrt(sum/((b.Length-44)/2));
  }
  for(int i=0;i<2;i++){
   var b=audio[i];gains[i]=levels.Min()/levels[i];
   for(int j=44;j<b.Length;j+=2){
    short s=(short)Math.Round(BitConverter.ToInt16(b,j)*gains[i]);
    b[j]=(byte)s;b[j+1]=(byte)(s>>8);
   }
   files[i]=Path.ChangeExtension(i==0?dry:wet,"rms.wav");
   using(var stream=new FileStream(files[i],FileMode.CreateNew))stream.Write(b,0,b.Length);
  }
  return new {bypassed=files[0],active=files[1],method="Stereo RMS over full clips incl tails; attenuation only, not LUFS",levels,peaks,gains,possibleClipping=peaks.Max()>=32767};
 }
 static string PresetDir {get{return Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"Presets");}}
 static Map Setting(Map a,Map page,Map param,double next){
  var r=new Map(a);
  r["node"]=page["node"];r["parameter"]=param["index"];r["tag"]=param["tag"];r["title"]=param["title"];r["expected"]=param["value"];r["value"]=next;
  return r;
 }
 static object PresetCall(string tool,Map a){
  Map info=VerifySlot(a);
  if(tool=="preset_save"){
   string label=TextArg(a,"label");
   var indices=((IEnumerable)a["parameters"]).Cast<object>().Select(x=>IntArg(new Map{{"p",x}},"p",0,1000000)).Distinct().ToArray();
   if(indices.Length<1||indices.Length>64)throw new Exception("Choose 1..64 parameters");
   var ps=new List<Map>();object node=null;
   foreach(var n in indices){
    var page=ReadParams(a,n,1);
    if(node!=null&&!Equals(node,page["node"]))throw new Exception("Plugin changed");
    node=page["node"];ps.Add(Maps(page["parameters"]).Single());
   }
   string id=Guid.NewGuid().ToString("N");
   var preset=new {id,label,identity=Identity(info),parameters=ps.ToArray()};
   Directory.CreateDirectory(PresetDir);
   using(var file=new StreamWriter(new FileStream(Path.Combine(PresetDir,id+".json"),FileMode.CreateNew)))file.Write(js.Serialize(preset));
   return preset;
  }
  if(a.ContainsKey("file")){
   if(a.ContainsKey("id"))throw new Exception("Choose file or id");
   return NativePreset(a,info);
  }
  string key=TextArg(a,"id");
  if(!System.Text.RegularExpressions.Regex.IsMatch(key,@"\A[a-f0-9]{32}\z"))throw new Exception("Invalid preset id");
  var saved=Parse(File.ReadAllText(Path.Combine(PresetDir,key+".json")));
  if(!Identity(saved).SequenceEqual(Identity(info)))throw new Exception("Preset belongs to another plug-in/version");
  var desired=Maps(saved["parameters"]);
  if(desired.Length<1||desired.Length>64)throw new Exception("Preset size invalid");
  var steps=new List<Map>();object child=null;
  foreach(Map p in desired){
   int n=IntArg(p,"index",0,1000000);
   var page=ReadParams(a,n,1);var now=Maps(page["parameters"]).Single();
   if(child!=null&&!Equals(child,page["node"]))throw new Exception("Plugin changed while checking preset");
   child=page["node"];
   if(!Equals(p["tag"],now["tag"])||!Equals(p["title"],now["title"]))throw new Exception("Mapping changed");
   double next=Number(p["value"]);if(!(next>=0&&next<=1))throw new Exception("Invalid normalized value");
   if(Math.Abs(Number(now["value"])-next)>0.00001)steps.Add(Setting(a,page,now,next));
  }
  if(!Equals(Get(a,"confirm"),true))return new {loaded=false,planned=steps};
  var changed=new List<Map>();
  foreach(var step in steps){
   try{
    var result=Parse(js.Serialize(SetPlugin(step)));
    if(!Equals(result["verified"],true))return new {loaded=false,changed,unverified=result,step};
    changed.Add(step);
   }catch(Exception e){return new {loaded=false,changed,failed=step,error=e.Message};}
  }
  try{
   foreach(Map p in desired){
    var page=ReadParams(a,IntArg(p,"index",0,1000000),1);var now=Maps(page["parameters"]).Single();
    if(!Equals(child,page["node"])||!Equals(p["tag"],now["tag"])||!Equals(p["title"],now["title"])||
       Math.Abs(Number(p["value"])-Number(now["value"]))>0.00001)return new {loaded=false,changed,expected=p,actual=now};
   }
  }catch(Exception e){return new {loaded=false,changed,error=e.Message};}
  return new {loaded=true,changed,verified=desired.Length};
 }
}
