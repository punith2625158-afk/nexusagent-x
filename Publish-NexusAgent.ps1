$ErrorActionPreference = 'Stop'
$repo = 'https://github.com/punith2625158-afk/nexusagent-x.git'
function Invoke-Git {
    & git @args
    if ($LASTEXITCODE -ne 0) { throw "Git failed: $($args[0]) (exit $LASTEXITCODE)." }
}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Install Git for Windows first.' }
$root = $PSScriptRoot
$manifest = Get-Content -Raw (Join-Path $root 'source-manifest.json') | ConvertFrom-Json
foreach ($entry in $manifest.files) {
    $file = Join-Path $root $entry.path
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash.ToLowerInvariant() -ne $entry.sha256) { throw "Archive integrity check failed: $($entry.path)" }
}
$dest = Join-Path ([System.IO.Path]::GetTempPath()) ('nexusagent-publish-' + [guid]::NewGuid().ToString('N'))
Invoke-Git clone --branch main $repo $dest
Push-Location $dest
try {
    Invoke-Git config core.autocrlf false
    foreach ($entry in $manifest.files) {
        $target = Join-Path $dest $entry.path
        $dir = Split-Path -Parent $target
        [void](New-Item -ItemType Directory -Force -Path $dir)
        Copy-Item -LiteralPath (Join-Path $root $entry.path) -Destination $target -Force
        Invoke-Git add --force -- $entry.path
    }
    Copy-Item -LiteralPath (Join-Path $root 'source-manifest.json') -Destination $dest -Force
    Invoke-Git add -- source-manifest.json
    & git diff --cached --quiet
    if ($LASTEXITCODE -eq 1) { Invoke-Git commit -m 'Import NexusAgent X v2.1 and private cloud test environment' }
    elseif ($LASTEXITCODE -ne 0) { throw 'Could not inspect staged changes.' }
    Invoke-Git push origin main
    $local = (Invoke-Git rev-parse HEAD).Trim()
    $remoteLine = Invoke-Git ls-remote origin refs/heads/main
    $remote = ($remoteLine -split '\s+')[0]
    if ($remote -ne $local) { throw 'Remote commit does not match local commit.' }
    foreach ($entry in $manifest.files) {
        $actual = (Invoke-Git rev-parse "HEAD:$($entry.path)").Trim()
        $expected = (Invoke-Git hash-object --no-filters -- $entry.path).Trim()
        if ($actual -ne $expected) { throw "Committed bytes differ: $($entry.path)" }
    }
    Write-Host "Published and verified $($manifest.files.Count) manifest files at $remote" -ForegroundColor Green
    Write-Host 'https://github.com/punith2625158-afk/nexusagent-x/actions'
} finally { Pop-Location; Write-Host "Working clone: $dest" }
