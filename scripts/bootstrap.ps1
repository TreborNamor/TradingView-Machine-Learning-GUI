param(
    [ValidateSet("local", "pipx", "uvx", "pip")]
    [string]$Mode = "local"
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

function Require-Command {
    param([string]$Name)
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Missing required command: $Name"
    }
}

function Run-Local {
    Require-Command "python"
    python -m venv .venv
    .\.venv\Scripts\python -m pip install --upgrade pip
    .\.venv\Scripts\python -m pip install -e .
    .\.venv\Scripts\python -m hyperview --help | Out-Null
    Write-Host "Bootstrap complete. Run commands with:"
    Write-Host "  .\.venv\Scripts\python -m hyperview <command>"
}

function Run-Pipx {
    Require-Command "pipx"
    pipx install --force .
    hyperview --help | Out-Null
    Write-Host "Bootstrap complete. Run commands with:"
    Write-Host "  hyperview <command>"
}

function Run-Uvx {
    Require-Command "uvx"
    uvx --from . hyperview --help | Out-Null
    Write-Host "Bootstrap complete. Run commands with:"
    Write-Host "  uvx --from . hyperview <command>"
}

function Run-Pip {
    Require-Command "python"
    python -m pip install --upgrade pip
    python -m pip install -e .
    python -m hyperview --help | Out-Null
    Write-Host "Bootstrap complete. Run commands with:"
    Write-Host "  python -m hyperview <command>"
}

switch ($Mode) {
    "local" { Run-Local; break }
    "pipx" { Run-Pipx; break }
    "uvx" { Run-Uvx; break }
    "pip" { Run-Pip; break }
    default { throw "Unsupported mode: $Mode" }
}
