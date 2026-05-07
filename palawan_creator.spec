# PyInstaller spec for PalawanCreator.exe
# Run: pyinstaller palawan_creator.spec --clean --noconfirm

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
    collect_submodules('tzdata') +
    [
        'zoneinfo',
        'sqlite3',
        'multipart',
        'aiofiles',
        'feedparser',
        'cryptography.fernet',
        'websockets',
        'httpx',
        'pystray',
        'PIL',
        'PIL.Image',
    ]
)

datas = [
    ('frontend/dist',          'frontend/dist'),
    ('frontend/public',        'frontend/public'),
    ('backend',                'backend'),
]

# Bundle ffmpeg.exe if present in project root
if os.path.exists('ffmpeg.exe'):
    datas.append(('ffmpeg.exe', '.'))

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
        'test', 'unittest',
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
    console=False,
    icon='frontend/public/favicon.jpg',
)
