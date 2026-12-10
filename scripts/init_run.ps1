param(
    [switch]$Force
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$RunsDir = Join-Path $Root "runs"
$FixturesDir = Join-Path $Root "fixtures"

$Harnesses = @("claude_code", "workbuddy")
$Tasks = @("T01", "T02", "T03", "T04", "T05", "T06", "T07", "T08", "T09")

if ((Test-Path $RunsDir) -and (-not $Force)) {
    Write-Host "[WARN] Directory '$RunsDir' already exists." -ForegroundColor Yellow
    Write-Host "       Re-run with -Force to wipe and re-initialize all run workspaces." -ForegroundColor Yellow
    exit 1
}

if ((Test-Path $RunsDir) -and $Force) {
    Write-Host "[INFO] Removing existing '$RunsDir'..." -ForegroundColor Cyan
    Remove-Item -Recurse -Force $RunsDir
}

# Ensure T07 dirty dataset exists before copying
$T07RawDir = Join-Path $FixturesDir "T07_dirty_data\raw_data"
if (-not (Test-Path $T07RawDir)) {
    Write-Host "[INFO] Generating T07 dirty dataset..." -ForegroundColor Cyan
    python (Join-Path $PSScriptRoot "generate_t07_data.py")
    if ($LASTEXITCODE -ne 0) { throw "Failed to generate T07 data" }
}

foreach ($h in $Harnesses) {
    foreach ($t in $Tasks) {
        $target = Join-Path $RunsDir (Join-Path $h $t)
        New-Item -ItemType Directory -Force -Path $target | Out-Null

        if ($t -eq "T05") {
            Copy-Item -Recurse -Force (Join-Path $FixturesDir "T05_bugfix_repo\*") $target
            git -C $target init -q
            git -C $target config core.autocrlf false
            git -C $target config user.email "bench@local.test"
            git -C $target config user.name "Benchmark Init"
            git -C $target add -A
            git -C $target commit -q -m "chore: initial T05 bugfix repo snapshot"
        }
        elseif ($t -eq "T06") {
            Copy-Item -Recurse -Force (Join-Path $FixturesDir "T06_refactor_legacy\*") $target
            git -C $target init -q
            git -C $target config core.autocrlf false
            git -C $target config user.email "bench@local.test"
            git -C $target config user.name "Benchmark Init"
            git -C $target add -A
            git -C $target commit -q -m "chore: initial T06 legacy monolith snapshot"
        }
        elseif ($t -eq "T07") {
            Copy-Item -Recurse -Force (Join-Path $FixturesDir "T07_dirty_data\*") $target
        }
    }
}

Write-Host ""
Write-Host "[DONE] Initialized clean isolated workspaces for claude_code and workbuddy:" -ForegroundColor Green
Write-Host "       $RunsDir\claude_code\T01 .. T09"
Write-Host "       $RunsDir\workbuddy\T01 .. T09"
Write-Host "       (Note: T10 continues directly inside each harness's T03 session & directory)" -ForegroundColor Cyan
