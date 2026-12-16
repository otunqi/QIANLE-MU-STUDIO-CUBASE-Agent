using System;
using System.IO;
using System.Linq;
using System.Threading;
using System.Collections;
using Map=System.Collections.Generic.Dictionary<string,object>;

partial class Server {
 static void RequireFlag(Map args,string key){
  if(!args.ContainsKey(key)||!Equals(args[key],true))throw new Exception("Verify "+key+" first");
 }
 static Map TakeTarget(Map a,Map state){
  int slot=IntArg(a,"slot",0,159);
  var rows=ChannelRows(IntArg(state,"bankSize",1,160));
  var armed=rows.Where(x=>x.ContainsKey("armed")&&Equals(x["armed"],1)).ToArray();
  if(armed.Length!=1||rows.Any(x=>Equals(x["slot"],159)))throw new Exception("Need exactly one armed channel in an untruncated mixer bank");
  var row=armed[0];
  if(!Equals(row["slot"],slot)||!Equals(row["name"],a["track"])||!Equals(row["uid"],a["uid"])||
    !Equals(row["selected"],1)||!Equals(row["mute"],0)||!Equals(state["track"],a["track"])||
    String.IsNullOrWhiteSpace(((IEnumerable)row["instrument"]).Cast<string>().FirstOrDefault()))
   throw new Exception("Expected selected, unmuted instrument with matching name, slot and UID");
  return row;
 }
 static Map ConfirmIdleTake(Map a,Map before){
  var live=Idle();
  int slot=(int)a["slot"];
  var row=Rows(slot-slot%4)[slot%4];
  if(!Equals(row["uid"],a["uid"])||!Equals(row["selected"],1)||!Equals(row["armed"],1)||
   !Equals(live["tempo"],before["tempo"])||!Equals(live["track"],a["track"]))throw new Exception("Target or tempo changed");
  if(a.ContainsKey("auditionObject")){
   VerifySlot(a);
   if(a.ContainsKey("node"))ReadParams(a,0,1);
  }
  return live;
 }
 static void FinishTake(string token){
  var state=Status();
  if(!Equals(state["takeId"],token)){
   if(Equals(state["playing"],0)&&Equals(state["recording"],0))return;
   throw new Exception("Recording ownership changed. Check transport manually");
  }
  Cable.Request(new Map{{"op","finishTake"},{"token",token}});
  for(int i=0;i<12;i++){
   Thread.Sleep(100);state=Status();
   if(Equals(state["recording"],0)&&Equals(state["playing"],0)&&Equals(state["takeId"],""))return;
  }
  throw new Exception("Take stop not verified. Inspect Cubase before any other action");
 }
 static object TakeListen(Map a){
  RequireFlag(a,"input_confirmed");
  bool write=Equals(a["mode"],"record");
  if(!write&&!Equals(a["mode"],"preview"))throw new Exception("Expected preview or record");
  if(write)RequireFlag(a,"range_confirmed");
  if(String.IsNullOrWhiteSpace(a["uid"] as string)||String.IsNullOrWhiteSpace(a["track"] as string))throw new Exception("Track identity required");
  int channel=IntArg(a,"channel",1,16)-1,tail=a.ContainsKey("tail")?IntArg(a,"tail",0,4):1;
  double offset=a.ContainsKey("offset_ms")?Number(a["offset_ms"]):0;
  if(Math.Abs(offset)>50)throw new Exception("Offset outside +/-50 ms");
  var s=Idle();
  double bpm=Number(s["tempo"]);
  if(bpm<10||bpm>500||!Equals(s["cycle"],0)||!Equals(s["click"],0))throw new Exception("Check tempo, disable cycle and click");
  var events=PerformanceEvents(a,channel,bpm);
  double length=events.Last()[0]*60.0/(480*bpm);
  if(length>18)throw new Exception("Maximum phrase 18 seconds");
  int seconds=Math.Max(2,(int)Math.Ceiling(length+0.55));
  const double lead=2.0;
  double start=write?Target(a,s):0;
  if(write&&(start<lead||!(Equals(s["bridge"],3)||Equals(s["bridge"],4))))throw new Exception("Requires bridge 3/4, start at least 2s after zero");
  double initial=Seconds(Position(s)[0]);
  var row=TakeTarget(a,s);
  Cable.NotesPort();
  string dir=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"Listen");Directory.CreateDirectory(dir);
  string token=Guid.NewGuid().ToString("N");
  string path=Path.Combine(dir,token+".wav");
  object dispatch=null,sync=null;
  if(!write){
   var levels=MotuProbe.Run(seconds+tail+4,path,delegate{
    dispatch=Cable.Perform(events,bpm,false,delegate{ConfirmIdleTake(a,s);});
    Thread.Sleep(150+tail*1000);
   },Math.Max(1,(int)length));
   return new {mode="preview",path,levels,dispatch,recorded=false};
  }
  bool requested=false,finished=false;
  try{
   ConfirmIdleTake(a,s);
   Seek(start-lead);
   try{
    dispatch=Cable.Perform(events,bpm,false,delegate{
     ConfirmIdleTake(a,s);
     requested=true;
     Cable.Request(new Map{{"op","startTake"},{"token",token},{"slot",row["slot"]},{"uid",row["uid"]},{"track",row["name"]},
      {"start",Math.Round((start-lead)*1000)},{"limit",Math.Round((start+length+2)*1000)}});
     for(int i=0;i<30;i++){
      Thread.Sleep(90);var current=Status();
      if(!Equals(current["takeId"],token))throw new Exception("Recording not acquired");
      if(Equals(current["recording"],1)&&Equals(current["playing"],1))break;
     }
     sync=WaitForTake(start,(string)row["name"],bpm,(int)row["slot"],row["uid"],offset,token);
    });
    Thread.Sleep(220);
    var end=Status();
    if(!Equals(end["takeId"],token)||!Equals(end["recording"],1))throw new Exception("Recording interrupted");
   }finally{
    if(requested)FinishTake(token);
   }
   finished=true;
   ConfirmIdleTake(a,s);
   Thread.Sleep(400);
   var playback=Listen(new Map{{"start_seconds",start-0.25},{"seconds",seconds},{"tail",tail}});
   return new {mode="record",start,length,sync,dispatch,playback,recordingStopped=true,midiReadbackVerified=false};
  }catch(Exception ex){
   throw new Exception((finished?"Take stopped; playback failed. ":requested?"Take may exist; check Cubase before retry. ":"")+ex.Message);
  }finally{
   var after=Idle();
   if(Equals(after["track"],s["track"])&&Equals(after["tempo"],s["tempo"])&&Position(after)[0]!=Position(s)[0]){
    ConfirmIdleTake(a,s);
    Seek(initial);
   }
  }
 }
}
