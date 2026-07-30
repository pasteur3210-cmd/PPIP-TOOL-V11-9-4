# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_all, collect_submodules, copy_metadata

ROOT = os.path.abspath('.')

datas = [
    ('app.py', '.'),
    ('main.py', '.'),
    ('config', 'config'),
    ('collectors', 'collectors'),
    ('core', 'core'),
    ('reports', 'reports'),
    ('utils', 'utils'),
    # V11.1 BUILD FIX: explicitly include the new Factory Notice package.
    ('integrations', 'integrations'),
]

hiddenimports = []

# Explicitly collect all local integration modules. This fixes the V11 one-file
# EXE error: ModuleNotFoundError: No module named 'integrations'.
for local_package in ['integrations']:
    try:
        hiddenimports += collect_submodules(local_package)
    except Exception:
        pass

for package_name in ['streamlit', 'pandas', 'openpyxl', 'yaml', 'dateutil', 'playwright', 'bs4']:
    try:
        pkg_datas, pkg_binaries, pkg_hiddenimports = collect_all(package_name)
        datas += pkg_datas
        hiddenimports += pkg_hiddenimports
    except Exception:
        pass

try:
    hiddenimports += collect_submodules('streamlit')
except Exception:
    pass

for package_name in ['streamlit', 'pandas', 'openpyxl', 'pyarrow', 'altair', 'numpy']:
    try:
        datas += copy_metadata(package_name)
    except Exception:
        pass

# Remove duplicates while preserving order.
hiddenimports = list(dict.fromkeys(hiddenimports))

a = Analysis(
    ['streamlit_launcher.py'],
    pathex=[ROOT],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
    name='PPIP_Production_Planning_Reporter',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
