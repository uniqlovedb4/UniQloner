$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    python -m pip install --upgrade pip
    python -m pip install -e ".[dev]" pyinstaller
    python -m PyInstaller --noconfirm --clean packaging/uniqloner.spec
    New-Item -ItemType Directory -Force -Path packaging/release | Out-Null
    Copy-Item dist/UniQloner.exe packaging/release/ -Force
    Copy-Item packaging/UniQloner.bat packaging/release/ -Force
    Copy-Item packaging/README.txt packaging/release/ -Force
    Copy-Item packaging/env.example packaging/release/.env.example -Force

    $version = ""
    try {
        $version = (python -c "import uniqloner; print(uniqloner.__version__)").Trim()
    } catch {
        $version = ""
    }
    if ([string]::IsNullOrWhiteSpace($version)) {
        $version = (python -c "import tomllib,pathlib; print(tomllib.loads(pathlib.Path('pyproject.toml').read_text(encoding='utf-8'))['project']['version'])").Trim()
    }

    $zip = "UniQloner-v$version-windows-x64.zip"
    if (Test-Path $zip) { Remove-Item $zip -Force }
    # ZipFile, not Compress-Archive: PowerShell 5.1's Compress-Archive silently
    # drops dotfiles, and the zip must ship .env.example.
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $release = (Resolve-Path "packaging/release").Path
    [System.IO.Compression.ZipFile]::CreateFromDirectory(
        $release,
        (Join-Path (Get-Location).Path $zip),
        [System.IO.Compression.CompressionLevel]::Optimal,
        $false
    )
    Write-Host "Built $zip"
} finally {
    Pop-Location
}
