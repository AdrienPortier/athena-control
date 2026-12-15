<#
.SYNOPSIS
  Autonomous overnight launcher for Athena QD + local Ollama LLM evolution.
.EXAMPLE
  powershell -File tools/run_night_evolution.ps1 -MaxHours 8 -Workers 10
  powershell -File tools/run_night_evolution.ps1 -DryRun
#>
param(
    [double]$MaxHours = 8.0,
    [int]$Workers = 10,
    [int]$Iterations = 12,
    [string]$Model = "qwen2.5-coder:7b",
    [switch]$Resume,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

# Ensure Ollama uses E:\ollama\models so C: is never filled
if (-not $env:OLLAMA_MODELS) {
    $env:OLLAMA_MODELS = "E:\ollama\models"
}

$pyArgs = @(
    "tools/run_night_evolution.py",
    "--max-hours", $MaxHours,
    "--workers", $Workers,
    "--iterations", $Iterations,
    "--model", $Model
)
if ($Resume) { $pyArgs += "--resume" }
if ($DryRun) { $pyArgs += "--dry-run" }

Write-Host "[Athena Night Evolution] Starting: python $($pyArgs -join ' ')"
& python @pyArgs
exit $LASTEXITCODE
