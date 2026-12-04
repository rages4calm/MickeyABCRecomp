param([string]$Game, [switch]$SkipLauncher)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$projectRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
Set-Location -LiteralPath $projectRoot
. (Join-Path $PSScriptRoot 'portable_tools.ps1')
try {
    Write-Host '[1/7] Checking the original game files'
    $pythonTool=Get-PortableTool 'python'
    if(!$Game){$Game=Join-Path $projectRoot 'game_data/vga'}
    Run-Step $pythonTool @('tools/import_game.py',$Game)
    Write-Host '[2/7] Preparing local build tools'
    $clangTool=Get-PortableTool 'llvm'
    $cmakeTool=Get-PortableTool 'cmake'
    $ninjaTool=Get-PortableTool 'ninja'
    $sdlConfig=Get-PortableTool 'sdl2'
    $env:PATH=([IO.Path]::GetDirectoryName($clangTool))+';'+([IO.Path]::GetDirectoryName($ninjaTool))+';'+$env:PATH
    Write-Host '[3/7] Translating the game to native C'
    Run-Step $pythonTool @('tools/lift_mickey.py')
    Write-Host '[4/7] Configuring the native build'
    $buildDirectory=Join-Path $projectRoot '.local/player-build'
    Run-Step $cmakeTool @('-S','.','-B',$buildDirectory,'-G','Ninja',('-DCMAKE_C_COMPILER='+$clangTool),('-DCMAKE_CXX_COMPILER='+ (Join-Path ([IO.Path]::GetDirectoryName($clangTool)) 'clang++.exe')),('-DCMAKE_MAKE_PROGRAM='+$ninjaTool),('-DSDL2_DIR='+[IO.Path]::GetDirectoryName($sdlConfig)))
    Write-Host '[5/7] Building the native game'
    Run-Step $cmakeTool @('--build',$buildDirectory,'-j','8')
    $nativeDir=Join-Path $projectRoot 'Game'
    New-Item -ItemType Directory -Force -Path $nativeDir | Out-Null
    Copy-Item -LiteralPath (Join-Path $buildDirectory 'MickeyABC.exe') -Destination $nativeDir -Force
    $sdlRoot=Split-Path (Split-Path (Split-Path (Split-Path $sdlConfig -Parent) -Parent) -Parent) -Parent
    Copy-Item -LiteralPath (Join-Path $sdlRoot 'bin/SDL2.dll') -Destination $nativeDir -Force
    Get-ChildItem -LiteralPath ([IO.Path]::GetDirectoryName($clangTool)) -Filter '*.dll' | Where-Object {$_.Name -match '^(libc\+\+|libunwind|libwinpthread|libgcc|libstdc\+\+)'} | Copy-Item -Destination $nativeDir -Force
    Write-Host '[6/7] Building your Companion launcher'
    if(!$SkipLauncher){
        $dotnetTool=Get-Command dotnet -ErrorAction SilentlyContinue
        if(!$dotnetTool -or [int]((& $dotnetTool.Source --version).Split('.')[0]) -lt 10){$dotnetPath=Get-PortableTool 'dotnet'}else{$dotnetPath=$dotnetTool.Source}
        New-Item -ItemType Directory -Force -Path 'packages/companion' | Out-Null
        foreach($project in @('Core','Updates','Windows')){Run-Step $dotnetPath @('pack',("third_party/companion_launcher/src/Companion.Launcher.$project"),'-c','Release','-o','packages/companion')}
        Run-Step $dotnetPath @('publish','launcher/Game.Companion.csproj','-c','Release','-r','win-x64','--self-contained','true','-o','Companion')
    }
    Write-Host '[7/7] Ready to play'
    Write-Host 'Open Play.cmd. Original game files stay on this computer.'
} catch {Write-Error ("Setup stopped: "+$_.Exception.Message);exit 1}
