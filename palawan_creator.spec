# PyInstaller spec for PalawanCreator.exe
import os
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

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
        'zoneinfo',
        'tzdata',
        'sqlite3',
        '_sqlite3',
        'multipart',
        'aiofiles',
        'feedparser',
        'websockets',
        'pystray',
        'PIL',
        'PIL.Image',
        'PIL._imaging',
        'pkg_resources',
        'email.mime.text',
        'email.mime.multipart',
        'ctypes',
        'ctypes.wintypes',
        'requests',
        'six',
        'gtts',
        'gtts.tts',
        'gtts.lang',
        'gtts.tokenizer',
        'gtts.tokenizer.core',
        'gtts.tokenizer.symbols',
    ]
)

datas = [
    ('frontend/dist',   'frontend/dist'),
    ('frontend/public', 'frontend/public'),
]

# Bundle ffmpeg.exe only if it exists
if os.path.exists('ffmpeg.exe'):
    datas.append(('ffmpeg.exe', '.'))
    print("[spec] ffmpeg.exe will be bundled.")
else:
    print("[spec] WARNING: ffmpeg.exe not found — video assembly won't work in the exe.")

a = Analysis(
    ['launcher.py'],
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
        'test', 'unittest', 'distutils',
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
    name='PalawanCreator',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # no terminal window for end users; errors go to startup.log
    icon='frontend/public/favicon.jpg',
)
