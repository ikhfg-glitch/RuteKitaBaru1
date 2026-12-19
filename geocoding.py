import os
import re
import numpy as np
import pandas as pd

BATAS = (-7.40, -7.12, 112.55, 112.86)
PUSAT_KOTA = (-7.2575, 112.7521)
KOREKSI_WILAYAH = {'Pabean Cantikan': 'Pabean Cantian'}


def bersihkan_wilayah(teks):
    t = str(teks).replace('Kec.', '').replace('Kel.', '')
    return ' '.join(t.split()).title()


def bersihkan_alamat(teks):
    t = str(teks).strip()
    t = re.sub(r'^jl\.?\s*', 'Jalan ', t, flags=re.IGNORECASE)
    return ' '.join(t.split()).title()


def di_surabaya(lat, lon):
    return BATAS[0] <= lat <= BATAS[1] and BATAS[2] <= lon <= BATAS[3]


def cari_koordinat(alamat, kelurahan, kecamatan, fungsi_geocode):

    percobaan = [
        ('alamat',    alamat + ', ' + kelurahan + ', Surabaya, Jawa Timur, Indonesia'),
        ('alamat',    alamat + ', ' + kecamatan + ', Surabaya, Jawa Timur, Indonesia'),
        ('kelurahan', kelurahan + ', ' + kecamatan + ', Surabaya, Jawa Timur, Indonesia'),
        ('kecamatan', kecamatan + ', Surabaya, Jawa Timur, Indonesia'),
    ]
    for level, pertanyaan in percobaan:
        try:
            lokasi = fungsi_geocode(pertanyaan)
        except Exception:
            lokasi = None
        if lokasi is not None and di_surabaya(lokasi.latitude, lokasi.longitude):
            return lokasi.latitude, lokasi.longitude, level
    return None, None, 'gagal'


def geocode_semua(tps, fungsi_geocode=None):
    if fungsi_geocode is None:
        from geopy.geocoders import Nominatim
        from geopy.extra.rate_limiter import RateLimiter
        geolocator = Nominatim(user_agent="tugas-daa-kelompok5-surabaya")
        fungsi_geocode = RateLimiter(geolocator.geocode, min_delay_seconds=1.1)

    hasil = []
    for k, baris in tps.iterrows():
        lat, lon, level = cari_koordinat(baris['alamat'], baris['kelurahan'],
                                         baris['kecamatan'], fungsi_geocode)
        hasil.append({'id_tps': baris['id_tps'], 'lat': lat, 'lon': lon, 'level': level})
        if (k + 1) % 20 == 0:
            print("sudah", k + 1, "dari", len(tps), "TPS")
    return pd.DataFrame(hasil)


def muat_tps(file_tps, file_cache='tps_geocoded.csv', fungsi_geocode=None):
    tps = pd.read_csv(file_tps, encoding='utf-8-sig')
    tps['kecamatan'] = tps['kecamatan'].apply(bersihkan_wilayah).replace(KOREKSI_WILAYAH)
    tps['kelurahan'] = tps['kelurahan'].apply(bersihkan_wilayah)
    tps['alamat'] = tps['alamat'].apply(bersihkan_alamat)

    if os.path.exists(file_cache):
        koordinat = pd.read_csv(file_cache)
        if 'level' not in koordinat.columns:
            koordinat['level'] = 'manual'   # koordinat dari kita sendiri dianggap akurat
    else:
        koordinat = geocode_semua(tps, fungsi_geocode)
        koordinat.to_csv(file_cache, index=False)

    tps = tps.merge(koordinat[['id_tps', 'lat', 'lon', 'level']], on='id_tps', how='left')
    tps['level'] = tps['level'].fillna('gagal')
    tps['perkiraan'] = ~tps['level'].isin(['alamat', 'manual'])

    ada = tps.dropna(subset=['lat'])
    tengah = ada.groupby('kecamatan')[['lat', 'lon']].median()

    rng = np.random.default_rng(0)
    for i in tps.index:
        if pd.isna(tps.loc[i, 'lat']):
            kec = tps.loc[i, 'kecamatan']
            if kec in tengah.index:
                tps.loc[i, 'lat'] = tengah.loc[kec, 'lat']
                tps.loc[i, 'lon'] = tengah.loc[kec, 'lon']
            else:
                tps.loc[i, 'lat'] = PUSAT_KOTA[0]
                tps.loc[i, 'lon'] = PUSAT_KOTA[1]
        if tps.loc[i, 'perkiraan']:
            tps.loc[i, 'lat'] += rng.uniform(-0.003, 0.003)
            tps.loc[i, 'lon'] += rng.uniform(-0.003, 0.003)

    df = pd.DataFrame({
        'id_tps': tps['id_tps'],
        'nama': tps['nama'],
        'lat': tps['lat'],
        'lon': tps['lon'],
        'volume': tps['vol_diangkut'],
        'armada': tps['klasifikasi_pengangkutan'],
        'level': tps['level']
    }).reset_index(drop=True)
    return df
