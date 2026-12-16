using System;
using System.Runtime.InteropServices;
[ComImport, Guid("EA264200-3328-49E5-8815-73649A8748BE"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMidiTransport {void Activate(ref Guid iid,[MarshalAs(UnmanagedType.IUnknown)] out object obj);}
[ComImport,Guid("f19dd642-1809-4497-9eee-f230b11bd6fb"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMidiTransportConfigurationManager {
void Initialize(Guid tid, IntPtr device, IntPtr config);
void UpdateConfiguration([MarshalAs(UnmanagedType.LPWStr)]string data,[MarshalAs(UnmanagedType.LPWStr)]out string reply);
void Shutdown();
}
class MidiPair {
public static string Create(bool notes=false){
 var tid=new Guid("942BF02D-93C0-4EA8-B03E-D51156CA75E1");
 var cls=Type.GetTypeFromCLSID(new Guid("2BA15E4E-5417-4A66-85B8-2B2260EFBC84"),true);
 var transport=(IMidiTransport)Activator.CreateInstance(cls);
 object obj;var iid=typeof(IMidiTransportConfigurationManager).GUID;
 transport.Activate(ref iid,out obj);
 var mgr=(IMidiTransportConfigurationManager)obj;
 mgr.Initialize(tid,IntPtr.Zero,IntPtr.Zero);
 try {
 string config=@"{""endpointTransportPluginSettings"":{""{942bf02d-93c0-4ea8-b03e-d51156ca75e1}"":{""create"":{""{3b1a8f74-4aee-4fe1-9b69-8e873c934912}"":{""endpointA"":{""name"":""Codex Bridge A"",""description"":""MCP client"",""uniqueIdentifier"":""CDX14A"",""umpOnly"":false},""endpointB"":{""name"":""Codex Bridge B"",""description"":""Cubase Remote"",""uniqueIdentifier"":""CDX14B"",""umpOnly"":false}}}}}}";
 if(notes)config=config.Replace("3b1a8f74-4aee-4fe1-9b69-8e873c934912","ec8a48a8-5211-45e9-bcf1-892d4321bfab").Replace("Codex Bridge","Codex Notes").Replace("CDX14","CDXNOTES").Replace("Cubase Remote","Cubase instrument input");
 string result;mgr.UpdateConfiguration(config,out result);return result;
 }finally{mgr.Shutdown();}
}
}
