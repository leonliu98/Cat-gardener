# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('assets\\cats', 'assets\\cats'), ('assets\\plants', 'assets\\plants'), ('assets\\christmas', 'assets\\christmas'), ('assets\\app.ico', 'assets')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter', '_tkinter', 'unittest', 'pydoc', 'doctest', 'sqlite3',
        'xmlrpc', 'ftplib', 'imaplib', 'poplib', 'smtplib', 'telnetlib',
        'PIL._avif', 'PIL._webp', 'PIL._imagingcms', 'PIL._imagingtk',
        'PIL.ImageTk', 'PIL.ImageQt', 'PIL.AvifImagePlugin', 'PIL.WebPImagePlugin',
        'numpy.testing', 'numpy.f2py',
    ],
    noarchive=False,
    optimize=1,
)
# Exclude heavy unused image codec DLLs/PYDs if still pulled in transitively
_DROP_BINS = ('_avif', '_webp', '_imagingcms', '_imagingtk', 'tk86', 'tcl86')
a.binaries = [b for b in a.binaries if not any(k in b[0].lower() for k in _DROP_BINS)]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='小猫园丁',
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
    icon=['assets\\app.ico'],
)
