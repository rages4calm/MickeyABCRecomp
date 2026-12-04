param([string]$Game, [switch]$SkipLauncher, [switch]$OnlyIfNeeded)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$projectRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
Set-Location -LiteralPath $projectRoot
. (Join-Path $PSScriptRoot 'portable_tools.ps1')
function Write-Stage([int]$number,[string]$fraction,[string]$message){
    if($env:RECOMPLAUNCHER -eq '1'){Write-Host "progress $fraction $message"}
    else{Write-Host "[$number/7] $message"}
}
function Install-Binary([string]$sourcePath,[string]$directory){
    $target=Join-Path $directory ([IO.Path]::GetFileName($sourcePath))
    if([IO.File]::Exists($target) -and (Get-ArchiveDigest $sourcePath 'SHA256') -eq (Get-ArchiveDigest $target 'SHA256')){return}
    $pending=$target+'.'+[Guid]::NewGuid().ToString('N')+'.tmp'
    try {
        [IO.File]::Copy($sourcePath,$pending)
        if([IO.File]::Exists($target)){[IO.File]::Replace($pending,$target,[System.Management.Automation.Language.NullString]::Value)}
        else{[IO.File]::Move($pending,$target)}
    } finally {if([IO.File]::Exists($pending)){[IO.File]::Delete($pending)}}
}
try {
    $stateDir=Join-Path $projectRoot '.local'
    [IO.Directory]::CreateDirectory($stateDir) | Out-Null
    $lockPath=Join-Path $stateDir 'native-setup.lock'
    $deadline=[DateTime]::UtcNow.AddMinutes(20)
    do {
        try { $setupLock=[IO.File]::Open($lockPath,'OpenOrCreate','ReadWrite','None'); break }
        catch [IO.IOException] { if([DateTime]::UtcNow -ge $deadline){throw}; Start-Sleep -Milliseconds 250 }
    } while($true)
    Write-Stage 1 '0.03' 'Checking the original game files'
    $pythonTool=Get-PortableTool 'python'
    if(!$Game){
        $Game=Join-Path $projectRoot 'game_data/vga'
        if($env:RECOMPLAUNCHER_DATA){
            $kept=Join-Path $env:RECOMPLAUNCHER_DATA 'original-vga'
            if([IO.Directory]::Exists($kept)){$Game=$kept}
        }
    }
    Run-Step $pythonTool @('tools/import_game.py',$Game)
    if($env:RECOMPLAUNCHER_DATA){Run-Step $pythonTool @('tools/import_game.py','game_data/vga','--keep-managed')}
    if($OnlyIfNeeded -and $SkipLauncher){
        & $pythonTool 'tools/build_stamp.py' '--check'
        if($LASTEXITCODE -eq 0){Write-Host 'progress 1 Already built';return}
    }
    [IO.File]::Delete((Join-Path $stateDir 'native-build.id'))
    Write-Stage 2 '0.10' 'Preparing local build tools'
    $clangTool=Get-PortableTool 'llvm'
    $cmakeTool=Get-PortableTool 'cmake'
    $ninjaTool=Get-PortableTool 'ninja'
    $sdlConfig=Get-PortableTool 'sdl2'
    $env:PATH=([IO.Path]::GetDirectoryName($clangTool))+';'+([IO.Path]::GetDirectoryName($ninjaTool))+';'+$env:PATH
    Write-Stage 3 '0.42' 'Translating the game to native C'
    Run-Step $pythonTool @('tools/lift_mickey.py')
    Write-Stage 4 '0.56' 'Configuring the native build'
    $buildDirectory=Join-Path $projectRoot '.local/player-build'
    Run-Step $cmakeTool @('-S','.','-B',$buildDirectory,'-G','Ninja',('-DCMAKE_C_COMPILER='+$clangTool),('-DCMAKE_CXX_COMPILER='+ (Join-Path ([IO.Path]::GetDirectoryName($clangTool)) 'clang++.exe')),('-DCMAKE_MAKE_PROGRAM='+$ninjaTool),('-DSDL2_DIR='+[IO.Path]::GetDirectoryName($sdlConfig)))
    Write-Stage 5 '0.62' 'Building the native game'
    Run-Step $cmakeTool @('--build',$buildDirectory,'-j','8')
    $nativeDir=Join-Path $projectRoot 'Game'
    New-Item -ItemType Directory -Force -Path $nativeDir | Out-Null
    Install-Binary (Join-Path $buildDirectory 'MickeyABC.exe') $nativeDir
    $sdlRoot=Split-Path (Split-Path (Split-Path (Split-Path $sdlConfig -Parent) -Parent) -Parent) -Parent
    Install-Binary (Join-Path $sdlRoot 'bin/SDL2.dll') $nativeDir
    Get-ChildItem -LiteralPath ([IO.Path]::GetDirectoryName($clangTool)) -Filter '*.dll' | Where-Object {$_.Name -match '^(libc\+\+|libunwind|libwinpthread|libgcc|libstdc\+\+)'} | ForEach-Object {Install-Binary $_.FullName $nativeDir}
    Run-Step $pythonTool @('tools/build_stamp.py','--write')
    if(!$SkipLauncher){
        Write-Stage 6 '0.90' 'Preparing your Companion launcher'
        $dotnetTool=Get-Command dotnet -ErrorAction SilentlyContinue
        if(!$dotnetTool -or [int]((& $dotnetTool.Source --version).Split('.')[0]) -lt 10){$dotnetPath=Get-PortableTool 'dotnet'}else{$dotnetPath=$dotnetTool.Source}
        Run-Step $dotnetPath @('publish','launcher/Game.Companion.csproj','-c','Release','-r','win-x64','--self-contained','true','-o','Companion')
    }
    Write-Stage 7 '1' 'Ready to play'
    Write-Host 'Open Play.cmd. Original game files stay on this computer.'
} catch {[Console]::Error.WriteLine('Setup stopped: '+$_.Exception.Message);exit 1}
finally {if($setupLock){$setupLock.Dispose()}}
