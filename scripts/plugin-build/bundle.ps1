<#
Builds the plugin for every AutoCAD / Civil 3D release installed here and packs the autoloader bundle with its installer:
  build\release\Civil3DMcp.bundle and build\release\civil3d-plugin-<version>.zip
#>
param([string[]]$Years = @('2026', '2027'))
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
$out = "$root\build\release"
$bundle = "$out\Civil3DMcp.bundle"
if (Test-Path $bundle) { Remove-Item $bundle -Recurse -Force }
New-Item -ItemType Directory -Force $bundle | Out-Null
foreach ($year in $Years) {
    & powershell -NoProfile -ExecutionPolicy Bypass -File "$PSScriptRoot\build.ps1" -Year $year -OutDir "$bundle\Contents\$year"
    if ($LASTEXITCODE) { throw "The $year plugin did not build." }
}
Copy-Item "$root\civil3d-plugin\Bundle\PackageContents.xml" $bundle
Copy-Item "$root\LICENSE", "$root\NOTICE" $bundle
Copy-Item "$root\third_party\licenses" "$bundle\licenses" -Recurse
Copy-Item "$PSScriptRoot\install.ps1" $out -Force
$version = ([xml](Get-Content "$bundle\PackageContents.xml" -Raw)).ApplicationPackage.AppVersion
$zip = "$out\civil3d-plugin-$version.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path $bundle, "$out\install.ps1" -DestinationPath $zip
"$zip  SHA256 $((Get-FileHash $zip).Hash)"
