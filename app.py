from pathlib import Path
import traceback

import pandas as pd
from flask import Flask, render_template, request, send_file

import algoritma as alg
from geocoding import muat_tps
from jalan import matriks_jalan
from peta import buat_peta

ROOT = Path(__file__).resolve().parent
app = Flask(__name__)

FILE_TPS = ROOT / "lokasi_pengangkutan_per_hari__dan_daftar_induk_tps.csv"
FILE_LALIN = ROOT / "data_kejenuhan_lalu_lintas.csv"
FILE_KOORDINAT = ROOT / "tps_geocoded.csv"


def muat_data():
    df = muat_tps(str(FILE_TPS), str(FILE_KOORDINAT))
    kecepatan = alg.muat_kecepatan(str(FILE_LALIN))
    titik = [alg.POOL, alg.TPA] + list(zip(df["lat"], df["lon"]))
    matriks, asli = matriks_jalan(titik, alg.buat_matriks(df))
    return df, kecepatan, matriks, asli


def statistik(df):
    return {
        "jumlah_tps": int(len(df)),
        "total_volume": round(float(df["volume"].sum()), 1),
        "volume_rata": round(float(df["volume"].mean()), 1),
        "jumlah_kecamatan": int(df["armada"].nunique()),
        "koordinat_perkiraan": int((~df["level"].isin(["alamat", "manual"])).sum()),
    }


@app.route("/", methods=["GET", "POST"])
def index():
    error = None
    hasil_halaman = None
    peta_html = None
    nilai = {
        "skenario": "normal"
    }

    try:
        df, kecepatan, D, jarak_asli = muat_data()
        stats = statistik(df)

        if request.method == "POST":
            nilai.update({k: request.form.get(k, nilai[k]) for k in nilai})
            skenario = nilai["skenario"]
            w = alg.BOBOT
            kapasitas = alg.KAPASITAS

            if skenario not in kecepatan:
                raise ValueError("Skenario lalu lintas tidak dikenal.")

            solusi, tabel = alg.jalankan_semua(
                df, D, kecepatan[skenario], w=w, kap=kapasitas
            )
            perbandingan = []
            detail = []
            for nama, rute in solusi.items():
                cek = alg.cek_solusi(rute, df, D, kecepatan[skenario], kapasitas)
                jadwal = alg.buat_jadwal(rute, df, D, kecepatan[skenario])
                perbandingan.append({
                    "metode": nama,
                    "jarak": round(float(tabel.loc[nama, "Total jarak (km)"]), 2),
                    "truk": int(tabel.loc[nama, "Jumlah truk"]),
                    "proses": round(float(tabel.loc[nama, "Waktu proses (detik)"]), 3),
                    "utilisasi": round(alg.utilisasi(rute, df, kapasitas), 1),
                    "terlayani": cek["semua_terlayani"],
                    "pelanggaran_kapasitas": cek["pelanggaran_kapasitas"],
                    "pelanggaran_jenis": cek["pelanggaran_jenis"],
                    "pelanggaran_waktu": cek["pelanggaran_waktu"],
                })
                detail.append({
                    "metode": nama,
                    "jumlah_trip": sum(len(x) for x in rute),
                    "jadwal": jadwal.to_dict(orient="records"),
                    "total_jadwal": len(jadwal),
                })

            terbaik = min(perbandingan, key=lambda x: x["jarak"])
            peta_html, peta_asli = buat_peta(solusi[terbaik["metode"]], df, D,
                                             kecepatan[skenario])
            hasil_halaman = {
                "perbandingan": perbandingan,
                "detail": detail,
                "rekomendasi": terbaik["metode"],
                "jarak_asli": jarak_asli,
                "peta_asli": peta_asli,
                "skenario": skenario,
                "kecepatan": kecepatan[skenario],
            }

        return render_template("index.html", stats=stats, kecepatan=kecepatan,
                               nilai=nilai, hasil=hasil_halaman, peta_html=peta_html, error=error)
    except Exception as exc:
        traceback.print_exc()
        error = str(exc)
        return render_template("index.html", stats=None, kecepatan={}, nilai=nilai,
                               hasil=hasil_halaman, peta_html=peta_html, error=error), 500


@app.get("/unduh-jadwal/<metode>")
def unduh_jadwal(metode):
    try:
        df, kecepatan, D, _ = muat_data()
        skenario = request.args.get("skenario", "normal")
        w = alg.BOBOT
        kapasitas = alg.KAPASITAS
        solusi, _ = alg.jalankan_semua(df, D, kecepatan[skenario],
                                       w=w, kap=kapasitas)
        if metode not in solusi:
            return "Metode tidak ditemukan", 404
        jadwal = alg.buat_jadwal(solusi[metode], df, D, kecepatan[skenario])
        path = ROOT / "jadwal_sementara.csv"
        jadwal.to_csv(path, index=False, encoding="utf-8-sig")
        return send_file(path, as_attachment=True, download_name="jadwal_rutekita.csv")
    except Exception as exc:
        return f"Gagal membuat jadwal: {exc}", 400


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
