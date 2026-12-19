"""Jarak dan geometri jalan asli dari OSRM (data OpenStreetMap), disimpan sebagai cache."""
import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
SERVER = os.environ.get("OSRM_URL", "https://router.project-osrm.org")
FILE_MATRIKS = ROOT / "cache_matriks_jalan.npz"
FILE_RUTE = ROOT / "cache_rute_jalan.json"
BLOK = 50            # server publik membatasi 100 koordinat per permintaan tabel
JEDA = 1.1           # server publik: maksimal kira-kira 1 permintaan per detik
_terakhir = 0.0


def _ambil(url):
    global _terakhir
    time.sleep(max(0.0, JEDA - (time.time() - _terakhir)))
    req = urllib.request.Request(url, headers={"User-Agent": "tugas-daa-rutekita"})
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            data = json.load(res)
    finally:
        _terakhir = time.time()
    if data.get("code") != "Ok":
        raise RuntimeError(data.get("message", "OSRM gagal"))
    return data


def _koordinat(titik):
    return ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in titik)


def matriks_jalan(titik, cadangan):
    """Matriks jarak jalan (km). Mengembalikan (D, True), atau (cadangan, False) jika gagal."""
    kunci = hashlib.md5(_koordinat(titik).encode()).hexdigest()
    if FILE_MATRIKS.exists():
        simpan = np.load(FILE_MATRIKS)
        if str(simpan["kunci"]) == kunci:
            return simpan["D"], True
    n = len(titik)
    D = np.array(cadangan, dtype=float)
    blok = [list(range(i, min(i + BLOK, n))) for i in range(0, n, BLOK)]
    try:
        nomor = 0
        for asal in blok:
            for tujuan in blok:
                nomor += 1
                print(f"Mengambil jarak jalan {nomor}/{len(blok) ** 2}...", flush=True)
                idx = asal if asal == tujuan else asal + tujuan
                sumber = ";".join(str(idx.index(i)) for i in asal)
                target = ";".join(str(idx.index(i)) for i in tujuan)
                data = _ambil(f"{SERVER}/table/v1/driving/{_koordinat([titik[i] for i in idx])}"
                              f"?annotations=distance&sources={sumber}&destinations={target}")
                for a, baris in zip(asal, data["distances"]):
                    for b, meter in zip(tujuan, baris):
                        if meter is not None and a != b:
                            D[a, b] = meter / 1000
    except Exception as exc:
        print("Jarak jalan tidak bisa diambil, pakai estimasi:", exc)
        return cadangan, False
    np.savez(FILE_MATRIKS, D=D, kunci=kunci)
    return D, True


def geometri_rute(daftar_truk):
    """Masukan: per truk, daftar segmen (daftar titik) yang saling menyambung.

    Satu permintaan per truk. Hasil: per truk, daftar (garis, True jika mengikuti jalan).
    """
    try:
        cache = json.loads(FILE_RUTE.read_text())
    except (OSError, ValueError):
        cache = {}
    hasil, online = [], True
    for no, segmen in enumerate(daftar_truk, start=1):
        kunci = [_koordinat(s) for s in segmen]
        if online and any(k not in cache for k in kunci):
            print(f"Mengambil jalur truk {no}/{len(daftar_truk)}...", flush=True)
            semua = segmen[0] + [t for s in segmen[1:] for t in s[1:]]
            try:
                data = _ambil(f"{SERVER}/route/v1/driving/{_koordinat(semua)}"
                              "?overview=false&steps=true&geometries=geojson&continue_straight=false")
                kaki = iter(data["routes"][0]["legs"])
                for k, s in zip(kunci, segmen):
                    cache[k] = [[round(lat, 5), round(lon, 5)]
                                for _ in s[1:]
                                for langkah in next(kaki)["steps"]
                                for lon, lat in langkah["geometry"]["coordinates"]]
                FILE_RUTE.write_text(json.dumps(cache))   # simpan tiap truk
            except Exception as exc:
                print("Geometri jalan tidak bisa diambil:", exc)
                online = False      # jangan menunggu berkali-kali kalau sedang offline
        hasil.append([(cache[k], True) if k in cache else ([list(t) for t in s], False)
                      for k, s in zip(kunci, segmen)])
    return hasil
