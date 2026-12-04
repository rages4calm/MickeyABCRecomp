param([string]$Game, [switch]$SkipLauncher)
$ErrorActionPreference='Stop'
$projectRoot=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
Set-Location -LiteralPath $projectRoot
$toolSpecs=Get-Content (Join-Path $PSScriptRoot 'toolchains.json') -Raw | ConvertFrom-Json
$cacheRoot=Join-Path $env:LOCALAPPDATA 'MickeyABCRecomp\Toolchains'
New-Item -ItemType Directory -Force -Path $cacheRoot | Out-Null
function Get-PortableTool([string]$name) {
    $spec=$toolSpecs.$name
    $digest=if($spec.sha256){$spec.sha256}else{$spec.sha512}
    $destination=Join-Path $cacheRoot ($name+'-'+$digest.Substring(0,12))
    $entry=Join-Path $destination $spec.entry
    if(Test-Path -LiteralPath $entry){return $entry}
    Write-Host "Downloading verified $name toolchain..."
    $archive=Join-Path $cacheRoot ([IO.Path]::GetFileName(([Uri]$spec.url).AbsolutePath))
    if(!(Test-Path -LiteralPath $archive)){Invoke-WebRequest -Uri $spec.url -OutFile $archive -UseBasicParsing}
    $algorithm=if($spec.sha256){'SHA256'}else{'SHA512'}
    $actual=(Get-FileHash -LiteralPath $archive -Algorithm $algorithm).Hash.ToLowerInvariant()
    if($actual -ne $digest){throw "Checksum mismatch for $name. Remove $archive and retry."}
    New-Item -ItemType Directory -Force -Path $destination | Out-Null
    if($archive.EndsWith('.zip')){Expand-Archive -LiteralPath $archive -DestinationPath $destination -Force}
    else{& tar -xzf $archive -C $destination;if($LASTEXITCODE -ne 0){throw "Unable to extract $name"}}
    if(!(Test-Path -LiteralPath $entry)){throw "Missing $name after extraction"}
    return $entry
}
function Run-Step([string]$program,[string[]]$arguments){
    & $program @arguments
    if($LASTEXITCODE -ne 0){throw "$([IO.Path]::GetFileName($program)) failed with exit code $LASTEXITCODE"}
}
try {
    Write-Host '[1/7] Preparing local build tools'
    $pythonTool=Get-PortableTool 'python'
    $clangTool=Get-PortableTool 'llvm'
    $cmakeTool=Get-PortableTool 'cmake'
    $ninjaTool=Get-PortableTool 'ninja'
    $sdlConfig=Get-PortableTool 'sdl2'
    $env:PATH=([IO.Path]::GetDirectoryName($clangTool))+';'+([IO.Path]::GetDirectoryName($ninjaTool))+';'+$env:PATH
    Write-Host '[2/7] Checking the original game files'
    if(!$Game){$Game=Join-Path $projectRoot 'game_data/vga'}
    Run-Step $pythonTool @('tools/import_game.py',$Game)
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
