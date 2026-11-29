param(
    [ValidatePattern('^\d+\.\d+\.\d+([-.][0-9A-Za-z.-]+)?$')]
    [string]$Version = '2.2.1'
)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$distDir = Join-Path $repoRoot 'dist'
$workDir = Join-Path $repoRoot 'build'
$exePath = Join-Path $distDir 'BudgetWise AI.exe'
$installerDir = Join-Path $distDir 'installer'
$specPath = Join-Path $repoRoot 'build_config.spec'
$issPath = Join-Path $repoRoot 'installer\BudgetWiseAI.iss'

Push-Location $repoRoot
try {
    Remove-Item -LiteralPath $distDir -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $workDir -Recurse -Force -ErrorAction SilentlyContinue

    python -m PyInstaller --noconfirm --clean --distpath $distDir --workpath $workDir $specPath
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE."
    }
    if (-not (Test-Path -LiteralPath $exePath -PathType Leaf)) {
        throw "PyInstaller completed but the expected executable was not created: $exePath"
    }

    $compiler = Get-Command 'ISCC.exe' -ErrorAction SilentlyContinue
    $compilerPath = if ($compiler) { $compiler.Source } else { $null }
    if (-not $compilerPath) {
        $candidatePaths = @(
            (Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 7\ISCC.exe'),
            (Join-Path $env:ProgramFiles 'Inno Setup 7\ISCC.exe'),
            (Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'),
            (Join-Path $env:ProgramFiles 'Inno Setup 6\ISCC.exe')
        )
        $compilerPath = $candidatePaths | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    }
    if (-not $compilerPath) {
        throw 'Inno Setup compiler ISCC.exe was not found. Install Inno Setup 7, reopen PowerShell, then rerun this script.'
    }

    & $compilerPath "/DMyAppVersion=$Version" "/DProjectRoot=$repoRoot" "/DInstallerOutputDir=$installerDir" $issPath
    if ($LASTEXITCODE -ne 0) {
        throw "Inno Setup failed with exit code $LASTEXITCODE."
    }

    $installerPath = Join-Path $installerDir "BudgetWiseAI-Setup-$Version.exe"
    if (-not (Test-Path -LiteralPath $installerPath -PathType Leaf)) {
        throw "Inno Setup completed but the expected installer was not created: $installerPath"
    }

    Write-Host "Build complete:`n  $exePath`n  $installerPath"
}
finally {
    Pop-Location
}
