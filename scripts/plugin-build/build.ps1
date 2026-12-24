<#
Builds the AutoCAD / Civil 3D plugin with no .NET SDK: it uses the C# compiler inside AutoCAD, the .NET runtime and
the .NET reference assemblies. With an SDK, "dotnet build civil3d-plugin" works too.
  build.ps1 [-Year 2026] [-OutDir release\Civil3DMcp.bundle\Contents] [-RefRoot <folder of microsoft.*.app.ref packages>]
#>
param([string]$Year = '2026', [string]$OutDir, [string]$AcadDir, [string]$RefRoot = "$env:USERPROFILE\.nuget\packages", [switch]$Tests)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
if (-not $AcadDir) { $AcadDir = "$env:ProgramFiles\Autodesk\AutoCAD $Year" }
if (-not $OutDir) { $OutDir = "$root\build\plugin-$Year" }
$work = "$root\build\compiler"
New-Item -ItemType Directory -Force $work, $OutDir | Out-Null
$OutDir = (Resolve-Path $OutDir).Path

function RefDir([string]$name) {
    $v = Get-ChildItem "$RefRoot\$name" -Directory | Where-Object Name -like '8.0.*' | Sort-Object { [version]$_.Name } | Select-Object -Last 1
    if (-not $v) { throw "$name 8.0 not found under $RefRoot" }
    "$($v.FullName)\ref\net8.0"
}
$fx = @(Get-ChildItem (RefDir 'microsoft.netcore.app.ref') -Filter *.dll)
function Merge($first, $more) { $n = @{}; $first | ForEach-Object { $n[$_.Name] = $true }; @($first) + @($more | Where-Object { -not $n[$_.Name] }) }

# 1. The small compiler driver, built with the csc.exe that ships with Windows.
$csc = "$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$driver = "$work\Compile.dll"
$rsp = @('/nologo', '/nostdlib+', '/target:exe', '/nowarn:1701,1702,1685', "/out:`"$driver`"") +
    ($fx | Where-Object { $_.Name -like 'System.*' -or $_.Name -in 'mscorlib.dll', 'netstandard.dll' } | ForEach-Object { "/r:`"$($_.FullName)`"" }) +
    @("/r:`"$AcadDir\Microsoft.CodeAnalysis.dll`"", "/r:`"$AcadDir\Microsoft.CodeAnalysis.CSharp.dll`"", "`"$PSScriptRoot\Compile.cs`"")
Set-Content "$work\csc.rsp" $rsp -Encoding UTF8
& $csc /noconfig "@$work\csc.rsp"
if ($LASTEXITCODE) { throw 'The compiler driver did not build.' }
'{"runtimeOptions":{"tfm":"net8.0","rollForward":"LatestMajor","framework":{"name":"Microsoft.NETCore.App","version":"8.0.0"}}}' |
    Set-Content "$work\Compile.runtimeconfig.json" -Encoding ASCII

# 2. The plugin itself. AutoCAD 2025 / 2026 run on .NET 8, 2027 on .NET 10 (the installed runtime serves as its reference).
if ([int]$Year -ge 2027) {
    $shared = "$env:ProgramFiles\dotnet\shared"
    $managed = { param($p) $d = Get-ChildItem "$shared\$p" -Directory | Where-Object Name -like '10.*' | Select-Object -Last 1
        Get-ChildItem $d.FullName -Filter *.dll | Where-Object { try { [void][Reflection.AssemblyName]::GetAssemblyName($_.FullName); $true } catch { $false } } }
    $fx = Merge (& $managed 'Microsoft.NETCore.App') (& $managed 'Microsoft.WindowsDesktop.App')
} else {
    $fx = Merge $fx (Get-ChildItem (RefDir 'microsoft.windowsdesktop.app.ref') -Filter *.dll)
}
$lines = @("acad=$AcadDir", "root=$root")
if ($Tests) {
    $src = @(Get-ChildItem "$root\civil3d-plugin.Tests" -Filter *.cs) + @(Get-ChildItem "$root\civil3d-plugin\Scan", "$root\civil3d-plugin\Geo" -Filter *.cs) +
        @(Get-Item "$root\civil3d-plugin\Security.cs")
    $lines += "out=$OutDir\PluginTests.dll", 'exe=1'
    Copy-Item "$work\Compile.runtimeconfig.json" "$OutDir\PluginTests.runtimeconfig.json" -Force
} else {
    $src = Get-ChildItem "$root\civil3d-plugin" -Recurse -Filter *.cs | Where-Object FullName -notmatch '\\(bin|obj)\\'
    $lines += "out=$OutDir\Civil3DMcp.dll", 'define=ACA', 'define=CIVIL', 'define=ROSLYN'
    $lines += 'accoremgd', 'acdbmgd', 'acmgd', 'AcWindows', 'AdWindows', 'Microsoft.CodeAnalysis', 'Microsoft.CodeAnalysis.CSharp' | ForEach-Object { "ref=$AcadDir\$_.dll" }
    $lines += 'AecBaseMgd', 'AecArchMgd', 'AecPropDataMgd', 'AecStructureMgd', 'AecBaseUtilsMgd', 'AecProjectBaseMgd', 'AecCoreMgd' | ForEach-Object { "ref=$AcadDir\ACA\$_.dll" }
    $lines += 'AeccDbMgd', 'AeccPressurePipesMgd', 'AeccDataShortcutMgd' | ForEach-Object { "ref=$AcadDir\C3D\$_.dll" }
}
$lines += $fx | ForEach-Object { "ref=$($_.FullName)" }
$lines += $src | ForEach-Object { "src=$($_.FullName)" }
[IO.File]::WriteAllLines("$work\plugin.txt", $lines)
& dotnet $driver "$work\plugin.txt"
exit $LASTEXITCODE
