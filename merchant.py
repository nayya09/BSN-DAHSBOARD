import re
import io
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill

POTENSI = "Potensi Reward"
MINIMUM = "Saldo Minimum Reward"
DIBERIKAN = "Reward Yg Akan Diberikan"


def tiering(amount):
    if amount >= 250_000_000:
        return 550_000, 125_000_000
    if amount > 200_000_000:
        return 450_000, 100_000_000
    if amount > 150_000_000:
        return 350_000, 75_000_000
    if amount > 100_000_000:
        return 250_000, 50_000_000
    if amount >= 50_000_000:
        return 150_000, 25_000_000
    return 0, 0


def to_number(value):
    if isinstance(value, (int, float)):
        return 0.0 if pd.isna(value) else float(value)
    text = re.sub(r"[^\d.,-]", "", str(value))
    if "." in text and "," in text:
        decimal = "." if text.rfind(".") > text.rfind(",") else ","
        text = text.replace("," if decimal == "." else ".", "").replace(decimal, ".")
    elif re.fullmatch(r"-?\d{1,3}([.,]\d{3})+", text):
        text = re.sub(r"[.,]", "", text)
    else:
        text = text.replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return 0.0


def find_column(columns, predicate):
    return next((c for c in columns if predicate(str(c).strip().lower())), None)


def read_file(file_storage):
    excel = pd.ExcelFile(file_storage)
    last_error = None
    for sheet in excel.sheet_names:
        try:
            raw = pd.read_excel(file_storage, sheet_name=sheet, header=None, dtype=object)
            for index, row in raw.iterrows():
                names = [" ".join(str(v).split()) for v in row]
                lowered = [n.lower() for n in names]
                if "merchant name" in lowered:
                    df = raw.iloc[index + 1:].copy()
                    df.columns = names
                    df = df.loc[:, df.columns.str.lower() != "nan"]
                    df = df.dropna(how="all")
                    if not df.empty:
                        return df
        except Exception as exc:
            last_error = exc
    if last_error:
        raise ValueError(f"Header 'Merchant Name' tidak ditemukan atau file tidak dapat dibaca: {last_error}")
    raise ValueError("Header 'Merchant Name' tidak ditemukan di setiap sheet.")


def process(df):
    df = df.copy()
    columns = list(df.columns)

    name_col = find_column(columns, lambda c: c == "merchant name")
    amount_col = find_column(columns, lambda c: c == "amount transaksi")
    saldo_col = find_column(columns, lambda c: c.startswith("saldo") and "minimum" not in c)

    if not name_col:
        raise ValueError("Kolom 'Merchant Name' tidak ditemukan.")
    if not amount_col:
        raise ValueError("Kolom 'Amount Transaksi' tidak ditemukan.")
    if not saldo_col:
        raise ValueError("Kolom saldo transaksi tidak ditemukan.")

    names = df[name_col].fillna("").astype(str).str.strip()
    df = df[~names.str.match(r"(?i)^$|(grand )?total\b")].copy()
    df[amount_col] = df[amount_col].map(to_number)
    df[saldo_col] = df[saldo_col].map(to_number)

    tiers = [tiering(amount) for amount in df[amount_col]]
    potensi = [tier[0] for tier in tiers]
    minimum = [tier[1] for tier in tiers]
    diberikan = [
        p if p > 0 and saldo >= limit else 0
        for p, limit, saldo in zip(potensi, minimum, df[saldo_col])
    ]

    for output_name, values in ((POTENSI, potensi), (MINIMUM, minimum), (DIBERIKAN, diberikan)):
        existing = find_column(df.columns, lambda c: c == output_name.lower())
        target = existing or output_name
        df[target] = values
        if existing and existing != output_name:
            df = df.rename(columns={existing: output_name})

    df = df.sort_values(amount_col, ascending=False, kind="stable").reset_index(drop=True)
    df.insert(0, "Status Reward", [
        "DIBERIKAN" if reward > 0 else "TIDAK DIBERIKAN"
        for reward in df[DIBERIKAN]
    ])
    df.attrs["amount_col"] = amount_col
    df.attrs["saldo_col"] = saldo_col
    df.attrs["name_col"] = name_col
    return df


def build_payload(df):
    name_col = df.attrs["name_col"]
    amount_col = df.attrs["amount_col"]
    saldo_col = df.attrs["saldo_col"]

    given = df[df[DIBERIKAN] > 0]
    by_branch = (
        df.groupby("Kantor Cabang", dropna=False)
        .agg(
            merchant=("Merchant Name", "size"),
            transaksi=("Jumlah Transaksi", "sum"),
            amount=(amount_col, "sum"),
            potensi=(POTENSI, "sum"),
            diberikan=(DIBERIKAN, "sum"),
        )
        .reset_index()
    )
    by_branch = by_branch.rename(columns={"Kantor Cabang": "cabang"})
    by_branch = by_branch.sort_values("diberikan", ascending=False)

    records = df.copy()
    for column in [amount_col, saldo_col, POTENSI, MINIMUM, DIBERIKAN]:
        if column in records.columns:
            records[column] = records[column].fillna(0)

    return {
        "kpi": {
            "merchant": len(df),
            "merchant_eligible": len(given),
            "merchant_not_eligible": len(df) - len(given),
            "jumlah_transaksi": int(pd.to_numeric(df["Jumlah Transaksi"], errors="coerce").fillna(0).sum()),
            "amount_transaksi": int(df[amount_col].sum()),
            "potensi_reward": int(df[POTENSI].sum()),
            "reward_diberikan": int(df[DIBERIKAN].sum()),
        },
        "top_merchant": records.nlargest(10, amount_col)[
            [name_col, "Kantor Cabang", amount_col, DIBERIKAN]
        ].rename(columns={
            name_col: "merchant",
            "Kantor Cabang": "cabang",
            amount_col: "amount",
            DIBERIKAN: "reward",
        }).to_dict(orient="records"),
        "cabang": by_branch.to_dict(orient="records"),
        "detail": records.to_dict(orient="records"),
        "columns": list(records.columns),
    }


def export_excel(df, path):
    df_export = df.copy()
    for column in ["Jumlah Transaksi", df.attrs["amount_col"], df.attrs["saldo_col"], POTENSI, MINIMUM, DIBERIKAN]:
        if column in df_export.columns:
            df_export[column] = df_export[column].fillna(0)

    total = {column: None for column in df_export.columns}
    name_col = df.attrs["name_col"]
    total[name_col] = "TOTAL"
    total[POTENSI] = df[POTENSI].sum()
    total[DIBERIKAN] = df[DIBERIKAN].sum()
    df_export = pd.concat([df_export, pd.DataFrame([total])], ignore_index=True)

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df_export.to_excel(writer, index=False, sheet_name="Reward Merchant")
        ws = writer.sheets["Reward Merchant"]
        for index, name in enumerate(df_export.columns, start=1):
            head = ws.cell(1, index)
            head.fill = PatternFill("solid", fgColor="38761D")
            head.font = Font(bold=True, color="FFFFFF")
            head.alignment = Alignment(horizontal="center")
            ws.column_dimensions[head.column_letter].width = min(36, max(16, len(str(name)) + 4))
        for row in range(2, len(df_export) + 2):
            for column in range(1, len(df_export.columns) + 1):
                name = df_export.columns[column - 1]
                if name in [df.attrs["amount_col"], df.attrs["saldo_col"], POTENSI, MINIMUM, DIBERIKAN]:
                    ws.cell(row, column).number_format = "#,##0"
        ws.freeze_panes = "C2"
        for cell in ws[ws.max_row]:
            cell.font = Font(bold=True)
