from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules


project_root = Path(SPECPATH).resolve()
tls_dir = project_root / "tls"
required_tls_files = (
    "server_ca.pem",
    "desktop_client_cert.pem",
    "desktop_client_key.pem",
)
missing_tls_files = [name for name in required_tls_files if not (tls_dir / name).is_file()]
if missing_tls_files:
    raise FileNotFoundError(
        "Missing required WSS certificate files in tls/: "
        + ", ".join(missing_tls_files)
    )

datas = [(str(project_root / "ui" / "app.qss"), "ui")]
datas.extend((str(tls_dir / name), "tls") for name in required_tls_files)
datas.extend(collect_data_files("pyqtgraph"))
datas.extend(collect_data_files("reportlab"))
hiddenimports = collect_submodules("bleak.backends.winrt")
hiddenimports.extend(collect_submodules("winrt"))

a = Analysis(
    [str(project_root / "main.py")],
    pathex=[str(project_root)],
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
    [],
    exclude_binaries=True,
    name="Tester Application V3",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    name="Tester Application V3",
)
