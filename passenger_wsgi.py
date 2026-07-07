import sys
import os

# Kodingan ini sudah langsung mengunci ke folder web_sampah milik lu
path_projek = os.path.join(os.path.expanduser('~'), 'web_sampah')
sys.path.insert(0, path_projek)

try:
    # 1. Coba deteksi file app.py di dalam folder web_sampah
    from app import app as application
except ImportError:
    try:
        # 2. Kalau ga ada, coba deteksi file Pilahai.py (P besar)
        from Pilahai import app as application
    except ImportError:
        # 3. Kalau ga ada juga, coba deteksi file pilahai.py (p kecil)
        from pilahai import app as application