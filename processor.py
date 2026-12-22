"""Mesin pencocokan CIF, validasi, eligibility, dan reward (fitur Aktivasi ETB Bale Syariah)."""
import re
import json
import unicodedata
import pandas as pd
import config as C

_SOURCE = None


def load_source():
    global _SOURCE
    if _SOURCE is None:
        if not C.SOURCE_PICKLE.exists():
            raise FileNotFoundError("Sumber CIF belum disiapkan. Jalankan: python prepare_data.py sumber_cif.xlsx")
        _SOURCE = pd.read_pickle(C.SOURCE_PICKLE)
        if not _SOURCE.index.dtype == object:
            _SOURCE.index = _SOURCE.index.map(clean_cif)
        else:
            normalized_index = pd.Index([clean_cif(v) for v in _SOURCE.index])
            _SOURCE = _SOURCE.copy()
            _SOURCE.index = normalized_index
        _SOURCE = _SOURCE[~_SOURCE.index.isna()]
        _SOURCE = _SOURCE[~_SOURCE.index.duplicated()]
    return _SOURCE


def reload_source():
    global _SOURCE
    _SOURCE = None
    return load_source()


# ---------------------------------------------------------------- helpers
def norm_branch(text):
    t = re.sub(r"[^A-Z0-9 ]", " ", str(text or "").upper())
    t = re.sub(r"\b(KANTOR|CABANG|KCP|KCS|KC|KK|UNIT)\b", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def load_master():
    if not C.MASTER_CABANG.exists():
        return {}, {}
    m = pd.read_csv(C.MASTER_CABANG, dtype=str, sep=None, engine="python").fillna("")
    by_name, by_code = {}, {}
    for r in m.to_dict("records"):
        rec = {
            "kode": r["kode"].strip(), "nama": r["nama"].strip(),
            "cluster": r.get("cluster", "").strip().upper(),
            "frontliner": pd.to_numeric(r.get("frontliner"), errors="coerce"),
            "total_target": pd.to_numeric(r.get("total_target"), errors="coerce"),
            "target_individu": pd.to_numeric(r.get("target_individu"), errors="coerce"),
            **{f"k{i}": pd.to_numeric(r.get(f"k{i}"), errors="coerce") for i in range(1, 8)},
        }
        if not rec["kode"] or rec["nama"] in ("", "-"):
            continue
        by_name[norm_branch(rec["nama"])] = rec
        by_code[rec["kode"].zfill(5)] = rec
    return by_name, by_code


def clean_cif(raw):
    """Ambil nomor CIF dari teks berantakan, termasuk format Google Form 'CIF - Nama Nasabah'."""
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return None
    s = str(raw).strip()
    runs = re.findall(r"\d+", s)
    if not runs:
        return None

    candidates = []
    for run in runs:
        pos = s.find(run)
        if len(run) >= 5:
            score = len(run)
            if pos == 0:
                score += 100
            elif re.match(r"^\s*(cif|no\.?\s*cif)\b", s, flags=re.I):
                score += 50
            candidates.append((score, run))
    cif = max(candidates, default=(0, max(runs, key=len)))[1]
    if len(cif) < 8:
        cif = cif.zfill(8)
    return cif


def cif_candidates(raw):
    """Kembalikan semua kandidat CIF yang unik dari satu isi GForm."""
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return []
    runs = re.findall(r"\d+", str(raw).strip())
    candidates = []
    for run in runs:
        if len(run) >= 5:
            cif = run.zfill(8)
            if cif not in candidates:
                candidates.append(cif)
    return candidates


def extract_nasabah_name(raw):
    """Ambil nama nasabah fallback jika GForm menggabungkan CIF dan nama dalam satu kolom."""
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return None
    s = str(raw).strip()
    if not re.search(r"\d{5,}", s):
        return None
    parts = re.split(r"\s*(?:-|–|—|\||/)\s*", s)
    for part in parts:
        name = re.sub(r"\b(?:No\.?\s*)?(?:CIF)?\s*[:#]?\s*\d[\d.\s]*\b", "", part, flags=re.I).strip()
        name = re.sub(r"^\W+|\W+$", "", name).strip()
        if name and not name.isdigit():
            return name
    return None


def normalize_column_name(value):
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    text = re.sub(r"[\u200b-\u200d\ufeff]", "", text)
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def detect_columns(df):
    cols = {c: normalize_column_name(c) for c in df.columns}
    found = {}
    for field, kws in C.FORM_COLUMN_KEYWORDS.items():
        if field in C.FORM_COLUMN_OVERRIDE:
            found[field] = C.FORM_COLUMN_OVERRIDE[field]
            continue
        for kw in kws:
            normalized_kw = normalize_column_name(kw)
            hit = [c for c, low in cols.items() if normalized_kw in low and c not in found.values()]
            if field == "pegawai":
                hit = [c for c in hit if "nasabah" not in cols[c]]
            if hit:
                found[field] = hit[0]
                break
    return found


def parse_waktu(s):
    """Tanggal + jam dalam satu sel. Coba ISO (2026-11-25 18:46:09) dulu, sisanya format Indonesia (25/11/2026 18:46:09)."""
    s = s.astype(str).str.strip().replace({"": None, "nan": None, "NaT": None, "None": None})
    iso = pd.to_datetime(s, format="ISO8601", errors="coerce")
    rest = s.where(iso.isna())
    alt = pd.to_datetime(rest, dayfirst=True, errors="coerce", format="mixed")
    return iso.fillna(alt)


def read_form(file_storage):
    name = str(
        getattr(file_storage, "filename", None)
        or getattr(file_storage, "name", file_storage)
    ).lower()
    if name.endswith(".csv"):
        return pd.read_csv(file_storage, dtype=str)
    return pd.read_excel(file_storage, dtype=str)


def to_records(df):
    return json.loads(df.to_json(orient="records", date_format="iso", force_ascii=False))


# ---------------------------------------------------------------- engine
def process(form_df):
    src = load_source()
    by_name, by_code = load_master()
    mp = detect_columns(form_df)
    if "cif" not in mp:
        raise ValueError("Kolom CIF tidak ditemukan di file form. Header yang terbaca: " + ", ".join(map(str, form_df.columns)))

    def col(f):
        return form_df[mp[f]] if f in mp else pd.Series([None] * len(form_df), index=form_df.index)

    df = pd.DataFrame({
        "timestamp": parse_waktu(col("timestamp")),
        "nip": col("nip").fillna("").astype(str).str.strip(),
        "pegawai": col("pegawai").fillna("").astype(str).str.strip(),
        "jabatan": col("jabatan").fillna("").astype(str).str.strip(),
        "cabang_form": col("cabang").fillna("").astype(str).str.strip(),
        "cif_form": col("cif").fillna("").astype(str).str.strip(),
        "nama_nasabah_form": col("nama_nasabah").fillna("").astype(str).str.strip(),
    })
    df["cif"] = df["cif_form"].map(clean_cif)
    source_index = set(src.index)
    resolved_cif = []
    for raw, fallback in zip(df["cif_form"], df["cif"]):
        matches = [cif for cif in cif_candidates(raw) if cif in source_index]
        if len(matches) == 1:
            resolved_cif.append(matches[0])
        else:
            resolved_cif.append(fallback)
    df["cif"] = resolved_cif
    df["nama_nasabah_form"] = df.apply(
        lambda r: r["nama_nasabah_form"] or extract_nasabah_name(r["cif_form"]),
        axis=1,
    )
    df = df.sort_values("timestamp", kind="stable", na_position="last").reset_index(drop=True)

    df = df.join(src, on="cif")
    df["nama_nasabah"] = df["nama_nasabah"].fillna(df["nama_nasabah_form"]).fillna("")
    df["ditemukan"] = df["cif"].isin(src.index)
    df["duplikat"] = df["ditemukan"] & df.duplicated("cif", keep="first")

    # cabang & cluster dari master
    kode, nama_cab, cluster, target_ind, total_tgt, front = [], [], [], [], [], []
    kk = {f"k{i}": [] for i in range(1, 8)}
    tak_dikenal = set()
    for cf in df["cabang_form"]:
        mcode = re.match(r"\s*(\d{1,5})\b", cf)
        rec = (by_code.get(mcode.group(1).zfill(5)) if mcode else None) \
            or by_name.get(norm_branch(re.sub(r"^\s*\d+\s*[-–]\s*", "", cf)))
        kode.append(rec["kode"] if rec else "")
        nama_cab.append(rec["nama"] if rec else cf)
        cluster.append(rec["cluster"] if rec and rec["cluster"] else C.CLUSTER_UNMAPPED)
        target_ind.append(rec["target_individu"] if rec else None)
        total_tgt.append(rec["total_target"] if rec else None)
        front.append(rec["frontliner"] if rec else None)
        for i in range(1, 8):
            kk[f"k{i}"].append(rec[f"k{i}"] if rec else None)
        if not rec and cf:
            tak_dikenal.add(cf)
    for i in range(1, 8):
        df[f"k{i}"] = kk[f"k{i}"]
    df.attrs["cabang_tak_dikenal"] = sorted(tak_dikenal)
    df["kode_cabang"], df["cabang"], df["cluster"] = kode, nama_cab, cluster
    df["target_individu"], df["total_target"], df["frontliner"] = target_ind, total_tgt, front

    status, alasan = [], []
    for r in df.itertuples():
        why, st = [], []
        if not r.ditemukan:
            why.append("CIF tidak ditemukan di sumber data" if r.cif else "Nomor CIF tidak terbaca dari form")
            st.append("INVALID")
        else:
            if r.duplikat:
                why.append("CIF sudah tercatat pada respons sebelumnya"); st.append("DUPLICATE")
            if pd.isna(r.tgl_buka_cif):
                why.append("Tanggal buka CIF tidak terbaca"); st.append("CIF NOT ELIGIBLE")
            elif r.tgl_buka_cif.year < 1990:
                why.append("Tanggal buka CIF tidak wajar di sumber data (cek manual)"); st.append("CIF NOT ELIGIBLE")
            elif r.tgl_buka_cif > pd.Timestamp(C.CIF_OPEN_MAX):
                why.append(f"CIF dibuka setelah {C.CIF_OPEN_MAX:%d-%m-%Y}"); st.append("CIF NOT ELIGIBLE")
        if r.ditemukan and not pd.isna(r.prioritas):
            allowed = C.PRIORITY_ALLOWED_CLUSTERS.get(int(r.prioritas))
            if allowed is None:
                if not C.UNDECIDED_PRIORITY_ALLOWED:
                    why.append(f"Prioritas {int(r.prioritas)} belum ditetapkan boleh"); st.append("PRIORITY NOT ELIGIBLE")
            elif r.cluster == C.CLUSTER_UNMAPPED and r.prioritas != 5:
                why.append("Cluster cabang belum terisi di master_cabang.csv"); st.append("CEK CLUSTER")
            elif r.cluster != C.CLUSTER_UNMAPPED and r.cluster not in allowed:
                why.append(f"Prioritas {int(r.prioritas)} tidak berlaku untuk cluster {r.cluster}"); st.append("PRIORITY NOT ELIGIBLE")
        status.append(st[0] if st else "VALID")
        alasan.append("; ".join(why))
    df["status"], df["alasan"] = status, alasan
    df["valid"] = df["status"] == "VALID"
    df["reward"] = df["valid"] * C.REWARD_PER_CIF
    return df, mp


def aggregate(df):
    key = df["nip"].where(df["nip"] != "", df["pegawai"].str.upper())
    df = df.assign(_key=key)

    def agg(g):
        first = g.iloc[0]
        valid = int(g["valid"].sum())
        tgt = first["target_individu"]
        return pd.Series({
            "nip": first["nip"], "pegawai": first["pegawai"], "jabatan": first["jabatan"],
            "kode_cabang": first["kode_cabang"], "cabang": first["cabang"], "cluster": first["cluster"],
            "target_individu": tgt, "total_input": len(g), "aktivasi_valid": valid,
            "achievement": round(valid / tgt * 100, 1) if pd.notna(tgt) and tgt > 0 else None,
            "eligible": bool(pd.notna(tgt) and tgt > 0 and valid >= tgt),
        })
    emp = df.groupby("_key", sort=False).apply(agg, include_groups=False).reset_index(drop=True)
    emp["reward"] = emp["aktivasi_valid"] * C.REWARD_PER_CIF * emp["eligible"]
    emp = emp.sort_values(["aktivasi_valid", "total_input"], ascending=False).reset_index(drop=True)

    g = df.groupby(["cabang", "kode_cabang", "cluster"], dropna=False)
    br = g.agg(total_input=("cif_form", "size"), aktivasi_valid=("valid", "sum"),
               duplicate=("status", lambda s: (s == "DUPLICATE").sum()),
               invalid=("status", lambda s: (s == "INVALID").sum()),
               out_of_period=("status", lambda s: (s == "OUT OF PERIOD").sum()),
               total_target=("total_target", "first"), target_individu=("target_individu", "first"),
               **{f"k{i}": (f"k{i}", "first") for i in range(1, 8)},
               ).reset_index()
    br["achievement"] = (br["aktivasi_valid"] / br["target_individu"] * 100).where(br["target_individu"] > 0).round(1)
    elig = emp[emp.eligible].groupby("cabang")["reward"].sum()
    br["reward"] = br["cabang"].map(elig).fillna(0).astype(int)
    br = br.sort_values("aktivasi_valid", ascending=False).reset_index(drop=True)

    top = (emp[emp.aktivasi_valid > 0].sort_values("aktivasi_valid", ascending=False)
           .groupby("cabang", sort=False).head(1)[["cabang", "cluster", "pegawai", "nip", "aktivasi_valid"]]
           .reset_index(drop=True))
    return emp, br, top


def build_payload(df, mp):
    emp, br, top = aggregate(df)
    sc = df["status"].value_counts()
    matched = df[df["ditemukan"]]
    kpi = {
        "total_respons": len(df),
        "cif_cocok": int(df["ditemukan"].sum()),
        "valid": int(df["valid"].sum()),
        "invalid": int(sc.get("INVALID", 0)),
        "duplicate": int(sc.get("DUPLICATE", 0)),
        "out_of_period": int(sc.get("OUT OF PERIOD", 0)),
        "cif_not_eligible": int(sc.get("CIF NOT ELIGIBLE", 0)),
        "priority_not_eligible": int(sc.get("PRIORITY NOT ELIGIBLE", 0) + sc.get("CEK CLUSTER", 0)),
        "peserta": int(emp.shape[0]),
        "peserta_eligible": int(emp.eligible.sum()),
        "reward": int(emp["reward"].sum()),
        "reward_per_cif": C.REWARD_PER_CIF,
    }
    charts = {
        "status": {k: int(v) for k, v in sc.items()},
        "cluster": {k: int(v) for k, v in df[df.valid].groupby("cluster").size().items()},
        "prioritas": {
            "total": {int(k): int(v) for k, v in matched.groupby("prioritas").size().items()},
            "valid": {int(k): int(v) for k, v in matched[matched.valid].groupby("prioritas").size().items()},
        },
        "top_cabang": to_records(br.head(10)[["cabang", "aktivasi_valid"]]),
    }
    d = df.copy()
    d["timestamp"] = d["timestamp"].dt.strftime("%d-%m-%Y %H:%M")
    d["tgl_buka_cif"] = d["tgl_buka_cif"].dt.strftime("%d-%m-%Y")
    d["tgl_regis_bales"] = d["tgl_regis_bales"].dt.strftime("%d-%m-%Y")
    detail = d[["timestamp", "nip", "pegawai", "cabang", "cluster", "cif_form", "cif", "nama_nasabah",
                "tgl_buka_cif", "tgl_regis_bales", "prioritas", "status", "alasan"]]
    return {
        "mapping": mp,
        "periode": f"{C.PROGRAM_START:%d %b %Y} – {C.PROGRAM_END:%d %b %Y}",
        "kpi": kpi, "charts": charts,
        "pegawai": to_records(emp), "cabang": to_records(br), "top": to_records(top),
        "detail": to_records(detail),
        "cluster_kosong": bool((df["cluster"] == C.CLUSTER_UNMAPPED).any()),
        "cabang_tak_dikenal": df.attrs.get("cabang_tak_dikenal", []),
    }


def export_excel(df, path):
    emp, br, top = aggregate(df)
    cols = ["timestamp", "nip", "pegawai", "jabatan", "kode_cabang", "cabang", "cluster", "cif_form", "cif",
            "nama_nasabah", "tgl_buka_cif", "tgl_regis_bales", "prioritas", "status", "alasan", "reward"]
    base = df[cols]
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        base.to_excel(xw, sheet_name="Hasil Matching", index=False)
        base[base.status == "VALID"].to_excel(xw, sheet_name="Valid", index=False)
        base[base.status == "INVALID"].to_excel(xw, sheet_name="Invalid", index=False)
        base[base.status == "DUPLICATE"].to_excel(xw, sheet_name="Duplicate", index=False)
        base[base.status == "OUT OF PERIOD"].to_excel(xw, sheet_name="Out of Period", index=False)
        emp.to_excel(xw, sheet_name="Rekap Pegawai", index=False)
        br.to_excel(xw, sheet_name="Rekap Cabang", index=False)
        top.to_excel(xw, sheet_name="Top 1 per Cabang", index=False)
        (df[df.ditemukan].groupby("prioritas").agg(total=("cif", "size"), valid=("valid", "sum")).reset_index()
         ).to_excel(xw, sheet_name="Rekap Prioritas", index=False)
        (df.groupby("cluster").agg(input=("cif_form", "size"), valid=("valid", "sum")).reset_index()
         ).to_excel(xw, sheet_name="Rekap Cluster", index=False)
