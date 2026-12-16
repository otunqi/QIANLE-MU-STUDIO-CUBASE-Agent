using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Threading;
using System.Runtime.InteropServices;
using Map=System.Collections.Generic.Dictionary<string,object>;

static partial class Cable {
 const string Sender="Codex Notes A",Receiver="Codex Notes B";
 [DllImport("winmm")]static extern int midiOutShortMsg(IntPtr h,int message);
 public static object NotesPort(){
  if(Find(Sender,false)<0&&Find(Receiver,true)<0)MidiPair.Create(true);
  for(int i=0;i<30;i++){
   if(Find(Sender,false)>=0&&Find(Receiver,true)>=0)return new {output=Sender,cubaseInput=Receiver,routingVerified=false};
   Thread.Sleep(100);
  }
  throw new Exception("Notes endpoints unavailable");
 }
 public static object Perform(List<int[]> events,double bpm,bool test,Action guard){
  int device=Find(test?Receiver:Sender,false);
  if(device<0)throw new Exception("Run cubase_notes_port first");
  IntPtr output=IntPtr.Zero,input=IntPtr.Zero;
  var seen=new List<int>();var sent=new List<int>();var held=new HashSet<int>();
  Callback cb=delegate(IntPtr h,int type,IntPtr u,IntPtr p,IntPtr t){
   if(type==0x3c3)lock(seen)seen.Add((int)(p.ToInt64()&0xffffff));
  };
  try{
   if(test){
    int rx=Find(Sender,true);if(rx<0)throw new Exception("Missing test port");
    Check(midiInOpen(out input,rx,cb,IntPtr.Zero,0x30000));Check(midiInStart(input));
   }
   Check(midiOutOpen(out output,device,IntPtr.Zero,IntPtr.Zero,0));
   guard();
   var clock=Stopwatch.StartNew();double late=0;
   foreach(var e in events){
    double ms=e[0]*60000.0/(480*bpm);
    while(clock.Elapsed.TotalMilliseconds<ms){
     if(ms-clock.Elapsed.TotalMilliseconds>3)Thread.Sleep(1);else Thread.SpinWait(50);
    }
    late=Math.Max(late,clock.Elapsed.TotalMilliseconds-ms);
    int msg=e[1]|(e[2]<<8)|(e[3]<<16);
    Check(midiOutShortMsg(output,msg));sent.Add(msg);
    if((e[1]&240)==144)held.Add((e[1]&15)|(e[2]<<8));else if((e[1]&240)==128)held.Remove((e[1]&15)|(e[2]<<8));
   }
   if(test){Thread.Sleep(120);lock(seen)if(!sent.SequenceEqual(seen))throw new Exception("MIDI loopback mismatch: "+seen.Count);}
   return new {messages=sent.Count,elapsedMs=clock.ElapsedMilliseconds,maxDispatchDelayMs=late,reverseLoopbackVerified=test,projectWriteVerified=false};
  }finally{
   if(output!=IntPtr.Zero){foreach(int k in held)midiOutShortMsg(output,128|k);midiOutClose(output);}
   if(input!=IntPtr.Zero){midiInReset(input);midiInClose(input);}
   GC.KeepAlive(cb);
  }
 }
}
partial class Server {
 static object WaitForTake(double target,string name,double tempo,int slot,object uid,double offset,string token=null){
  var watch=Stopwatch.StartNew();
  var estimates=new List<double>();
  double previous=-1,priorTime=0;
  while(true){
   double begin=watch.Elapsed.TotalMilliseconds;
   var state=Status();
   if(token!=null&&!Equals(state["takeId"],token))throw new Exception("Recording ownership changed");
   double now=watch.Elapsed.TotalMilliseconds;
   if(!Equals(state["active"],true)||!Equals(state["track"],name)||!Equals(state["recording"],1)||!Equals(state["playing"],1)||!Equals(state["cycle"],0)||Number(state["tempo"])!=tempo)
    throw new Exception("Take interrupted or transport changed");
   double cursor=Seconds(Position(state)[0])*1000,remaining=target*1000-cursor;
   if(remaining>20000||remaining<55||now>21500)throw new Exception("Target missed or more than 20s ahead. No notes sent");
   if(previous>=0&&(cursor<previous||Math.Abs(cursor-previous-(now-priorTime))>180))throw new Exception("Transport discontinuity");
   previous=cursor;priorTime=now;
   if(remaining>800){Thread.Sleep((int)Math.Min(320,remaining-650));continue;}
   if(estimates.Count==0){
    var row=Rows(slot-slot%4).Single(x=>Equals(x["slot"],slot));
    if(!Equals(row["uid"],uid)||!Equals(row["armed"],1)||!Equals(row["selected"],1))throw new Exception("Track changed");
   }
   if(now-begin<100)estimates.Add((begin+now)/2+remaining);
   if(remaining>155){Thread.Sleep(8);continue;}
   if(estimates.Count<4||estimates.Max()-estimates.Min()>120)throw new Exception("Unstable transport timing");
   double due=estimates.Min()+offset;
   if(due<=watch.Elapsed.TotalMilliseconds)throw new Exception("Missed adjusted deadline");
   while(watch.Elapsed.TotalMilliseconds<due){
    if(due-watch.Elapsed.TotalMilliseconds>3)Thread.Sleep(1);else Thread.SpinWait(50);
   }
   return new {targetSeconds=target,offsetMs=offset,samples=estimates.Count,spreadMs=estimates.Max()-estimates.Min()};
  }
 }
 static object PlayNotes(Map a){
  string name=(string)a["track"];int slot=IntArg(a,"slot",0,159),ch=IntArg(a,"channel",1,16)-1;
  if(!Equals(a["input_confirmed"],true)||String.IsNullOrWhiteSpace(name))throw new Exception("Confirm isolated Codex Notes B routing first");
  bool recording=a.ContainsKey("during_recording")&&Equals(a["during_recording"],true);
  bool timed=a.ContainsKey("start_seconds")||a.ContainsKey("bar");
  double offset=a.ContainsKey("offset_ms")?Number(a["offset_ms"]):0;
  if(Math.Abs(offset)>50||(!timed&&offset!=0))throw new Exception("Offset requires target, range -50 to 50 ms");
  if(timed&&!recording)throw new Exception("Timed MIDI requires a running recording");
  if(a.ContainsKey("bar")&&a.ContainsKey("start_seconds"))throw new Exception("Choose bar or start_seconds");
  var s=Status();double bpm=Number(s["tempo"]);
  if(bpm<10||bpm>500)throw new Exception("Invalid tempo");
  var list=PerformanceEvents(a,ch,bpm);
  var snapshot=ChannelRows(IntArg(s,"bankSize",1,160));
  var armed=snapshot.Where(x=>x.ContainsKey("armed")&&Equals(x["armed"],1)).ToList();
  if(armed.Count!=1||!Equals(armed[0]["slot"],slot)||!Equals(armed[0]["name"],name)||snapshot.Any(x=>Equals(x["slot"],159)))throw new Exception("Need one matching armed channel and untruncated bank");
  double target=timed?Target(a,s):0;
  object sync=null;
  var result=Cable.Perform(list,bpm,false,delegate{
   var row=Rows(slot-slot%4).Single(x=>Equals(x["slot"],slot));
   var live=Status();
   if(!Equals(row["uid"],armed[0]["uid"])||!Equals(row["selected"],1)||!Equals(row["armed"],1)||!Equals(live["track"],name)||!Equals(live["active"],true)||!Equals(live["recording"],recording?1:0)||!Equals(live["playing"],recording?1:0)||!Equals(live["tempo"],s["tempo"]))throw new Exception("Target, tempo or transport changed");
   if(timed)sync=WaitForTake(target,name,bpm,slot,row["uid"],offset);
  });
  if(timed)return new {sync,result};
  return result;
 }
 static List<int[]> PerformanceEvents(Map a,int ch,double bpm){
  var list=NoteEvents(a);
  if(a.ContainsKey("cc"))foreach(var c in (IEnumerable)a["cc"]){
   var v=((IEnumerable)c).Cast<object>().Select(Number).ToArray();
   if(v.Length!=3||v[0]<0||v[0]>100000||v[1]<0||v[1]>119||v[2]<0||v[2]>127||v[1]!=(int)v[1]||v[2]!=(int)v[2]||list.Count>4000)throw new Exception("Invalid CC");
   list.Add(new[]{(int)Math.Round(v[0]*480),176,(int)v[1],(int)v[2]});
  }
  if(list.Count>4000||list.Max(e=>e[0])*60.0/(480*bpm)>30)throw new Exception("Limit 30 s / 4000 events");
  list=list.OrderBy(e=>e[0]).ThenBy(e=>e[1]==144?1:0).ToList();
  var held=new HashSet<int>();
  foreach(var e in list){
   if(e[1]==144&&!held.Add(e[2]))throw new Exception("Overlapping notes");
   if(e[1]==128)held.Remove(e[2]);
   e[1]+=ch;
  }
  return list;
 }
}
