# -*- mode: python ; coding: utf-8 -*-
block_cipher = None

a = Analysis(
    ['app.py'],
    pathex=['.'],
    binaries=[],
    datas=[('.env.example', '.')],
    hiddenimports=[
        'sklearn.ensemble._hist_gradient_boosting.histogram',
        'sklearn.utils._typedefs', 'sklearn.utils._heap', 'sklearn.utils._sorting',
        'sklearn.utils._vector_sentinel', 'sklearn.neighbors._partition_nodes',
        'sklearn.calibration', 'joblib', 'numpy', 'httpx', 'sqlite3',
        'tkinter', 'tkinter.ttk', 'pydantic_settings', 'ui.desktop', 'live.tgsetup', 'live.stats', 'live.tgbot', 'secrets_store', 'logsetup',
    ],
    hookspath=[], runtime_hooks=[], excludes=['matplotlib', 'pandas', 'scipy.spatial.cKDTree'],
    cipher=block_cipher, noarchive=False)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='KutuBot',
          debug=False, strip=False, upx=True, console=False,
          icon=None, disable_windowed_traceback=False)

coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, strip=False, upx=True, name='KutuBot')
