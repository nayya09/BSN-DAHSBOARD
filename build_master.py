"""Membuat data/master_cabang.csv dari ketentuan master cabang (Cluster A-D).
Jalankan: python build_master.py   (aman diulang; hanya menimpa master_cabang.csv)"""
import pandas as pd
from config import MASTER_CABANG, DATA_DIR

# kode, nama, K1..K7 (None = tidak ada di cluster itu), frontliner, total_target, target_individu
A = [(703,"KC SURABAYA",5641,55,103,62),(705,"KC MAKASSAR",7770,28,278,167),(706,"KC MALANG",4419,34,130,78),
     (708,"KC BATAM",4716,23,205,123),(709,"KC MEDAN",5324,10,532,319),(713,"KC PEKANBARU",7132,31,230,138),
     (714,"KC SEMARANG",5780,42,138,83),(715,"KC BANJARMASIN",6677,15,445,267),(716,"KC CIREBON",5874,28,210,126),
     (717,"KC PALEMBANG",7598,23,330,198),(719,"KC SERANG",5377,22,244,147),(773,"KC KENDARI",4515,10,452,271)]
B = [(701,"KC JKT HARMONI",1630,49,35),(702,"KC BANDUNG",3918,96,67),(707,"KC SOLO",3756,114,80),
     (710,"KC TANGERANG",2902,116,81),(711,"KC BOGOR",3334,111,78),(712,"KC BEKASI",2387,75,52),
     (718,"KC BALIKPAPAN",1774,77,54),(720,"KC JKT PASAR MINGGU",1813,86,60),(731,"KC TASIKMALAYA",2987,249,174),
     (741,"KC TEGAL",3463,192,135),(752,"KC BANDA ACEH",2100,48,33),(767,"KC MATARAM",2761,153,107),
     (803,"KC JAMBI",2183,156,109),(804,"KC PADANG",1735,87,61)]
C = [(704,"KC YOGYAKARTA",2,0,302,41,1333,76,124,99),(761,"KC KARAWANG",0,0,290,2,903,113,154,123),
     (774,"KC PALU",0,1,7,4,1122,4,120,96),(801,"KC LHOKSEUMAWE",0,0,8,28,912,9,103,82),
     (817,"KC BANDAR LAMPUNG",0,2,65,7,1435,12,156,125),(818,"KC PONTIANAK",0,0,26,4,1142,11,122,98),
     (820,"KC JEMBER",0,0,18,4,998,5,95,76)]
D = [(724,"KC DEPOK",2,1,545,9,597,207,244,201,161),(727,"KC JKT TANAH ABANG",1,1,180,4,219,93,127,63,50),
     (770,"KC PURWOKERTO",1,0,48,3,605,39,62,95,76),(781,"KC BENGKULU",0,0,9,14,766,4,75,96,77),
     (809,"KC SAMARINDA",0,0,21,1,356,3,24,58,46)]

rows = []
def row(kode, nama, cl, front=None, tt=None, ti=None, **k):
    r = {"kode": f"{kode:05d}", "nama": nama, "cluster": cl, "frontliner": front, "total_target": tt, "target_individu": ti}
    r.update({f"k{i}": k.get(f"k{i}") for i in range(1, 8)}); rows.append(r)
for kode, n, k5, f, tt, ti in A: row(kode, n, "A", f, tt, ti, k5=k5)
for kode, n, k5, tt, ti in B: row(kode, n, "B", None, tt, ti, k5=k5)
for kode, n, k1, k2, k3, k4, k5, k6, tt, ti in C: row(kode, n, "C", None, tt, ti, k1=k1, k2=k2, k3=k3, k4=k4, k5=k5, k6=k6)
for kode, n, k1, k2, k3, k4, k5, k6, k7, tt, ti in D: row(kode, n, "D", None, tt, ti, k1=k1, k2=k2, k3=k3, k4=k4, k5=k5, k6=k6, k7=k7)

m = pd.DataFrame(rows).sort_values("kode")
DATA_DIR.mkdir(exist_ok=True)
m.to_csv(MASTER_CABANG, index=False)
print(len(m), "cabang ditulis:", m.cluster.value_counts().sort_index().to_dict())
