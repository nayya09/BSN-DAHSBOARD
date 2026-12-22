from datetime import datetime
from functools import wraps
import hmac
import json
import os
from pathlib import Path
import secrets
import uuid

from flask import Flask, redirect, render_template, request, jsonify, send_file, session, url_for
import config as C
import processor as P
import merchant
import qris

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32),
    MAX_CONTENT_LENGTH=50 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)
UPLOAD_DIR = Path(app.instance_path) / "uploads"
UPLOAD_EXTENSIONS = {
    "aktivasi": {".xlsx", ".xls", ".csv"},
    "merchant": {".xlsx", ".xls"},
}

# Daftar fitur di halaman utama. Tambah / ubah di sini.
FEATURES = [
    {"slug": "aktivasi", "title": "Rekap Aktivasi ETB Bale Syariah",
     "desc": "Rekapitulasi dan evaluasi pencapaian aktivasi Bale Syariah melalui frontliner per pegawai, cabang, dan cluster.", "ready": True},
    {"slug": "reward-merchant", "title": "Reward Merchant",
     "desc": "Hitung reward merchant dari tiering transaksi dan saldo mengendap.", "ready": True},
    {"slug": "qris-trx-sv", "title": "Dashboard Transaksi QRIS",
     "desc": "Monitoring jumlah transaksi (TRX) dan sales volume (SV) QRIS per tahun, bulan, dan cabang.", "ready": True},
    {"slug": "target-echannel", "title": "Target Akuisisi E-Channel",
     "desc": "Target dan prediksi akuisisi, transaksi, dan volume per cabang.", "ready": False},
    {"slug": "fitur-4", "title": "Fitur 4", "desc": "soon from nay.", "ready": False},
    {"slug": "fitur-5", "title": "Fitur 5", "desc": "soon from nay.", "ready": False},
]
_last = {"df": None, "activation_mapping": None, "merchant": None, "qris": None}


@app.context_processor
def inject_admin_state():
    return {"is_admin": session.get("is_admin") is True}


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("is_admin") is not True:
            return jsonify(error="Akses khusus admin. Silakan login sebagai admin."), 401
        return view(*args, **kwargs)
    return wrapped


def saved_upload_path(feature):
    manifest_path = UPLOAD_DIR / f"{feature}.json"
    if not manifest_path.exists():
        return None

    with manifest_path.open(encoding="utf-8") as manifest_file:
        manifest = json.load(manifest_file)
    filename = manifest.get("filename")
    if (not isinstance(filename, str) or Path(filename).name != filename
            or not filename.startswith(feature + "_")
            or Path(filename).suffix.lower() not in UPLOAD_EXTENSIONS[feature]):
        raise ValueError(f"Manifest upload {feature} tidak valid.")

    path = UPLOAD_DIR / filename
    if not path.is_file():
        raise FileNotFoundError(f"File upload {feature} yang tersimpan tidak ditemukan.")
    return path


def persist_upload(feature, upload, process_file):
    extension = Path(upload.filename or "").suffix.lower()
    if extension not in UPLOAD_EXTENSIONS[feature]:
        supported = ", ".join(sorted(UPLOAD_EXTENSIONS[feature]))
        raise ValueError(f"Format file tidak didukung. Gunakan: {supported}.")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    previous_path = saved_upload_path(feature)
    upload_id = uuid.uuid4().hex
    staging_path = UPLOAD_DIR / f".{feature}_{upload_id}{extension}"
    final_path = UPLOAD_DIR / f"{feature}_{upload_id}{extension}"
    manifest_path = UPLOAD_DIR / f"{feature}.json"
    staging_manifest = UPLOAD_DIR / f".{feature}_{upload_id}.json"
    committed = False

    try:
        upload.save(staging_path)
        processed = process_file(staging_path)
        os.replace(staging_path, final_path)
        with staging_manifest.open("w", encoding="utf-8") as manifest_file:
            json.dump({"filename": final_path.name}, manifest_file)
        os.replace(staging_manifest, manifest_path)
        committed = True

        if previous_path and previous_path != final_path:
            try:
                previous_path.unlink()
            except OSError:
                app.logger.exception("Could not remove the replaced %s upload.", feature)
        return processed
    except Exception:
        for path in (staging_path, staging_manifest):
            if path.exists():
                path.unlink()
        if not committed and final_path.exists():
            final_path.unlink()
        raise


def load_saved_activation():
    if _last["df"] is None:
        path = saved_upload_path("aktivasi")
        if path:
            _last["df"], _last["activation_mapping"] = P.process(P.read_form(path))
    return _last["df"]


def load_saved_merchant():
    if _last["merchant"] is None:
        path = saved_upload_path("merchant")
        if path:
            _last["merchant"] = merchant.process(merchant.read_file(path))
    return _last["merchant"]


@app.route("/")
def hub():
    return render_template("hub.html", features=FEATURES)


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("is_admin") is True:
        return redirect(url_for("hub"))

    configured_password = os.environ.get("BSN_ADMIN_PASSWORD")
    error = None
    status = 200
    if request.method == "POST":
        if not configured_password:
            error = "Password admin belum dikonfigurasi di environment server."
            status = 503
        elif not hmac.compare_digest(request.form.get("password", ""), configured_password):
            error = "Password admin salah."
            status = 401
        else:
            session.clear()
            session["is_admin"] = True
            return redirect(url_for("hub"))
    return render_template(
        "admin_login.html",
        error=error,
        admin_configured=bool(configured_password),
    ), status


@app.post("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("hub"))


@app.route("/fitur/aktivasi")
def aktivasi():
    return render_template("aktivasi.html", cfg=C)


@app.route("/fitur/reward-merchant")
def reward_merchant():
    return render_template("reward_merchant.html")


@app.route("/fitur/qris-trx-sv")
def qris_dashboard():
    return render_template("qris.html")


@app.route("/fitur/<slug>")
def soon(slug):
    f = next((x for x in FEATURES if x["slug"] == slug), None)
    if not f:
        return render_template("soon.html", f={"title": "Fitur tidak ditemukan", "desc": ""}), 404
    return render_template("soon.html", f=f)


@app.post("/api/aktivasi/process")
@admin_required
def api_process():
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify(error="Pilih file Excel atau CSV hasil Google Form terlebih dahulu."), 400
    try:
        df, mp = persist_upload(
            "aktivasi",
            f,
            lambda path: P.process(P.read_form(path)),
        )
        _last["df"] = df
        _last["activation_mapping"] = mp
        return jsonify(P.build_payload(df, mp))
    except FileNotFoundError as e:
        return jsonify(error=str(e)), 500
    except ValueError as e:
        return jsonify(error=str(e)), 400
    except Exception as e:
        app.logger.exception("Failed to process activation upload.")
        return jsonify(error=f"File tidak bisa diproses atau disimpan: {e}"), 400


@app.get("/api/aktivasi/current")
def api_activation_current():
    try:
        df = load_saved_activation()
        if df is None:
            return jsonify(available=False)
        return jsonify(
            available=True,
            payload=P.build_payload(df, _last["activation_mapping"]),
        )
    except Exception as e:
        app.logger.exception("Failed to load saved activation upload.")
        return jsonify(error=f"Data aktivasi tersimpan tidak bisa dimuat: {e}"), 500


@app.get("/api/aktivasi/export")
@admin_required
def api_export():
    try:
        df = load_saved_activation()
    except Exception as e:
        app.logger.exception("Failed to load activation data for export.")
        return jsonify(error=f"Data aktivasi tersimpan tidak bisa dimuat: {e}"), 500
    if df is None:
        return jsonify(error="Belum ada hasil. Upload file form dulu."), 400
    path = C.BASE_DIR / "exports" / f"rekap_aktivasi_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
    P.export_excel(df, path)
    return send_file(path, as_attachment=True)


@app.post("/api/reward-merchant/process")
@admin_required
def api_reward_merchant_process():
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify(error="Pilih file Excel data merchant terlebih dahulu."), 400
    try:
        df = persist_upload(
            "merchant",
            f,
            lambda path: merchant.process(merchant.read_file(path)),
        )
        _last["merchant"] = df
        return jsonify(merchant.build_payload(df))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    except Exception as e:
        app.logger.exception("Failed to process merchant upload.")
        return jsonify(error=f"File tidak bisa diproses atau disimpan: {e}"), 400


@app.get("/api/reward-merchant/current")
def api_reward_merchant_current():
    try:
        df = load_saved_merchant()
        if df is None:
            return jsonify(available=False)
        return jsonify(available=True, payload=merchant.build_payload(df))
    except Exception as e:
        app.logger.exception("Failed to load saved merchant upload.")
        return jsonify(error=f"Data merchant tersimpan tidak bisa dimuat: {e}"), 500


@app.get("/api/reward-merchant/export")
@admin_required
def api_reward_merchant_export():
    try:
        df = load_saved_merchant()
    except Exception as e:
        app.logger.exception("Failed to load merchant data for export.")
        return jsonify(error=f"Data merchant tersimpan tidak bisa dimuat: {e}"), 500
    if df is None:
        return jsonify(error="Belum ada hasil. Upload file data merchant dulu."), 400
    path = C.BASE_DIR / "exports" / f"hasil_reward_merchant_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
    merchant.export_excel(df, path)
    return send_file(path, as_attachment=True)


@app.get("/api/qris/dashboard")
def api_qris_dashboard():
    try:
        if _last["qris"] is None:
            _last["qris"] = qris.read_file(C.DATA_DIR / "qris_nov.xlsx")
        year = request.args.get("year", "2026")
        month = request.args.get("month") or None
        branch = request.args.get("branch") or None
        return jsonify(qris.build_payload(_last["qris"], year, month, branch))
    except FileNotFoundError as e:
        return jsonify(error=str(e)), 500
    except ValueError as e:
        return jsonify(error=str(e)), 400


if __name__ == "__main__":
    app.run(debug=False, port=5000)
