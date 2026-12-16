using System;
using System.Runtime.InteropServices;
using System.IO;
public class MotuProbe {
 [DllImport("winmm.dll")] static extern int waveInGetNumDevs();
 [DllImport("winmm.dll")] static extern int waveInGetDevCapsW(int id,IntPtr caps,int size);
 [DllImport("winmm.dll")] static extern int waveInOpen(out IntPtr h,int id,byte[] format,IntPtr cb,IntPtr ctx,int flags);
 [DllImport("winmm.dll")] static extern int waveInPrepareHeader(IntPtr h,IntPtr hdr,int size);
 [DllImport("winmm.dll")] static extern int waveInAddBuffer(IntPtr h,IntPtr hdr,int size);
 [DllImport("winmm.dll")] static extern int waveInStart(IntPtr h);
 [DllImport("winmm.dll")] static extern int waveInReset(IntPtr h);
 [DllImport("winmm.dll")] static extern int waveInUnprepareHeader(IntPtr h,IntPtr hdr,int size);
 [DllImport("winmm.dll")] static extern int waveInClose(IntPtr h);
 static void Check(int n){if(n!=0)throw new Exception("winmm "+n);}
 public static int[] Run(int seconds,string path,Action play,int minimum){
 int id=-1;var ptr=Marshal.AllocHGlobal(128);
 for(int i=0;i<waveInGetNumDevs();i++){
 if(waveInGetDevCapsW(i,ptr,80)!=0)continue;
 string name=Marshal.PtrToStringUni(ptr+8);
 if(name=="Loopback (MOTU M Series)"){if(id>=0)throw new Exception("Duplicate MOTU");id=i;}}
 Marshal.FreeHGlobal(ptr);
 if(seconds<=0||id<0)throw new Exception("MOTU Loopback missing");
 byte[] fmt={1,0,2,0,128,187,0,0,0,238,2,0,4,0,16,0,0,0};
 IntPtr h;Check(waveInOpen(out h,id,fmt,IntPtr.Zero,IntPtr.Zero,0));
 int size=48,len=seconds*192000;
 var hdr=Marshal.AllocHGlobal(size);var data=Marshal.AllocHGlobal(len);
 try{
 Marshal.Copy(new byte[size],0,hdr,size);Marshal.WriteIntPtr(hdr,data);Marshal.WriteInt32(hdr,8,len);
 Check(waveInPrepareHeader(h,hdr,size));Check(waveInAddBuffer(h,hdr,size));Check(waveInStart(h));
 play();Check(waveInReset(h));
 int n=Marshal.ReadInt32(hdr,12);if(n<minimum*192000||n>len||n%4!=0)throw new Exception("Incomplete audio");
 byte[] b=new byte[n];Marshal.Copy(data,b,0,n);int[] levels=new int[(n+191999)/192000];int peak=0;
 for(int i=0;i<n;i+=2){int k=i/192000;levels[k]=Math.Max(levels[k],Math.Abs((int)BitConverter.ToInt16(b,i)));peak=Math.Max(peak,levels[k]);}
 if(peak<256)throw new Exception("Signal too low, audio withheld");
 using(var w=new BinaryWriter(new FileStream(path,FileMode.CreateNew))){
 w.Write(0x46464952);w.Write(n+36);w.Write(0x45564157);w.Write(0x20746D66);w.Write(16);w.Write(fmt,0,16);w.Write(0x61746164);w.Write(n);w.Write(b);}
  return levels;
 }finally{waveInReset(h);waveInUnprepareHeader(h,hdr,size);waveInClose(h);Marshal.FreeHGlobal(hdr);Marshal.FreeHGlobal(data);}
 }
}
