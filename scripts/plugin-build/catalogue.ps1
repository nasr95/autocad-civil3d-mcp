<#
Regenerates civil3d\nodal_tools.json from the built plugin (build.ps1 first). AutoCAD must be installed but is not started.
  catalogue.ps1 [-Year 2026]
#>
param([string]$Year = '2026', [string]$RefRoot = "$env:USERPROFILE\.nuget\packages")
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
$work = "$root\build\compiler"
$acad = "$env:ProgramFiles\Autodesk\AutoCAD $Year"
$ref = Get-ChildItem "$RefRoot\microsoft.netcore.app.ref" -Directory | Where-Object Name -like '8.0.*' | Select-Object -Last 1
$rsp = @('/nologo', '/nostdlib+', '/target:exe', '/nowarn:1701,1702,1685', "/out:`"$work\Catalogue.dll`"") +
    (Get-ChildItem "$($ref.FullName)\ref\net8.0" -Filter *.dll | Where-Object { $_.Name -like 'System.*' -or $_.Name -in 'mscorlib.dll', 'netstandard.dll' } |
        ForEach-Object { "/r:`"$($_.FullName)`"" }) + "`"$PSScriptRoot\Catalogue.cs`""
Set-Content "$work\catalogue.rsp" $rsp -Encoding UTF8
& "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /noconfig "@$work\catalogue.rsp"
if ($LASTEXITCODE) { throw 'The catalogue tool did not build.' }
'{"runtimeOptions":{"tfm":"net8.0","framework":{"name":"Microsoft.WindowsDesktop.App","version":"8.0.0"}}}' |
    Set-Content "$work\Catalogue.runtimeconfig.json" -Encoding ASCII
$env:PATH = "$acad;$env:PATH"
& dotnet "$work\Catalogue.dll" "$root\build\plugin-$Year\Civil3DMcp.dll" "$work\nodal.json" "$acad;$acad\ACA;$acad\C3D"
if ($LASTEXITCODE) { throw 'The catalogue was not written.' }
python "$root\scripts\generate_nodal_catalogue.py" "$work\nodal.json"
exit $LASTEXITCODE
