$ErrorActionPreference = "Stop"

$repoReentryScript = Join-Path $PSScriptRoot "repo_reentry.py"

function Test-Python310 {
    param([Parameter(Mandatory = $true)][string]$Executable)

    if (-not (Test-Path -LiteralPath $Executable -PathType Leaf)) {
        return $false
    }
    & $Executable -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" 2>$null
    return $LASTEXITCODE -eq 0
}

$candidates = [System.Collections.Generic.List[string]]::new()
$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
if ($pythonCommand -and $pythonCommand.Source -notlike "*\Microsoft\WindowsApps\python.exe") {
    $candidates.Add($pythonCommand.Source)
}

$pyCommand = Get-Command py -ErrorAction SilentlyContinue
if ($pyCommand) {
    & $pyCommand.Source -3 -c "import sys; print(sys.executable if sys.version_info >= (3, 10) else '')" 2>$null | ForEach-Object {
        if ($_ -and $_.Trim()) { $candidates.Add($_.Trim()) }
    }
}

$uvCommand = Get-Command uv -ErrorAction SilentlyContinue
if ($uvCommand) {
    & $uvCommand.Source python find ">=3.10" 2>$null | ForEach-Object {
        if ($_ -and $_.Trim()) { $candidates.Add($_.Trim()) }
    }
}

$localPythonRoot = Join-Path $env:LOCALAPPDATA "Programs\Python"
if (Test-Path -LiteralPath $localPythonRoot -PathType Container) {
    Get-ChildItem -LiteralPath $localPythonRoot -Directory -ErrorAction SilentlyContinue |
        ForEach-Object { $candidates.Add((Join-Path $_.FullName "python.exe")) }
}

$codexRuntimeRoot = Join-Path $env:USERPROFILE ".cache\codex-runtimes"
if (Test-Path -LiteralPath $codexRuntimeRoot -PathType Container) {
    Get-ChildItem -LiteralPath $codexRuntimeRoot -Filter python.exe -File -Recurse -ErrorAction SilentlyContinue |
        Select-Object -First 5 |
        ForEach-Object { $candidates.Add($_.FullName) }
}

foreach ($candidate in $candidates | Select-Object -Unique) {
    if (Test-Python310 -Executable $candidate) {
        & $candidate $repoReentryScript @args
        exit $LASTEXITCODE
    }
}

Write-Error "Repo Reentry requires Python 3.10+. Install Python or uv, then retry. No usable interpreter was found."
exit 2
