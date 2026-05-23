#Requires -Version 5.1
<#
.SYNOPSIS
    PDF-to-Markdown CLI wrapper that auto-discovers the project venv.
.DESCRIPTION
    Runs pdf2md via the local virtual environment without requiring
    manual activation.  Also prepends the venv Scripts directory to
    PATH so that marker_single can be discovered by shutil.which.
.EXAMPLE
    .\pdf2md.ps1 convert input.pdf --device cpu
    .\pdf2md.ps1 batch ./pdfs/ -o ./out/
    .\pdf2md.ps1 config
#>

$ErrorActionPreference = "Stop"

# Resolve script directory (works whether dot-sourced or invoked directly)
$scriptDir = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
$venvDir   = Join-Path $scriptDir "venv"
$venvPy    = Join-Path $venvDir "Scripts\python.exe"
$venvBin   = Join-Path $venvDir "Scripts"

# Fallback: try .venv naming convention
if (-not (Test-Path $venvPy)) {
    $venvDir = Join-Path $scriptDir ".venv"
    $venvPy  = Join-Path $venvDir "Scripts\python.exe"
    $venvBin = Join-Path $venvDir "Scripts"
}

if (-not (Test-Path $venvPy)) {
    Write-Error "Virtual environment not found. Run: python -m venv venv && venv\Scripts\pip install -e ."
    exit 1
}

# Prepend venv Scripts to PATH so marker_single is discoverable
$env:PATH = "$venvBin;$env:PATH"

# Forward all arguments to pdf2md
& $venvPy -m pdf2md.cli @args
