$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
 & "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /optimize+ /platform:x64 /out:Candidate.exe /r:System.Web.Extensions.dll /r:System.Xml.Linq.dll Server.cs Live.cs Motu.cs Cable.cs Pair.cs Notes.cs Score.cs Take.cs Studio.cs Catalog.cs
 if ($LASTEXITCODE) {throw "Build failed"}
} finally {Pop-Location}
