using System;
using System.IO;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Xml;
using System.Xml.Linq;
using System.Text;
using System.Text.RegularExpressions;
using Map=System.Collections.Generic.Dictionary<string,object>;

partial class Server {
 static bool MatchText(string value,string query){
  return query.Split(new[]{' '},StringSplitOptions.RemoveEmptyEntries).All(word=>value.IndexOf(word,StringComparison.OrdinalIgnoreCase)>=0);
 }
 static XElement CacheXml(string file){
  var opts=new XmlReaderSettings{DtdProcessing=DtdProcessing.Prohibit,XmlResolver=null,MaxCharactersInDocument=64000000};
  using(var reader=XmlReader.Create(file,opts))return XElement.Load(reader);
 }
 static object LocalPlugins(Map a,bool effects){
  var basePath=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),"Steinberg");
  var dir=new[]{"Cubase 16_64","Cubase 15_64","Cubase 14_64"}.Select(x=>Path.Combine(basePath,x)).FirstOrDefault(Directory.Exists);
  if(dir==null)throw new Exception("Cubase preferences not found");
  string q=OptText(a,"query");
  int pos=OptInt(a,"offset",0,0,500000),limit=OptInt(a,"limit",24,1,100);
  var items=new List<Map>();var seen=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
  int stale=0,dupes=0;
  Action<string,string,string,string,string,string,string> add=(name,vendor,ver,format,id,type,file)=>{
    if(String.IsNullOrWhiteSpace(name)||String.IsNullOrWhiteSpace(id)||String.IsNullOrWhiteSpace(type))return;
    bool inst=type.Split('|').Contains("Instrument");
    if(effects?inst||!type.Split('|').Contains("Fx"):!inst)return;
    if(!MatchText(name+" "+vendor+" "+type+" "+format,q))return;
    if(!(File.Exists(file)||Directory.Exists(file))){stale++;return;}
    if(!seen.Add(format+id)){dupes++;return;}
    items.Add(new Map{{"name",name},{"vendor",vendor},{"version",ver},{"format",format},{"pluginUID",id},{"type",type},{"path",file}});
  };
  string v3=Path.Combine(dir,"Cubase Pro VST3 Cache","vst3plugins.xml");
  if(File.Exists(v3))foreach(var p in CacheXml(v3).Elements("plugin"))
    foreach(var c in p.Elements("class").Where(x=>(string)x.Element("category")=="Audio Module Class"))
     add((string)c.Element("name"),(string)c.Element("vendor"),(string)c.Element("version"),"VST3",(string)c.Element("cid"),(string)c.Element("subCategories"),(string)p.Element("path"));
  string v2=Path.Combine(dir,"Vst2xPlugin Infos Cubase.xml");
  if(File.Exists(v2))foreach(var p in CacheXml(v2).Descendants("item")){
   var group=p.Elements("string").FirstOrDefault(g=>(string)g.Attribute("name")=="Group");
   if(group==null)continue;
   string path=(string)group.Attribute("value")??"";
   if(!path.StartsWith(@"Vst2xPlug\"))continue;
   var data=new Dictionary<string,string>();
   foreach(var e in p.Descendants("string"))data[(string)e.Attribute("name")??""]=(string)e.Attribute("value");
   Func<string,string> val=k=>data.ContainsKey(k)?data[k]:"";
   add(val("name"),val("vendor"),val("vendorVersion"),"VST2",val("cid"),val("subCategory"),path.Substring(10));
  }
  return new {source=dir,live=false,stale,dupes,total=items.Count,offset=pos,plugins=items.OrderBy(x=>x["name"]).Skip(pos).Take(limit).ToArray()};
 }
 static string LibraryDir {get{return Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"Catalog");}}
 static string LibraryIndex {get{return Path.Combine(LibraryDir,"files.txt");}}
 static string Kind(string file){
  string k=Path.GetExtension(file).TrimStart('.').ToLowerInvariant();
  if(Regex.IsMatch(k,@"^(nki|nkm|nkb|nksn|nksf|vstpreset|trackpreset|fxp|fxb|ffp|aupreset|omnisphere|prt_omn|mlt_omn|patch|ac[a-z]{1,2}state|fx[a-z]+state)$"))return k;
  if(file.IndexOf(@"\Arturia\Presets\",StringComparison.OrdinalIgnoreCase)>=0&&
     Regex.IsMatch(file,@"\\(Factory|User)\\",RegexOptions.IgnoreCase)&&!k.Equals("xml"))return "arturia";
  return "";
 }
 static string CatalogFile(string requested){
  if(!Path.IsPathRooted(requested)||!File.Exists(LibraryIndex))throw new Exception("Supply an indexed absolute path");
  var path=File.ReadLines(LibraryIndex).FirstOrDefault(x=>String.Equals(x,requested,StringComparison.OrdinalIgnoreCase));
  if(path==null||Kind(path)==""||!File.Exists(path))throw new Exception("No such indexed preset on disk");
  return path;
 }
 static object NativePreset(Map a,Map info){
  string file=CatalogFile(TextArg(a,"file")),kind=Kind(file);
  string[] id=Identity(info);
  bool fx=IntArg(a,"index",0,16)!=0;
  string next="Select the exact preset in the plug-in's native browser. Check the displayed name and any missing-content message.";
  if(new[]{"nki","nkm","nkb","nksn"}.Contains(kind)){
   if(fx||!id[0].StartsWith("Kontakt",StringComparison.OrdinalIgnoreCase))throw new Exception("Select a Kontakt instrument");
   next=kind=="nksn"?"Use the snapshot browser with the matching Kontakt instrument already loaded.":
    "Use Kontakt Load or its file browser. Check the rack name, MIDI channel and missing samples. Do not discard an existing multi.";
  }else if(kind=="ffp"){
   if(!fx||id[1].IndexOf("FabFilter",StringComparison.OrdinalIgnoreCase)<0)throw new Exception("Select a FabFilter insert");
   next="Use the matching FabFilter model's preset menu. Verify the preset name and changed parameter values.";
  }else if(kind=="arturia"&&id[1].IndexOf("Arturia",StringComparison.OrdinalIgnoreCase)<0){
   throw new Exception("Select an Arturia plug-in");
  }else if(kind=="vstpreset"){
   next="Choose the matching VST 3 preset from Cubase's preset browser. Verify its name and the sound.";
  }else if(kind=="prt_omn"||kind=="mlt_omn"){
   if(fx||id[1].IndexOf("Spectrasonics",StringComparison.OrdinalIgnoreCase)<0)throw new Exception("Select a Spectrasonics instrument");
   next="Select the library and "+(kind=="prt_omn"?"patch":"multi")+" in the instrument browser. Check the active part before auditioning.";
  }else if(kind=="trackpreset"||kind=="aupreset"||kind=="omnisphere"){
   throw new Exception("Catalog reference only. Not a single Windows plug-in preset.");
  }
  var editor=new Map(a);editor["expected"]=info["editor"];editor["value"]=1;
  SwitchRack(editor,"editor");
  return new {file,kind,search=Path.GetFileNameWithoutExtension(file),plugin=VerifySlot(a),editorRequested=true,loaded=false,uiRequired=true,next};
 }
 static object RefreshLibrary(Map a){
  if(!a.ContainsKey("roots"))throw new Exception("Supply local library roots");
  var roots=((IEnumerable)a["roots"]).Cast<string>().Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
  if(roots.Length<1||roots.Length>80)throw new Exception("Specify 1..80 folders");
  var files=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
  int skipped=0,folders=0;
  var pending=new Stack<string>();
  foreach(var root in roots){
   if(!Regex.IsMatch(root,@"^[A-Za-z]:\\.+")||Path.GetFullPath(root).TrimEnd('\\').Length<=2||
       !Directory.Exists(root)||new DriveInfo(root.Substring(0,1)).DriveType!=DriveType.Fixed)throw new Exception("Invalid local library folder: "+root);
   pending.Push(Path.GetFullPath(root));
  }
  while(pending.Count>0){
   var folder=pending.Pop();
   if(++folders>180000||files.Count>400000)throw new Exception("Library too large. Choose narrower roots.");
   try{
    var info=new DirectoryInfo(folder);
    if((info.Attributes&FileAttributes.ReparsePoint)!=0){skipped++;continue;}
    foreach(var entry in info.EnumerateFileSystemInfos()){
     if((entry.Attributes&FileAttributes.ReparsePoint)!=0)continue;
     if(entry is DirectoryInfo){
      if(!Regex.IsMatch(entry.Name,@"^(samples|samples files|sample content|\.git|node_modules|resources|documentation|manuals|cache|\$recycle\.bin)$",RegexOptions.IgnoreCase))pending.Push(entry.FullName);
     }else if(Kind(entry.FullName)!="")files.Add(entry.FullName);
    }
   }catch(UnauthorizedAccessException){skipped++;}catch(IOException){skipped++;}
  }
  if(files.Count==0)throw new Exception("No candidates, old index retained");
  Directory.CreateDirectory(LibraryDir);
  var tmp=Path.Combine(LibraryDir,Guid.NewGuid().ToString("N")+".tmp");
  File.WriteAllLines(tmp,files.OrderBy(x=>x,StringComparer.OrdinalIgnoreCase),Encoding.UTF8);
  if(File.Exists(LibraryIndex))File.Replace(tmp,LibraryIndex,null);else File.Move(tmp,LibraryIndex);
  File.WriteAllLines(Path.Combine(LibraryDir,"roots.txt"),roots,Encoding.UTF8);
  return new {folders,skipped,count=files.Count,formats=files.GroupBy(Kind).ToDictionary(g=>g.Key,g=>g.Count()),index=LibraryIndex};
 }
 static object CatalogCall(string tool,Map a){
  if(tool=="instrument_catalog"&&Equals(Get(a,"refresh"),true))return RefreshLibrary(a);
  int pos=OptInt(a,"offset",0,0,500000),limit=OptInt(a,"limit",16,1,100);
  string q=OptText(a,"query"),ext=OptText(a,"extension").TrimStart('.').ToLowerInvariant();
  var presets=new List<object>();int total=0;
  var kinds=new Dictionary<string,int>();
  if(Directory.Exists(PresetDir)&&(ext==""||ext=="mcp"))foreach(var file in Directory.GetFiles(PresetDir,"*.json").OrderBy(x=>x)){
    var p=Parse(File.ReadAllText(file));
    if(!MatchText(p["label"]+" "+Identity(p)[0],q))continue;
    kinds["mcp"]=kinds.ContainsKey("mcp")?kinds["mcp"]+1:1;
    if(total++>=pos&&presets.Count<limit)presets.Add(new {id=p["id"],label=p["label"],plugin=Identity(p)[0],format="mcp"});
  }
  if(File.Exists(LibraryIndex))foreach(string file in File.ReadLines(LibraryIndex)){
   if(!MatchText(file,q))continue;
   string kind=Kind(file);
   if(kind==""||(ext!=""&&ext!=kind))continue;
   kinds[kind]=kinds.ContainsKey(kind)?kinds[kind]+1:1;
   if(total++>=pos&&presets.Count<limit)presets.Add(new {file,format=kind,exists=File.Exists(file)});
  }
  if(tool=="instrument_catalog"){
   string rootsFile=Path.Combine(LibraryDir,"roots.txt");
   return new {indexed=File.Exists(LibraryIndex),roots=File.Exists(rootsFile)?File.ReadAllLines(rootsFile):new string[0],
    files=total-(kinds.ContainsKey("mcp")?kinds["mcp"]:0),total,formats=kinds};
  }
  return new {indexed=File.Exists(LibraryIndex),total,offset=pos,formats=kinds,presets};
 }
}
