$toolSpecs=Get-Content (Join-Path $PSScriptRoot 'toolchains.json') -Raw | ConvertFrom-Json
$cacheRoot=Join-Path $env:LOCALAPPDATA 'MickeyABCRecomp\Toolchains'
New-Item -ItemType Directory -Force -Path $cacheRoot | Out-Null
function Get-PortableTool([string]$name) {
    $spec=$toolSpecs.$name
    $digest=if($spec.sha256){$spec.sha256}else{$spec.sha512}
    $destination=Join-Path $cacheRoot ($name+'-'+$digest.Substring(0,12)+'.verified')
    $entry=Join-Path $destination $spec.entry
    # Serialize this tool's first extraction across concurrently opened game folders.
    $lockPath=$destination+'.lock'
    $deadline=[DateTime]::UtcNow.AddMinutes(15)
    do {
        try {$lock=[IO.File]::Open($lockPath,'OpenOrCreate','ReadWrite','None'); break}
        catch [IO.IOException] {if([DateTime]::UtcNow -ge $deadline){throw}; Start-Sleep -Milliseconds 200}
    } while($true)
    $stage=$null
    $download=$null
    try {
        $complete=Join-Path $destination '.complete'
        if([IO.File]::Exists($entry) -and [IO.File]::Exists($complete)){return $entry}
        $archive=Join-Path $cacheRoot ([IO.Path]::GetFileName(([Uri]$spec.url).AbsolutePath))
        $download=$archive+'.'+[Guid]::NewGuid().ToString('N')+'.part'
        $algorithm=if($spec.sha256){'SHA256'}else{'SHA512'}
        if(![IO.File]::Exists($archive) -or (Get-ArchiveDigest $archive $algorithm) -ne $digest) {
            Write-Host "Downloading verified $name toolchain..."
            $curl=Join-Path $env:SystemRoot 'System32/curl.exe'
            if([IO.File]::Exists($curl)) {
                Run-Step $curl @('--fail','--location','--silent','--show-error','--retry','2','--connect-timeout','30','--max-time','900','--output',$download,$spec.url)
            } else {
                Invoke-WebRequest -Uri $spec.url -OutFile $download -UseBasicParsing
            }
            if((Get-ArchiveDigest $download $algorithm) -ne $digest){throw "Checksum mismatch for $name. Run Setup again to retry."}
            if([IO.File]::Exists($archive)){[IO.File]::Delete($archive)}
            [IO.File]::Move($download,$archive)
        }
        Write-Host "Extracting $name..."
        $stage=$destination+'.'+[Guid]::NewGuid().ToString('N')+'.stage'
        [IO.Directory]::CreateDirectory($stage) | Out-Null
        Run-Step (Join-Path $env:SystemRoot 'System32/tar.exe') @('-xf',$archive,'-C',$stage)
        if(![IO.File]::Exists((Join-Path $stage $spec.entry))){throw "Missing $name after extraction"}
        [IO.File]::WriteAllText((Join-Path $stage '.complete'),$digest)
        if([IO.Directory]::Exists($destination)){
            # Keep a damaged cache for diagnosis; other installed games can have open handles.
            [IO.Directory]::Move($destination,$destination+'.damaged-'+[Guid]::NewGuid().ToString('N'))
        }
        [IO.Directory]::Move($stage,$destination)
        return $entry
    } finally {
        if($download -and [IO.File]::Exists($download)){[IO.File]::Delete($download)}
        if($stage -and [IO.Directory]::Exists($stage) -and ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($stage)) -eq [IO.Path]::GetFullPath($cacheRoot))){[IO.Directory]::Delete($stage,$true)}
        $lock.Dispose()
    }
}
function Get-DotnetSdk {
    $dotnetTool=Get-Command dotnet -ErrorAction SilentlyContinue
    # A PC with only the .NET runtime also has a dotnet command, but it prints no version.
    if($dotnetTool -and "$(& $dotnetTool.Source --version)" -match '^\d{2,}\.'){return $dotnetTool.Source}
    return Get-PortableTool 'dotnet'
}
function Get-ArchiveDigest([string]$path,[string]$algorithm) {
    $hash=[Security.Cryptography.HashAlgorithm]::Create($algorithm)
    $stream=[IO.File]::OpenRead($path)
    try{return [BitConverter]::ToString($hash.ComputeHash($stream)).Replace('-','').ToLowerInvariant()}
    finally{$stream.Dispose();$hash.Dispose()}
}
function Run-Step([string]$program,[string[]]$arguments){
    & $program @arguments
    if($LASTEXITCODE -ne 0){throw "$([IO.Path]::GetFileName($program)) failed with exit code $LASTEXITCODE"}
}
