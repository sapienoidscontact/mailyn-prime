# PyInstaller spec — backend server only (spawned by Electron)
import os
from PyInstaller.utils.hooks import collect_submodules

block_cipher = None

hiddenimports = (
    collect_submodules('backend') +
    collect_submodules('uvicorn') +
    collect_submodules('fastapi') +
    collect_submodules('pydantic') +
    collect_submodules('pydantic_core') +
    collect_submodules('starlette') +
    collect_submodules('apscheduler') +
    collect_submodules('edge_tts') +
    collect_submodules('anyio') +
    collect_submodules('httpx') +
    collect_submodules('cryptography') +
    collect_submodules('aiohttp') +
    collect_submodules('gtts') +
    [
        'zoneinfo', 'tzdata', 'sqlite3', '_sqlite3',
        'multipart', 'aiofiles', 'feedparser', 'websockets',
        'email.mime.text', 'email.mime.multipart',
        'ctypes', 'ctypes.wintypes', 'requests', 'six',
        'gtts', 'gtts.tts', 'gtts.lang',
        'gtts.tokenizer', 'gtts.tokenizer.core', 'gtts.tokenizer.symbols',
    ]
)

datas = [
    ('frontend/dist',   'frontend/dist'),
    ('frontend/public', 'frontend/public'),
]

if os.path.exists('ffmpeg.exe'):
    datas.append(('ffmpeg.exe', '.'))
    print('[spec] ffmpeg.exe bundled.')

a = Analysis(
    ['backend_server.py'],
    pathex=['.'],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib', 'numpy', 'pandas', 'scipy',
        'IPython', 'jupyter', 'notebook', 'docutils',
        'test', 'unittest', 'distutils', 'pystray', 'PIL',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='backend-server',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,   # Electron reads stdout for READY signal
    icon='installer-assets/icon.ico',
)
