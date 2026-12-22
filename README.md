# Dashboard BSN – Rekap Aktivasi ETB Bale Syariah

## Langkah menjalankan
1. Install Python 3.10+ lalu buka terminal di folder ini.
2. `python -m venv venv` lalu aktifkan (`venv\Scripts\activate` di Windows, `source venv/bin/activate` di Mac/Linux).
3. `pip install -r requirements.txt`
4. Letakkan `sumber_cif.xlsx` di folder ini, lalu jalankan sekali: `python prepare_data.py sumber_cif_1.xlsx`
5. `data/master_cabang.csv` sudah terisi 38 cabang (Cluster A-D). Jalankan `python build_master.py` jika ingin membuat ulang.
6. Cek `config.py` (periode, reward, aturan prioritas vs cluster). Pegawai eligible jika aktivasi valid mencapai `target_individu` di `data/master_cabang.csv`.
7. Sebelum menjalankan app, atur environment variable `BSN_ADMIN_PASSWORD` dan `FLASK_SECRET_KEY` di environment server. Password admin jangan disimpan di source code. Di PowerShell, jalankan `$env:BSN_ADMIN_PASSWORD = Read-Host "Password admin"` dan `$env:FLASK_SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")`, lalu jalankan app pada terminal yang sama.
8. `python app.py` lalu buka http://127.0.0.1:5000
9. Login admin untuk mengunggah data; viewer dapat melihat dashboard tanpa login. Upload aktivasi dan merchant terakhir disimpan di `instance/uploads/` dan tetap dipakai setelah aplikasi dimulai ulang sampai admin menggantinya.
10. Pilih fitur "Rekap Aktivasi ETB Bale Syariah", upload hasil Google Form (.xlsx/.csv).
   Kolom `CIF Nasabah` dan `Nama Nasabah` pada format baru dibaca terpisah; format lama yang menggabungkan CIF dan nama tetap didukung.

Jika sumber CIF diganti, ulangi langkah 4 lalu restart app.

## Deploy online di Render
1. Pastikan semua data yang ikut di-deploy memang boleh dilihat oleh siapa pun. Dashboard viewer dan endpoint QRIS saat ini tidak memerlukan login.
2. Buat repository GitHub private untuk project ini, lalu push file project dan data yang dibutuhkan aplikasi.
3. Di Render, pilih **New + > Web Service**, hubungkan repository tersebut, lalu atur:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
4. Tambahkan environment variables `BSN_ADMIN_PASSWORD` (password admin yang kuat) dan `FLASK_SECRET_KEY` (nilai acak yang panjang) di pengaturan service Render. Jangan simpan nilainya di repository.
5. Deploy service. Render akan memberi URL HTTPS untuk dibagikan.

Catatan: penyimpanan lokal `instance/uploads/` pada hosting tanpa persistent disk bisa hilang saat service di-redeploy atau dimulai ulang. Gunakan persistent storage sebelum mengandalkan upload untuk menyimpan data secara permanen.
