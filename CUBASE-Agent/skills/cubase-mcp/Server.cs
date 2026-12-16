using System;
using System.IO;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using System.Collections;
using System.Text;
using System.Threading;
using System.Linq;
using System.Diagnostics;
using Map=System.Collections.Generic.Dictionary<string,object>;
partial class Server {
 static JavaScriptSerializer js=new JavaScriptSerializer();
 static Map Parse(string s){return js.Deserialize<Map>(s);}
 static object Tool(string name,string description,string fields,string required){
  return new {name,description,inputSchema=new {type="object",properties=Parse("{"+fields+"}"),required=required.Split(new char[]{','},StringSplitOptions.RemoveEmptyEntries),additionalProperties=false}};
 }
 static object[] Tools(){
 return new object[]{
 Tool("cubase_midi_diff","Compare two exported .mid files by track index and channel events, including velocity, CC and note length. Requires same PPQ. No live access.",Fields("before:string","after:string"),"before,after"),
 Tool("cubase_notes_port","Create or locate the dedicated Windows MIDI Services pair Codex Notes A/B. Does not route tracks.","",""),
 Tool("cubase_take_listen","Preview on an armed instrument and capture MOTU, or record a NEW phrase then replay and capture. Verify isolated input, sole armed track, exact uid and blank range (2 s before through 2 s after phrase). Record starts/stops Cubase. Fixed tempo, seconds display, cycle/click off. Supply start_seconds OR bar and quarter_beats_per_bar. Max 18 seconds. Returns WAV path. Never retry a failed write blindly.",Fields("track:string","uid:string","slot:integer","channel:integer","input_confirmed:boolean","range_confirmed:boolean","tail:integer","offset_ms:number","start_seconds:number","bar:integer","quarter_beats_per_bar:integer")+@", ""mode"":{""type"":""string"",""enum"":[""preview"",""record""]}, ""notes"":{""type"":""array"",""items"":{""type"":""array"",""items"":{""type"":""number""},""minItems"":4,""maxItems"":4}}, ""cc"":{""type"":""array"",""items"":{""type"":""array"",""items"":{""type"":""number""},""minItems"":3,""maxItems"":3}}","mode,uid,track,slot,channel,input_confirmed,notes"),
 Tool("cubase_midi_perform","Live notes [beat,duration,pitch,velocity] and optional CC [beat,controller,value] from now at current tempo. Verify exclusive Codex Notes B routing to one selected armed track first. Stopped audition, or during_recording=true to feed an already recording take. Optional start_seconds or bar with quarter_beats_per_bar for active recording, constant tempo, zero offset, seconds display, cycle off. Target 4-20s ahead. Optional offset_ms -50..50, positive delays. Does not start recording or verify project writes.",Fields("track:string","slot:integer","channel:integer","input_confirmed:boolean","during_recording:boolean","offset_ms:number","start_seconds:number","bar:integer","quarter_beats_per_bar:integer")+@", ""notes"":{""type"":""array"",""items"":{""type"":""array"",""items"":{""type"":""number""},""minItems"":4,""maxItems"":4}}, ""cc"":{""type"":""array"",""items"":{""type"":""array"",""items"":{""type"":""number""},""minItems"":3,""maxItems"":3}}","track,slot,channel,input_confirmed,notes"),
 Tool("cubase_midi_read","Read exported .mid in MIDI or work by filename. Optional zero-based track and tick window. No live CPR access.",Fields("file:string","track:integer","from_tick:integer","to_tick:integer","offset:integer"),"file"),
 Tool("cubase_project_snapshot","Live MixConsole bank and transport. Slots may change. Does not enumerate folder tracks or MIDI parts.","",""),
 Tool("cubase_channel","Set selected=1, mute or solo on a stopped mixer channel. Verify slot and exact track name first.",Fields("slot:integer","track:string","key:string","value:integer"),"slot,track,key,value"),
 Tool("cubase_seek","Stopped, seconds display. Supply start_seconds OR 1-based bar and quarter_beats_per_bar for constant tempo, fixed meter, zero offset only.",Fields("start_seconds:number","bar:integer","quarter_beats_per_bar:integer"),""),
 Tool("cubase_listen","Play 2-45 seconds from cursor or start_seconds, or bar with quarter_beats_per_bar (constant tempo, fixed meter, zero offset). Cycle off, stopped, seconds display. Restore cursor. MOTU Loopback WAV path and per-second peaks. Tail 0-5 seconds.",Fields("seconds:integer","tail:integer","start_seconds:number","bar:integer","quarter_beats_per_bar:integer"),"seconds"),
 Tool("cubase_status","Live Cubase MIDI Remote state. Includes position, BPM, locators, selected track and transport when available.","",""),
 Tool("cubase_transport","Play or stop the active project. Requires a live status reply and checks the result.",@"""action"":{""type"":""string"",""enum"":[""play"",""stop""]}","action"),
 Tool("cubase_set","Set a normalized parameter. Specify the exact selected track for mixer controls. Toggle values must be 0 or 1.",@"""key"":{""type"":""string"",""enum"":[""mute"",""solo"",""volume"",""pan"",""cycle"",""click""]},""value"":{""type"":""number"",""minimum"":0,""maximum"":1},""track"":{""type"":""string""}","key,value"),
 Tool("cubase_diagnostics","Check dedicated virtual MIDI endpoints and report visible Cubase process memory. Does not measure ASIO load.","",""),
 Tool("cubase_midi_create","Write a new type 0 MIDI file under the local MIDI folder. Each note is [startBeat,durationBeats,pitch,velocity], beats start at zero. Does not modify Cubase.",@"""bpm"":{""type"":""number"",""minimum"":10,""maximum"":500},""notes"":{""type"":""array"",""items"":{""type"":""array"",""items"":{""type"":""number""},""minItems"":4,""maxItems"":4},""maxItems"":20000,""minItems"":1}","bpm,notes"),
 Tool("cubase_import_dialog","Request Cubase File > Import MIDI File when stopped. Does not choose a file or verify the import.","","")}.Concat(StudioTools()).ToArray();
 }
 static Map Status(){return Cable.Request(new Map{{"op","status"}});}
 static double Number(object o){if(!(o is int||o is long||o is decimal||o is double))throw new Exception("Expected number");return Convert.ToDouble(o);}
 static void Vlq(List<byte> b,int v){if(v>=128)Vlq(b,v>>7);b.Add((byte)(v&127));}
 static void Delta(List<byte>b,int n){int start=b.Count;Vlq(b,n);for(int i=start;i<b.Count-1;i++)b[i]|=128;}
 static List<int[]> NoteEvents(Map args) {
  var events=new List<int[]>();int total=0;
  foreach(var a in (IEnumerable)args["notes"]){
   var v=((IEnumerable)a).Cast<object>().Select(Number).ToArray();
   if(++total>20000||v.Length!=4||v[0]<0||v[0]>100000||v[1]<=0||v[1]>10000||v[2]<0||v[2]>127||v[3]<1||v[3]>127||v[2]!=(int)v[2]||v[3]!=(int)v[3])throw new Exception("Invalid MIDI note");
   int t=(int)Math.Round(v[0]*480),d=Math.Max(1,(int)Math.Round(v[1]*480));
   events.Add(new[]{t,144,(int)v[2],(int)v[3]});events.Add(new[]{t+d,128,(int)v[2],0});
  }
  if(total==0)throw new Exception("No notes");
  return events;
 }
 static object Midi(Map args) {
  double bpm=Number(args["bpm"]);if(bpm<10||bpm>500)throw new Exception("Tempo out of range");
  var events=NoteEvents(args);int total=events.Count/2;
  int us=(int)Math.Round(60000000/bpm);
  var tr=new List<byte>{0,255,81,3,(byte)(us>>16),(byte)(us>>8),(byte)us};int last=0;
  var on=new HashSet<int>();
  foreach(var e in events.OrderBy(e=>e[0]).ThenBy(e=>e[1])){
    if(e[1]==144&&!on.Add(e[2]))throw new Exception("Overlapping notes on same key");if(e[1]==128)on.Remove(e[2]);
    Delta(tr,e[0]-last);last=e[0];tr.Add((byte)e[1]);tr.Add((byte)e[2]);tr.Add((byte)e[3]);
  }
  tr.AddRange(new byte[]{0,255,47,0});
  var dir=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"MIDI");Directory.CreateDirectory(dir);
  string path=Path.Combine(dir,"Sketch_"+DateTime.Now.ToString("yyyyMMdd_HHmmss")+"_"+Guid.NewGuid().ToString("N").Substring(0,6)+".mid");
  using(var w=new BinaryWriter(new FileStream(path,FileMode.CreateNew))){
   w.Write(new byte[]{77,84,104,100,0,0,0,6,0,0,0,1,1,224,77,84,114,107});
   w.Write(System.Net.IPAddress.HostToNetworkOrder(tr.Count));w.Write(tr.ToArray());
  }
  return new {path,bpm,notes=total,ppq=480,lastTick=last,imported=false};
 }
 static object Call(string tool,Map a){
  if(Studio.ContainsKey(tool))return StudioCall(tool.Substring(7),a);
  if(tool=="cubase_midi_diff")return CompareScores(a);
  if(tool=="cubase_notes_port")return Cable.NotesPort();
  if(tool=="cubase_take_listen")return TakeListen(a);
  if(tool=="cubase_midi_perform")return PlayNotes(a);
  if(tool=="cubase_midi_read")return ReadScore(a);
  if(tool=="cubase_project_snapshot")return Snapshot();
  if(tool=="cubase_channel")return Strip(a);
  if(tool=="cubase_seek")return Seek(Target(a,Idle()));
  if(tool=="cubase_listen")return Listen(a);
  if(tool=="cubase_midi_create")return Midi(a);
  if(tool=="cubase_diagnostics"){
   Cable.Ensure();return new {ports="Codex Bridge A / B",hostVerified=false,visibleProcesses=new[]{"Cubase14","Cubase 14","Cubase15","Cubase 15","Cubase16","Cubase 16"}.SelectMany(Process.GetProcessesByName).Select(p=>new {name=p.ProcessName,pid=p.Id,workingSetMiB=p.WorkingSet64/1048576,privateMiB=p.PrivateMemorySize64/1048576}).ToArray()};
  }
  if(tool=="cubase_status")return Status();
  if(!new[]{"cubase_transport","cubase_set","cubase_import_dialog"}.Contains(tool))throw new Exception("Unknown tool");
  if(tool=="cubase_transport" && (!a.ContainsKey("action") || !new[]{"play","stop"}.Contains(a["action"] as string)))throw new Exception("Invalid action");
  var before=Status();if(!Equals(before["active"],true)||!Equals(before["recording"],0))throw new Exception("No active page or recording state unsafe");
  string key="playing";double target=0;string track=null;
  var req=new Map();
  if(tool=="cubase_import_dialog"){
   if(!Equals(before["playing"],0))throw new Exception("Stop playback first");
   Cable.Request(new Map{{"op","import"}});return new {requested=true,imported=false};
  }
  if(tool=="cubase_transport"){
   string op=(string)a["action"];if(op!="play"&&op!="stop")throw new Exception("Invalid action");req["op"]=op;target=op=="play"?1:0;
  }else{
   key=(string)a["key"];target=Number(a["value"]);
   if(!new[]{"volume","pan","mute","solo","cycle","click"}.Contains(key)||target<0||target>1||(key!="volume"&&key!="pan"&&target!=0&&target!=1))throw new Exception("Invalid parameter");
   if(key!="click"&&key!="cycle"){track=(string)a["track"];if(String.IsNullOrWhiteSpace(track)||!Equals(before["track"],track))throw new Exception("Selected track mismatch");}
   req=new Map{{"op","set"},{"key",key},{"value",target},{"track",track}};
  }
  if(before[key]==null)throw new Exception("State unknown");
  if(Math.Abs(Number(before[key])-target)<0.00001)return new {changed=false,state=before};
  Cable.Request(req);
  for(int i=0;i<4;i++){Thread.Sleep(125);var state=Status();
   if(track!=null&&!Equals(state["track"],track))throw new Exception("Selection changed; check Cubase");
   if(Math.Abs(Number(state[key])-target)<0.005)return new {changed=true,state};}
  throw new Exception("Change not verified. Check Cubase before retrying.");
 }
 static object Reply(Map req){
  object id=req["id"];string method=(string)req["method"];Map p=req.ContainsKey("params")?req["params"] as Map:null;
  object result;
  if(method=="initialize"){
    string proto=p==null?null:(string)p["protocolVersion"];
    if(!new[]{"2024-11-05","2025-03-26","2025-06-18","2025-11-25"}.Contains(proto))proto="2025-11-25";
    result=new {protocolVersion=proto,capabilities=new {tools=new {listChanged=false}},serverInfo=new {name="cubase-local",version="3.0.0"}};
  }else if(method=="ping")result=new {};
  else if(method=="tools/list")result=new {tools=Tools()};
  else if(method=="tools/call"){
   bool fail=false;string txt;
   try{txt=js.Serialize(Call((string)p["name"],p.ContainsKey("arguments")?(Map)p["arguments"]:new Map()));}
   catch(Exception ex){fail=true;txt=ex.Message;}
   result=new {content=new[]{new {type="text",text=txt}},isError=fail};
  }else return new {jsonrpc="2.0",id,error=new {code=-32601,message="Method not found"}};
  return new {jsonrpc="2.0",id,result};
 }
 static int Main(string[] args){
  Console.InputEncoding=new UTF8Encoding(false);Console.OutputEncoding=new UTF8Encoding(false);
  if(args.Length==1&&args[0]=="notes-test"){
   try{
    var s=Idle();
    if(ChannelRows(IntArg(s,"bankSize",1,160)).Any(row=>Equals(row["armed"],1)))throw new Exception("Disarm tracks before loopback test");
    Cable.NotesPort();
    var seq=new List<int[]>{new[]{0,144,60,35},new[]{120,176,1,0},new[]{240,128,60,0}};
    Console.WriteLine(js.Serialize(Cable.Perform(seq,120,true,delegate{Idle();})));return 0;
   }catch(Exception e){Console.Error.WriteLine(e.Message);return 1;}
  }
  if(args.Length>0){try{if(args[0]=="test")Console.WriteLine(js.Serialize(Cable.Test()));else if(args[0]=="status")Console.WriteLine(js.Serialize(Status()));else return 2;return 0;}catch(Exception ex){Console.Error.WriteLine(ex.Message);return 1;}}
  try{Cable.Ensure();}catch(Exception ex){Console.Error.WriteLine(ex.Message);}
  string line;
  while((line=Console.ReadLine())!=null){
   try{var req=Parse(line);if(!req.ContainsKey("id"))continue;Console.WriteLine(js.Serialize(Reply(req)));}
   catch{Console.WriteLine("{\"jsonrpc\":\"2.0\",\"id\":null,\"error\":{\"code\":-32600,\"message\":\"Invalid request\"}}");}
  }return 0;
 }
}
