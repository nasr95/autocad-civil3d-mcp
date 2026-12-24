<#
Installs the AutoCAD / Civil 3D plugin for the current user, or removes it. No administrator rights are needed.
  install.ps1              copy Civil3DMcp.bundle (beside this file, or build\release) to the autoloader folder
  install.ps1 -Uninstall   remove it
An installed version is moved to %LOCALAPPDATA%\Civil3DMcp\backup first, never deleted.
#>
param([string]$Bundle, [switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$target = Join-Path $env:APPDATA 'Autodesk\ApplicationPlugins\Civil3DMcp.bundle'
if (Get-Process acad -ErrorAction SilentlyContinue) { throw 'Close AutoCAD / Civil 3D first, then run this again.' }
if (-not $Uninstall) {
    if (-not $Bundle) {
        $Bundle = @("$PSScriptRoot\Civil3DMcp.bundle", "$PSScriptRoot\..\..\build\release\Civil3DMcp.bundle") |
            Where-Object { Test-Path "$_\PackageContents.xml" } | Select-Object -First 1
    }
    if (-not $Bundle -or -not (Test-Path "$Bundle\PackageContents.xml")) {
        throw 'Civil3DMcp.bundle was not found. Download civil3d-plugin-<version>.zip from the releases page and unzip it, or run bundle.ps1.'
    }
}
if (Test-Path $target) {
    $backup = Join-Path $env:LOCALAPPDATA ('Civil3DMcp\backup\Civil3DMcp.bundle-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    New-Item -ItemType Directory -Force (Split-Path $backup) | Out-Null
    Move-Item $target $backup
    "The installed version was moved to $backup"
}
if ($Uninstall) { 'The plugin is removed.'; return }
New-Item -ItemType Directory -Force (Split-Path $target) | Out-Null
Copy-Item $Bundle $target -Recurse
Get-ChildItem $target -Recurse -File | Unblock-File
"Installed: $target"
'Start Civil 3D: the command line says Civil 3D MCP is ready (MCPSTATUS shows the port).'
