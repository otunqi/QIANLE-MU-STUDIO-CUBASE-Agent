using System;
using System.IO;
using System.Threading;
using System.Linq;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using Map=System.Collections.Generic.Dictionary<string,object>;
partial class Server {
 static string Field(string key,string type){return "\""+key+"\":{\"type\":\""+type+"\"}";}
 static string Fields(params string[] keys){return string.Join(",",keys.Select(x=>Field(x.Split(':')[0],x.Split(':')[1])));}
 static Map Idle(){
  var s=Status();
  if(!Equals(s["active"],true)||!Equals(s["recording"],0)||!Equals(s["playing"],0))throw new Exception("Requires active, stopped Cubase");
  return s;
 }
 static int IntArg(Map a,string key,int min,int max){
  double x=Number(a[key]);if(x!=Math.Truncate(x)||x<min||x>max)throw new Exception("Invalid "+key);return (int)x;
 }
 static Map[] Rows(int offset){
  var result=Cable.Request(new Map{{"op","snapshot"},{"offset",offset}});
  return ((IEnumerable)result["channels"]).Cast<Map>().ToArray();
 }
 static object Snapshot(){
  var state=Status();int size=IntArg(state,"bankSize",1,256);
  var tracks=ChannelRows(size);
  return new {state,channels=tracks,capacity=size,scope="MixConsole bank only, not folder or event data",possiblyTruncated=tracks.Any(x=>Equals(x["slot"],size-1))};
 }
 static List<Map> ChannelRows(int size){
  var tracks=new List<Map>();
  for(int i=0;i<size;i+=4)tracks.AddRange(Rows(i).Where(x=>!String.IsNullOrWhiteSpace(x["name"] as string)));
  return tracks;
 }
 static object Strip(Map a){
  var s=Idle();int slot=IntArg(a,"slot",0,IntArg(s,"bankSize",1,256)-1);
  string key=(string)a["key"],name=(string)a["track"];int v=IntArg(a,"value",0,1);
  if(!new[]{"mute","solo","selected"}.Contains(key)||(key=="selected"&&v!=1)||String.IsNullOrWhiteSpace(name))throw new Exception("Invalid channel action");
  Func<Map> read=()=>Rows(slot-slot%4).Single(x=>Equals(x["slot"],slot)&&Equals(x["name"],name));
  var old=read();if(Equals(old[key],v))return old;
  Cable.Request(new Map{{"op","strip"},{"slot",slot},{"track",name},{"key",key},{"value",v}});
  Thread.Sleep(160);var row=read();if(!Equals(row[key],v))throw new Exception("Channel change unverified");return row;
 }
 static string[] Position(Map state){return ((IEnumerable)state["position"]).Cast<string>().ToArray();}
 static double Seconds(string time){
  var t=time.Replace(',','.').Split(':');
  if(t.Length!=3||!t[2].Contains("."))throw new Exception("Set Cubase primary time display to seconds");
  return int.Parse(t[0])*3600+int.Parse(t[1])*60+double.Parse(t[2],CultureInfo.InvariantCulture);
 }
 static double Target(Map a,Map s){
  if(a.ContainsKey("bar")==a.ContainsKey("start_seconds"))throw new Exception("Supply either start_seconds or bar");
  double sec=a.ContainsKey("bar")?(IntArg(a,"bar",1,100000)-1)*IntArg(a,"quarter_beats_per_bar",1,32)*60.0/Number(s["tempo"]):Number(a["start_seconds"]);
  if(!(sec>=0&&sec<86400))throw new Exception("Invalid time");return sec;
 }
 static Map Seek(double sec){
  var s=Idle();var p=Position(s);Seconds(p[0]);
  string t=TimeSpan.FromMilliseconds(Math.Round(sec*1000)).ToString(@"h\:mm\:ss\.fff",CultureInfo.InvariantCulture);
  Cable.Request(new Map{{"op","seek"},{"time",t},{"unit",p[1]}});
  for(int i=0;i<5;i++){Thread.Sleep(90);s=Idle();if(Math.Abs(Seconds(Position(s)[0])-sec)<0.003)return s;}
  throw new Exception("Cursor not verified: "+Position(s)[0]+" requested "+t);
 }
 static object Listen(Map a){
  int seconds=IntArg(a,"seconds",2,45),tail=a.ContainsKey("tail")?IntArg(a,"tail",0,5):1;
  var s=Idle();var original=Position(s);
  bool seek=a.ContainsKey("bar")||a.ContainsKey("start_seconds");
  double target=seek?Target(a,s):0,initial=Seconds(original[0]);
  if(!Equals(s["cycle"],0))throw new Exception("Disable cycle before linear playback");
  var dir=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"Listen");Directory.CreateDirectory(dir);
  string path=Path.Combine(dir,Guid.NewGuid().ToString("N")+".wav");
  try{
   if(seek)Seek(target);
   var start=Position(Idle())[0];
   var levels=MotuProbe.Run(seconds+tail+5,path,delegate{
    Idle();
    try{
     Cable.Request(new Map{{"op","play"}});
     Thread.Sleep(280);
     var live=Status();
     if(!Equals(live["playing"],1)||Equals(Position(live)[0],start))throw new Exception("No cursor movement");
     Thread.Sleep(seconds*1000-280);
     if(!Equals(Status()["playing"],1))throw new Exception("Playback ended early");
    }finally{
     var end=Status();
     if(Equals(end["playing"],1)&&Equals(end["recording"],0))Cable.Request(new Map{{"op","stop"}});
    }
    Thread.Sleep(150+1000*tail);
   },seconds);
   return new {path,start,seconds,tail,levels,format="48000 Hz stereo PCM16",source="MOTU Loopback (may include other playback)"};
  }finally{
   var after=Idle();
   if(Position(after)[0]!=original[0])Seek(initial);
  }
 }
}
