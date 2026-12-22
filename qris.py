from pathlib import Path

import pandas as pd

from merchant import to_number

MONTHS = (
    ("JAN", "Januari"),
    ("FEB", "Februari"),
    ("MAR", "Maret"),
    ("APR", "April"),
    ("MEI", "Mei"),
    ("JUN", "Juni"),
    ("JUL", "Juli"),
    ("AGT", "Agustus"),
    ("SEP", "September"),
    ("OKT", "Oktober"),
    ("NOV", "November"),
    ("DES", "Desember"),
)


def _column_map(columns):
    return {" ".join(str(column).strip().lower().split()): column for column in columns}


def read_file(source):
    if isinstance(source, (str, Path)) and not Path(source).is_file():
        raise FileNotFoundError(f"File data QRIS tidak ditemukan: {source}")
    try:
        frame = pd.read_excel(source, dtype=object)
    except Exception as exc:
        raise ValueError(f"File data QRIS tidak dapat dibaca: {exc}") from exc
    return process(frame)


def process(frame):
    frame = frame.copy()
    columns = _column_map(frame.columns)
    required = (
        "merchant name",
        "kantor cabang",
        "total trx 2025",
        "total sv 2025",
        "total trx 2026",
        "total sv 2026",
    )
    missing = [name for name in required if name not in columns]
    if missing:
        raise ValueError("Kolom wajib tidak ditemukan: " + ", ".join(missing))

    merchant_column = columns["merchant name"]
    branch_column = columns["kantor cabang"]
    names = frame[merchant_column].fillna("").astype(str).str.strip()
    frame = frame[~names.str.match(r"(?i)^(?:grand )?total$|^$")].copy()

    frame["_merchant"] = frame[merchant_column].fillna("").astype(str).str.strip()
    frame["_branch"] = frame[branch_column].fillna("Tidak diketahui").astype(str).str.strip()
    frame.loc[frame["_branch"] == "", "_branch"] = "Tidak diketahui"
    for year in ("2025", "2026"):
        for metric in ("trx", "sv"):
            column = columns[f"total {metric} {year}"]
            frame[f"_{metric}_{year}"] = frame[column].map(to_number)

    available_months = []
    for code, label in MONTHS:
        trx_name, sv_name = f"trx {code.lower()}", f"sv {code.lower()}"
        if trx_name in columns and sv_name in columns:
            frame[f"_trx_{code}"] = frame[columns[trx_name]].map(to_number)
            frame[f"_sv_{code}"] = frame[columns[sv_name]].map(to_number)
            available_months.append({"code": code, "label": label})
    if not available_months:
        raise ValueError("Kolom bulanan TRX dan SV tidak ditemukan.")

    frame.attrs["available_months"] = available_months
    return frame


def _number(value):
    return int(round(float(value or 0)))


def _records(frame):
    return [
        {
            "merchant": row["_merchant"],
            "branch": row["_branch"],
            "trx": _number(row["_trx"]),
            "sv": _number(row["_sv"]),
        }
        for _, row in frame.iterrows()
    ]


def build_payload(frame, year, month=None, branch=None):
    year = str(year)
    if year not in ("2025", "2026"):
        raise ValueError("Tahun yang tersedia adalah 2025 dan 2026.")

    available_months = frame.attrs["available_months"]
    if month:
        month = str(month).upper()
        if year != "2026" or month not in {item["code"] for item in available_months}:
            raise ValueError("Rincian bulan hanya tersedia untuk bulan yang tercantum pada 2026.")

    branch_options = sorted(frame["_branch"].unique().tolist(), key=str.casefold)
    if branch and branch not in branch_options:
        raise ValueError("Cabang yang dipilih tidak ditemukan pada data.")
    if branch:
        frame = frame[frame["_branch"] == branch]

    if month:
        trx_column, sv_column = f"_trx_{month}", f"_sv_{month}"
        note = f"Menampilkan rekap {dict(MONTHS)[month]} 2026. Data harian tidak tersedia."
        chart_labels = [dict(MONTHS)[month]]
        chart_trx = [_number(frame[trx_column].sum())]
        chart_sv = [_number(frame[sv_column].sum())]
    elif year == "2026":
        trx_column, sv_column = "_trx_2026", "_sv_2026"
        note = "Menampilkan total 2026 dan tren bulanan. Data harian tidak tersedia."
        chart_labels = [item["label"] for item in available_months]
        chart_trx = [_number(frame[f"_trx_{item['code']}"].sum()) for item in available_months]
        chart_sv = [_number(frame[f"_sv_{item['code']}"].sum()) for item in available_months]
    else:
        trx_column, sv_column = "_trx_2025", "_sv_2025"
        note = "Data 2025 hanya tersedia sebagai total tahunan; rincian bulan dan hari tidak tersedia."
        chart_labels = ["Total 2025"]
        chart_trx = [_number(frame[trx_column].sum())]
        chart_sv = [_number(frame[sv_column].sum())]

    selected = frame.assign(_trx=frame[trx_column], _sv=frame[sv_column])
    active = selected[(selected["_trx"] > 0) | (selected["_sv"] > 0)]
    sorted_merchants = active.sort_values("_sv", ascending=False)
    top_merchants = _records(sorted_merchants.head(10))
    share_merchants = sorted_merchants.head(5)
    share_labels = share_merchants["_merchant"].tolist()
    share_values = [_number(value) for value in share_merchants["_sv"]]
    other_sv = _number(active["_sv"].sum() - share_merchants["_sv"].sum())
    if other_sv > 0:
        share_labels.append("Merchant lainnya")
        share_values.append(other_sv)

    branches = (
        selected.groupby("_branch", dropna=False)
        .agg(
            trx=("_trx", "sum"),
            sv=("_sv", "sum"),
            merchants=("_merchant", "size"),
        )
        .reset_index()
        .sort_values("sv", ascending=False)
    )
    branch_records = [
        {
            "branch": row["_branch"],
            "trx": _number(row["trx"]),
            "sv": _number(row["sv"]),
            "merchants": int(row["merchants"]),
        }
        for _, row in branches.iterrows()
    ]

    return {
        "year": year,
        "month": month,
        "branch": branch,
        "branch_options": branch_options,
        "months": available_months if year == "2026" else [],
        "note": note,
        "kpi": {
            "trx": _number(selected["_trx"].sum()),
            "sv": _number(selected["_sv"].sum()),
            "active_merchants": int(len(active)),
        },
        "chart": {"labels": chart_labels, "trx": chart_trx, "sv": chart_sv},
        "sv_share": {"labels": share_labels, "values": share_values},
        "top_merchants": top_merchants,
        "branches": branch_records,
    }
