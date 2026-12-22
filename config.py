"""Semua aturan program ada di sini. Ubah di file ini, bukan di logic."""
from datetime import date
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
SOURCE_PICKLE = DATA_DIR / "sumber_cif.pkl"      # dibuat oleh prepare_data.py
MASTER_CABANG = DATA_DIR / "master_cabang.csv"   # isi cluster & target di file ini
CLUSTER_UNMAPPED = "KCP / Belum Termapping"

# --- Periode & ketentuan ---------------------------------------------------
PROGRAM_START = date(2026, 11, 30)   # tanggal pengisian form (awal)
PROGRAM_END = date(2026, 12, 31)     # tanggal pengisian form (akhir)
CIF_OPEN_MAX = date(2026, 8, 31)     # CIF dibuka sampai dengan tanggal ini
REWARD_PER_CIF = 20_000

# Pegawai eligible jika aktivasi valid mencapai target_individu di master cabang.

# --- Prioritas -> cluster yang diperbolehkan ---------------------------------
# None = belum ditentukan resmi. Default-nya TIDAK diperbolehkan.
PRIORITY_ALLOWED_CLUSTERS = {
    1: {"C", "D"}, 2: {"C", "D"}, 3: {"C", "D"}, 4: {"C", "D"},
    5: {"A", "B", "C", "D"},
    6: {"C", "D"},
    7: {"D"},            # master: Cluster C hanya K1-K6, K7 hanya Cluster D
    8: None, 9: None,
}
UNDECIDED_PRIORITY_ALLOWED = False   # ubah ke True jika P8/P9 sudah resmi boleh

# --- Nama kolom Google Form (kata kunci, huruf kecil) ------------------------
# Urutan = prioritas. Jika form kamu berbeda, tambahkan kata kuncinya.
FORM_COLUMN_KEYWORDS = {
    "timestamp": ["completion time", "timestamp", "cap waktu", "waktu", "start time"],
    "cif": ["cif nasabah", "no cif", "nomor cif", "cif"],
    "nama_nasabah": ["nama nasabah", "nama customer", "nasabah"],
    "nip": ["nip"],
    "pegawai": ["nama pegawai", "nama frontliner", "nama lengkap", "nama"],
    "jabatan": ["jabatan"],
    "cabang": ["cabang", "unit kerja", "outlet", "kantor"],
}
# Paksa kolom tertentu jika deteksi otomatis salah, mis. {"cif": "No CIF Nasabah"}
FORM_COLUMN_OVERRIDE = {}
