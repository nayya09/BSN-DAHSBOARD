"""Jalankan SEKALI (atau saat sumber CIF berganti):
    python prepare_data.py sumber_cif.xlsx
Membaca Excel besar (260 ribu baris) lalu menyimpannya dalam format cepat."""
import sys
import re
import pandas as pd
from config import SOURCE_PICKLE, MASTER_CABANG, DATA_DIR


def normalize_cif(raw):
    if pd.isna(raw):
        return None
    runs = re.findall(r"\d+", str(raw).strip())
    if not runs:
        return None
    cif = max(runs, key=len)
    return cif.zfill(8)

path = sys.argv[1] if len(sys.argv) > 1 else "sumber_cif.xlsx"
print("Membaca", path, "(bisa 1-2 menit)...")
d = pd.read_excel(path, dtype=str)
d.columns = [c.strip() for c in d.columns]

out = pd.DataFrame({
    "cif": d["No CIF"].map(normalize_cif),
    "nama_nasabah": d["Nama Nasabah"].str.strip(),
    "tgl_buka_cif": pd.to_datetime(d["Tanggal Buka Cif"], errors="coerce"),
    "prioritas": pd.to_numeric(d["Prioritas"].str.extract(r"(\d+)")[0], errors="coerce").astype("Int64"),
    "kode_outlet": d["Kode Outlet"].str.strip(),
    "nama_outlet": d["Nama Outlet"].str.strip(),
    "tgl_regis_bales": pd.to_datetime(d["Tanggal Regis BaleS"], format="%d-%m-%Y", errors="coerce"),
    "ketersambungan_bales": d["Ketersambungan BaleS"].str.strip(),
})
before = len(out)
out = out.dropna(subset=["cif"]).drop_duplicates("cif").set_index("cif")
print(f"{before:,} baris -> {len(out):,} CIF unik")
print("Tanggal buka CIF tidak terbaca:", int(out.tgl_buka_cif.isna().sum()))

DATA_DIR.mkdir(exist_ok=True)
out.to_pickle(SOURCE_PICKLE)

if not MASTER_CABANG.exists():
    m = (out.reset_index()[["kode_outlet", "nama_outlet"]].drop_duplicates()
         .rename(columns={"kode_outlet": "kode", "nama_outlet": "nama"}).sort_values("kode"))
    for c in ["cluster", "frontliner", "total_target", "target_individu"]:
        m[c] = ""
    m.to_csv(MASTER_CABANG, index=False)
    print("Template master cabang dibuat:", MASTER_CABANG, "-> isi cluster, frontliner, total_target, target_individu")
print("Selesai.")
