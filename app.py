import os
import io
import uuid
from datetime import datetime

# Matikan log optimasi bawaan TensorFlow
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'

from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy 

app = Flask(__name__)
app.secret_key = 'kunci_rahasia_edukasti_sampah_123' # Wajib ada untuk mengaktifkan session

UPLOAD_FOLDER = os.path.join('static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ================= SETTING DATABASE OTOMATIS =================
# Di lokal pakai SQLite (akan otomatis jadi file sampah.db di folder lu)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///sampah.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- Struktur Tabel User (Pengganti users.json) ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)

# --- Struktur Tabel Riwayat (Pengganti history.json) ---
class RiwayatScan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nama_user = db.Column(db.String(100), nullable=False)
    filename = db.Column(db.String(200), nullable=False)
    waktu = db.Column(db.String(100), nullable=False)
    hasil = db.Column(db.String(100), nullable=False)
    akurasi = db.Column(db.String(50), nullable=False)
# =============================================================

# ================= KONTROL MODEL AI LU =================
import tensorflow as tf
import numpy as np

MODEL_PATH = 'model_sampah_base.h5'
if os.path.exists(MODEL_PATH):
    model = tf.keras.models.load_model(MODEL_PATH)
    print("✅ Model AI 'model_sampah_base.h5' siap digunakan!")
else:
    model = None
    print("❌ File 'model_sampah_base.h5' tidak ditemukan!")

LABELS = ['Anorganik', 'Organik']
# =======================================================

@app.route('/')
def welcome():
    return render_template('welcome.html')

# JALUR LOGIN (Sudah pakai Database)
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Cari user berdasarkan email di database
        user = User.query.filter_by(email=email).first()
        
        # Cek apakah user ada dan password cocok
        if user and user.password == password:
            session['nama_user'] = user.nama # Simpan nama ke session!
            return redirect(url_for('index'))
        else:
            return render_template('login.html', error="Email atau password salah!")
            
    return render_template('login.html')

# JALUR DAFTAR AKUN (Sudah pakai Database)
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        nama = request.form.get('nama')
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Cek apakah email sudah pernah terdaftar
        user_kembar = User.query.filter_by(email=email).first()
        if user_kembar:
            return render_template('register.html', error="Email sudah terdaftar!")
            
        # Simpan user baru ke database MySQL/SQLite
        user_baru = User(nama=nama, email=email, password=password)
        db.session.add(user_baru)
        db.session.commit()
        
        return redirect(url_for('login'))
    return render_template('register.html')

# JALUR INDEX
@app.route('/index')
def index():
    nama_user = session.get('nama_user', "Intan Nur'aini")
    return render_template('index.html', nama_user=nama_user)

# JALUR SCAN
@app.route('/scan')
def scan():
    nama_user = session.get('nama_user', "Intan Nur'aini")
    return render_template('scan.html', nama_user=nama_user)

# JALUR HISTORY (Sudah pakai Database + FIX FILTER USER)
@app.route('/history')
def history():
    nama_user = session.get('nama_user', "Intan Nur'aini")
    
    # FIX: Sekarang data difilter berdasarkan nama_user yang sedang aktif login
    scans_db = RiwayatScan.query.filter_by(nama_user=nama_user).order_by(RiwayatScan.id.desc()).all()
    
    # Bungkus ke format list-dictionary agar template HTML lama lu gak error
    data_scan_terbaru = []
    for s in scans_db:
        data_scan_terbaru.append({
            'filename': s.filename,
            'waktu': s.waktu,
            'hasil': s.hasil,
            'akurasi': s.akurasi
        })
        
    return render_template('history.html', scans=data_scan_terbaru, total_scan=len(data_scan_terbaru), nama_user=nama_user)

# JALUR EDUCATION
@app.route('/education')
def education():
    nama_user = session.get('nama_user', "Intan Nur'aini")
    return render_template('education.html', nama_user=nama_user)

# JALUR PROFILE (Sudah pakai Database + FIX FILTER USER)
@app.route('/profile')
def profile():
    nama_user = session.get('nama_user', "Intan Nur'aini")
    
    # FIX: Hitung total scan khusus milik user yang sedang login saja
    total_scan = RiwayatScan.query.filter_by(nama_user=nama_user).count()
    return render_template('profile.html', total_scan=total_scan, nama_user=nama_user)

# JALUR LOGOUT UNTUK HAPUS SESSION
@app.route('/logout')
def logout():
    session.pop('nama_user', None) # Hapus data login
    return redirect(url_for('welcome'))

# JALUR PREDICT (API AI + Auto Simpan ke Database)
@app.route('/predict', methods=['POST'])
def predict():
    if model is None:
        return jsonify({'error': 'Model AI tidak aktif'}), 500
    if 'file' not in request.files:
        return jsonify({'error': 'Berkas tidak ditemukan'}), 400
        
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Nama berkas kosong'}), 400

    try:
        file_bytes = file.read()
        ext = os.path.splitext(file.filename)[1] or '.jpg'
        unique_filename = f"scan_{uuid.uuid4().hex}{ext}"
        filepath = os.path.join(UPLOAD_FOLDER, unique_filename)
        
        with open(filepath, 'wb') as f:
            f.write(file_bytes)
        
        file_bytes_io = io.BytesIO(file_bytes)
        img = tf.keras.preprocessing.image.load_img(file_bytes_io, target_size=(224, 224))
        img_array = tf.keras.preprocessing.image.img_to_array(img)
        img_array = np.expand_dims(img_array, axis=0) / 255.0
        
        predictions = model.predict(img_array)
        
        if predictions.shape[1] == 1:
            score = predictions[0][0]
            hasil_prediksi = LABELS[1] if score > 0.5 else LABELS[0]
            akurasi = score * 100 if score > 0.5 else (1 - score) * 100
        else:
            score = tf.nn.softmax(predictions[0])
            hasil_prediksi = LABELS[np.argmax(score)]
            akurasi = float(np.max(score)) * 100
            
        string_akurasi = f"{akurasi:.2f}%"
        waktu_sekarang = datetime.now().strftime('Hari ini, %H:%M WIB')
        
        # Simpan hasil scan AI langsung ke database baru
        nama_aktif = session.get('nama_user', "Intan Nur'aini")
        scan_baru = RiwayatScan(
            nama_user=nama_aktif,
            filename=unique_filename,
            waktu=waktu_sekarang,
            hasil=hasil_prediksi,
            akurasi=string_akurasi
        )
        db.session.add(scan_baru)
        db.session.commit()
        
        return jsonify({'class': hasil_prediksi, 'confidence': string_akurasi})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    # Bagian sakti biar database otomatis terbuat saat aplikasi dinyalakan
    with app.app_context():
        db.create_all()  
    app.run(debug=True, port=5000)