using System;
using System.Diagnostics;
using System.Text;
using System.Collections.Generic;
using System.Threading;
using System.Runtime.InteropServices;
using System.Web.Script.Serialization;
using Map=System.Collections.Generic.Dictionary<string,object>;

static partial class Cable {
 const string A="Codex Bridge A", B="Codex Bridge B";
 [DllImport("winmm")]static extern int midiInGetNumDevs();
 [DllImport("winmm")]static extern int midiOutGetNumDevs();
 [DllImport("winmm")]static extern int midiInGetDevCapsW(int n,IntPtr p,int size);
 [DllImport("winmm")]static extern int midiOutGetDevCapsW(int n,IntPtr p,int size);
 [DllImport("winmm")]static extern int midiInOpen(out IntPtr h,int id,Callback cb,IntPtr u,int flags);
 [DllImport("winmm")]static extern int midiOutOpen(out IntPtr h,int id,IntPtr cb,IntPtr u,int flags);
 [DllImport("winmm")]static extern int midiInPrepareHeader(IntPtr h,IntPtr p,int size);
 [DllImport("winmm")]static extern int midiOutPrepareHeader(IntPtr h,IntPtr p,int size);
 [DllImport("winmm")]static extern int midiInUnprepareHeader(IntPtr h,IntPtr p,int size);
 [DllImport("winmm")]static extern int midiOutUnprepareHeader(IntPtr h,IntPtr p,int size);
 [DllImport("winmm")]static extern int midiInAddBuffer(IntPtr h,IntPtr p,int size);
 [DllImport("winmm")]static extern int midiOutLongMsg(IntPtr h,IntPtr p,int size);
 [DllImport("winmm")]static extern int midiInReset(IntPtr h);
 [DllImport("winmm")]static extern int midiOutReset(IntPtr h);
 [DllImport("winmm")]static extern int midiInStart(IntPtr h);
 [DllImport("winmm")]static extern int midiInClose(IntPtr h);
 [DllImport("winmm")]static extern int midiOutClose(IntPtr h);
 delegate void Callback(IntPtr h,int type,IntPtr u,IntPtr p,IntPtr time);
 const int H=112;
 static int Find(string name,bool input){
   IntPtr p=Marshal.AllocHGlobal(100);
   try{int result=-1;
   for(int i=0;i<(input?midiInGetNumDevs():midiOutGetNumDevs());i++){
    int rc=input?midiInGetDevCapsW(i,p,76):midiOutGetDevCapsW(i,p,84);
    if(rc==0 && Marshal.PtrToStringUni(p+8)==name){if(result!=-1)throw new Exception("Ambiguous MIDI endpoint");result=i;}
   }return result;}finally{Marshal.FreeHGlobal(p);}
 }
 static int Count(){return (Find(A,true)>=0?1:0)+(Find(A,false)>=0?1:0)+(Find(B,true)>=0?1:0)+(Find(B,false)>=0?1:0);}
 public static void Ensure(){
  int n=Count();if(n==4)return;
  string msg=n==0?MidiPair.Create():"partial pair";
  for(int i=0;i<25;i++){Thread.Sleep(100);if(Count()==4)return;}
  throw new Exception("Loopback unavailable: "+msg);
 }
 static void Check(int e){if(e!=0)throw new Exception("WinMM error "+e);}
 static IntPtr Header(int size){
  IntPtr p=Marshal.AllocHGlobal(H+size);Marshal.Copy(new byte[H],0,p,H);
  Marshal.WriteIntPtr(p,p+H);Marshal.WriteInt32(p,8,size);return p;
 }
 static string Exchange(string tx,string rx,string text,string expected,int timeout){
  byte[] data=Encoding.ASCII.GetBytes(text);if(data.Length>2000)throw new Exception("Message too large");
  var signal=new ManualResetEvent(false); string received=null;
  Callback cb=delegate(IntPtr h,int kind,IntPtr ctx,IntPtr head,IntPtr stamp){
   if(kind!=0x3c4)return;
   int n=Marshal.ReadInt32(head,12);var p=Marshal.ReadIntPtr(head);
   if(n<4||n>8192||Marshal.ReadByte(p)!=240||Marshal.ReadByte(p,1)!=125||Marshal.ReadByte(p,n-1)!=247)return;
   string body=Marshal.PtrToStringAnsi(p+2,n-3);
   if(body.StartsWith(expected,StringComparison.Ordinal)){received=body.Substring(expected.Length);signal.Set();}
  };
  var input=IntPtr.Zero;var output=IntPtr.Zero;var headers=new List<IntPtr>();var send=Header(data.Length+3);
  try {
   int ri=Find(rx,true),ti=Find(tx,false);if(ri<0||ti<0)throw new Exception("Missing bridge endpoint");
   Check(midiInOpen(out input,ri,cb,IntPtr.Zero,0x30000));
   Check(midiOutOpen(out output,ti,IntPtr.Zero,IntPtr.Zero,0));
   for(int i=0;i<6;i++){var p=Header(8192);headers.Add(p);Check(midiInPrepareHeader(input,p,H));Check(midiInAddBuffer(input,p,H));}
   Check(midiInStart(input));
   Marshal.WriteByte(send,H,240);Marshal.WriteByte(send,H+1,125);Marshal.Copy(data,0,send+H+2,data.Length);Marshal.WriteByte(send,H+2+data.Length,247);
   Check(midiOutPrepareHeader(output,send,H));Check(midiOutLongMsg(output,send,H));
   if(!signal.WaitOne(timeout))throw new TimeoutException("No matching SysEx reply. Check Cubase MIDI Remote and active project. Do not retry writes blindly.");
   return received;
  } finally {
   if(output!=IntPtr.Zero){midiOutReset(output);midiOutUnprepareHeader(output,send,H);midiOutClose(output);}
   if(input!=IntPtr.Zero){midiInReset(input);foreach(var p in headers)midiInUnprepareHeader(input,p,H);midiInClose(input);}
   Marshal.FreeHGlobal(send);foreach(var p in headers)Marshal.FreeHGlobal(p);GC.KeepAlive(cb);signal.Dispose();
  }
 }
 public static object Test(){
  Ensure();string tag="CDX_TEST"+Guid.NewGuid().ToString("N");
  string a=Exchange(A,B,tag+"ab",tag,1500),b=Exchange(B,A,tag+"ba",tag,1500);
  if(a!="ab"||b!="ba")throw new Exception("Loopback mismatch");return new {AtoB=true,BtoA=true};
 }
 public static Map Request(Map req){
  try{return RequestOnce(req);}
  catch(TimeoutException){
   if(!Equals(req["op"],"status")&&!Equals(req["op"],"snapshot"))throw;
   Thread.Sleep(100);return RequestOnce(req);
  }
 }
 static Map RequestOnce(Map req){
  Ensure();var js=new JavaScriptSerializer();string id=Guid.NewGuid().ToString("N").Substring(0,16);req["id"]=id;
  string data=System.Text.RegularExpressions.Regex.Replace(js.Serialize(req),@"[^\x20-\x7e]",m=>"\\u"+((int)m.Value[0]).ToString("x4"));
  int timeout=Equals(req["op"],"rack")?30000:1700;
  var obj=js.Deserialize<Map>(Exchange(A,A,"CB14?"+data,"CB14!"+id,timeout));
  if((string)obj["error"]!="")throw new Exception((string)obj["error"]);
  return (Map)obj["state"];
 }
}
