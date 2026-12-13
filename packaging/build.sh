#!/usr/bin/env bash
# Same flow as build.ps1, for Linux and macOS.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

python -m pip install --upgrade pip
python -m pip install -e ".[dev]" pyinstaller
python -m PyInstaller --noconfirm --clean packaging/uniqloner.spec

mkdir -p packaging/release
cp dist/UniQloner packaging/release/UniQloner
cp packaging/README.txt packaging/release/README.txt
cp packaging/UniQloner.bat packaging/release/UniQloner.bat
cp packaging/env.example packaging/release/.env.example

version="$(python -c 'import uniqloner; print(uniqloner.__version__)' 2>/dev/null || true)"
if [ -z "${version}" ]; then
    version="$(python -c 'import tomllib, pathlib; print(tomllib.loads(pathlib.Path("pyproject.toml").read_text(encoding="utf-8"))["project"]["version"])')"
fi

case "$(uname -s)" in
    Darwin) os="macos" ;;
    Linux) os="linux" ;;
    *) os="$(uname -s | tr '[:upper:]' '[:lower:]')" ;;
esac

case "$(uname -m)" in
    x86_64 | amd64) arch="x64" ;;
    arm64 | aarch64) arch="arm64" ;;
    *) arch="$(uname -m)" ;;
esac

zip="UniQloner-v${version}-${os}-${arch}.zip"
rm -f "${zip}"
# zip, not tar: the release asset has to open with Explorer and Finder.
(cd packaging/release && zip -r -q "../../${zip}" .)
echo "Built ${zip}"
