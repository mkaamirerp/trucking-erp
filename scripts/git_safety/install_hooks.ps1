# Install pre-commit hook (Windows + Git for Windows).
$ErrorActionPreference = "Stop"
$Root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$Hook = Join-Path $Root ".git\hooks\pre-commit"
$Guard = Join-Path $Root "scripts\git_safety\staged_content_guard.py"
$GuardUnix = ($Guard -replace '\\', '/')
$lines = @(
    "#!/bin/sh",
    "python `"$GuardUnix`"",
    'exit $?'
)
[System.IO.File]::WriteAllText($Hook, ($lines -join "`n") + "`n")
Write-Host "Installed pre-commit hook -> staged_content_guard.py"
