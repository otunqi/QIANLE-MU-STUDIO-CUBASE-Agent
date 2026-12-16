using System;
using System.IO;
using System.Text;
using System.Collections.Generic;
using System.Linq;
using Map=System.Collections.Generic.Dictionary<string,object>;
partial class Server {
 sealed class Score {
  byte[] data;int pos,end;
  public int ppq;
  public List<string> names=new List<string>();
  public List<List<int[]>> tracks=new List<List<int[]>>();
  int Byte(){if(pos>=end)throw new InvalidDataException("Truncated SMF");return data[pos++];}
  int Word(){return Byte()*256+Byte();}
  int Big(){return checked(Word()*65536+Word());}
  int Vlq(){int v=0;for(int j=0;j<4;j++){int b=Byte();v=v*128+(b&127);if(b<128)return v;}throw new InvalidDataException("Invalid delta");}
  public Score(string file){
   if(string.IsNullOrWhiteSpace(file)||file.IndexOfAny(Path.GetInvalidFileNameChars())>=0||!file.EndsWith(".mid",StringComparison.OrdinalIgnoreCase))throw new Exception("Use a plain .mid filename");
   string root=AppDomain.CurrentDomain.BaseDirectory;
   var paths=new[]{Path.Combine(root,"MIDI",file),Path.Combine(root,"..","work",file)}.Where(File.Exists).ToArray();
   if(paths.Length!=1)throw new Exception("Missing or ambiguous MIDI filename");
   var info=new FileInfo(paths[0]);if(info.Length>8388608||info.Attributes.HasFlag(FileAttributes.ReparsePoint))throw new Exception("Unsupported MIDI file");
   data=File.ReadAllBytes(info.FullName);end=data.Length;
   if(Big()!=0x4d546864||Big()!=6||Word()>1)throw new Exception("Expected type 0/1 MIDI");
   int count=Word();ppq=Word();if(ppq<1||ppq>=32768||count<1||count>1024)throw new Exception("Invalid PPQ or track count");
   for(int i=0;i<count;i++)Track();
  }
  void Track(){
   end=data.Length;if(Big()!=0x4d54726b)throw new Exception("Expected MTrk");
   int size=Big();end=checked(pos+size);if(end>data.Length)throw new Exception("Truncated track");
   int tick=0,status=0;string name="";var events=new List<int[]>();
   var pending=new Dictionary<int,Queue<int[]>>();
   while(pos<end){
    tick=checked(tick+Vlq());int b=Byte();
    if(b>=128)status=b;else {if(status<128)throw new Exception("Missing running status");pos--;}
    if(status==255||status==240||status==247){
     int meta=status==255?Byte():-1;int len=Vlq();
     if(len>end-pos)throw new Exception("Bad event length");
     if(meta==3)name=Encoding.UTF8.GetString(data,pos,Math.Min(len,256));
     pos+=len;status=0;continue;
    }
    int kind=status>>4,ch=status&15,p=Byte(),v=(kind==12||kind==13)?0:Byte();
    if(kind>14||p>127||v>127)throw new Exception("Invalid event");
    int key=ch*128+p;
    if(kind==9&&v>0){
     var note=new[]{tick,9,ch+1,p,v,-1};events.Add(note);
     if(!pending.ContainsKey(key))pending[key]=new Queue<int[]>();
     pending[key].Enqueue(note);
    }else if(kind==8||kind==9){
     if(pending.ContainsKey(key)&&pending[key].Count>0){var note=pending[key].Dequeue();note[5]=tick-note[0];}
     else events.Add(new[]{tick,8,ch+1,p,v,0});
    }else events.Add(new[]{tick,kind,ch+1,p,v,0});
   }
   names.Add(name);tracks.Add(events);
  }
 }
 static object CompareScores(Map a){
  var b=new Score((string)a["before"]);var c=new Score((string)a["after"]);
  if(b.ppq!=c.ppq)throw new Exception("PPQ mismatch");
  var changes=new List<object>();
  for(int i=0;i<Math.Max(b.tracks.Count,c.tracks.Count);i++){
   var delta=new Dictionary<string,int>();
   foreach(var s in new[]{b,c})if(i<s.tracks.Count)foreach(var e in s.tracks[i]){
    string k=string.Join(",",e);int v;delta.TryGetValue(k,out v);delta[k]=v+(s==b?-1:1);
   }
   var ticks=delta.Where(p=>p.Value!=0).Select(p=>int.Parse(p.Key.Split(',')[0])).ToList();
   string old=b.names.ElementAtOrDefault(i),current=c.names.ElementAtOrDefault(i);
   if(ticks.Count==0&&old==current)continue;
   changes.Add(new {track=i,old,current,added=delta.Values.Where(v=>v>0).Sum(),removed=-delta.Values.Where(v=>v<0).Sum(),firstOnset=ticks.DefaultIfEmpty(-1).Min(),lastOnset=ticks.DefaultIfEmpty(-1).Max()});
  }
  return new {b.ppq,changes,scope="By track index. Changed events count as removal plus addition. Excludes meta and SysEx."};
 }
 static object ReadScore(Map a){
  var score=new Score((string)a["file"]);
  if(!a.ContainsKey("track"))return new {score.ppq,tracks=score.tracks.Select((t,i)=>new {index=i,name=score.names[i],notes=t.Count(e=>e[1]==9),events=t.Count}).ToArray()};
  int track=IntArg(a,"track",0,score.tracks.Count-1);
  int from=a.ContainsKey("from_tick")?IntArg(a,"from_tick",0,int.MaxValue):0;
  int to=a.ContainsKey("to_tick")?IntArg(a,"to_tick",from+1,int.MaxValue):int.MaxValue;
  int offset=a.ContainsKey("offset")?IntArg(a,"offset",0,int.MaxValue):0;
  var events=score.tracks[track].Where(e=>e[0]<to&&(e[0]>=from||e[0]+e[5]>from)).Skip(offset).Take(257).ToArray();
  return new {score.ppq,track,name=score.names[track],columns="tick,kind(9 note/11 CC/14 bend),channel1,data1,data2,durationTicks(-1 unmatched note)",events=events.Take(256).ToArray(),more=events.Length>256};
 }
}
