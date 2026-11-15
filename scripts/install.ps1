# Build and install this checkout; never download an unrelated vendor binary.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot
try {
    & cargo build --locked --release --bin image-generation-tool
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & (Join-Path $projectRoot 'target/release/image-generation-tool.exe') install @args
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
