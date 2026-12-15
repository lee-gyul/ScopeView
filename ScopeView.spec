# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['scope.py'],
    pathex=[],
    binaries=[],
    datas=[('SnapCam.exe','.'),('DirectShowLib.dll','.')],
    hiddenimports=['PySide6.QtSvg'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
# Video I/O uses Qt and DirectShow. OpenCV only processes in-memory pixels.
a.binaries=[b for b in a.binaries if 'opencv_videoio_ffmpeg' not in b[0].lower()]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='ScopeView',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['scope.ico'],
)
