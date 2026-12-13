"""PyInstaller spec for the frozen UniQloner executable.

One spec covers every platform: PyInstaller appends ``.exe`` on Windows and
emits a plain ``UniQloner`` binary on Linux/macOS, so the same command works
everywhere::

    pyinstaller --noconfirm --clean packaging/uniqloner.spec

``setuptools`` console_scripts entries cannot be frozen directly, so the entry
point is ``packaging/launcher.py``. The dist-info metadata for both runtime
dependencies is copied into the bundle on purpose: without it
``importlib.metadata`` raises ``PackageNotFoundError`` during login.

UPX is off. It is known to corrupt a few aiohttp C extensions on Windows and
the size saving is not worth the support tickets.
"""

import importlib.util
import sys
from pathlib import Path

from PyInstaller.utils.hooks import (
    collect_all,
    collect_data_files,
    collect_submodules,
    copy_metadata,
)

ROOT = Path(SPECPATH).resolve().parent  # noqa: F821 - injected by PyInstaller
SRC = ROOT / "src"

hiddenimports = [
    "asyncio.base_events",
    "asyncio.events",
    "asyncio.tasks",
    "aiohttp",
    "aiohttp.client",
    "aiohttp.connector",
    "aiohttp.resolver",
    "discord",
    "discord.ext",
    "discord.ext.commands",
    "discord.utils",
    "unicodedata",
    "encodings.idna",
]

# Optional accelerator: discord.py-self prefers it when it happens to be
# installed, and nothing breaks when it is not.
if importlib.util.find_spec("unicodedata2") is not None:
    hiddenimports.append("unicodedata2")

# Every clone submodule has to land inside the binary; they are imported
# lazily by name from the stage table.
hiddenimports += collect_submodules("uniqloner")

datas = collect_data_files("discord") + collect_data_files("aiohttp")
for distribution in ("discord.py-self", "aiohttp"):
    datas += copy_metadata(distribution)

# discord.py-self routes its HTTP layer through curl_cffi, which loads a native
# libcurl wrapper (_wrapper.pyd) plus its own data files. PyInstaller does not
# see that DLL through static imports, so pull the whole package.
curl_datas, curl_binaries, curl_hidden = collect_all("curl_cffi")
datas += curl_datas
binaries = curl_binaries
hiddenimports += curl_hidden

# The libcurl build lives beside the package in "curl_cffi.libs", outside the
# package directory, so collect_all misses it. _wrapper.pyd fails to load with
# "DLL load failed" when it is absent.
_curl_spec = importlib.util.find_spec("curl_cffi")
if _curl_spec is not None and _curl_spec.origin:
    _curl_dir = Path(_curl_spec.origin).resolve().parent
    _libs_dir = _curl_dir.parent / f"{_curl_dir.name}.libs"
    if _libs_dir.is_dir():
        binaries += [(str(dll), ".") for dll in _libs_dir.glob("*.dll")]

# CPython 3.15 ships an abi3t compatibility shim at <prefix>/abi3t-compat/.
# The curl_cffi extension imports "python3t.dll" by name; the shim is on the
# interpreter's DLL search path at runtime but PyInstaller never sees it, so the
# frozen build fails with "DLL load failed while importing _wrapper".
_abi3t = Path(sys.base_prefix) / "abi3t-compat" / "python3t.dll"
if _abi3t.is_file():
    binaries += [(str(_abi3t), ".")]

a = Analysis(
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(SRC)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "pytest", "mypy", "ruff"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="UniQloner",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
