import math
import random
import copy
import time
import numpy as np
import pandas as pd

JAM_MULAI = 7 * 60       
JAM_SELESAI = 15 * 60    
WAKTU_LAYANI = 10        
WAKTU_BONGKAR = 20       
FAKTOR_JALAN = 1.3       
KAPASITAS = 60           

POOL = (-7.2575, 112.7521)   
TPA = (-7.2330, 112.6330)    
BOBOT = (0.5, 0.3, 0.2)      

PU = 0   
TP = 1   


def muat_kecepatan(file_lalin):
    lalin = pd.read_csv(file_lalin, encoding='utf-8-sig')
    v = lalin['kecepatan_rata_rata']
    return {
        'lancar': round(float(v.max()), 1),
        'normal': round(float(v.mean()), 1),
        'padat': round(float(v.min()), 1)
    }


def haversine(lat1, lon1, lat2, lon2):
    R = 6371  
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def buat_matriks(df):
    titik = [POOL, TPA] + list(zip(df['lat'], df['lon']))
    n = len(titik)
    D = np.zeros((n, n))
    for a in range(n):
        for b in range(n):
            if a != b:
                D[a, b] = haversine(titik[a][0], titik[a][1], titik[b][0], titik[b][1]) * FAKTOR_JALAN
    return D


def menit(D, a, b, speed):
    return D[a, b] / speed * 60


def jam_str(m):
    return str(int(m // 60)).zfill(2) + ":" + str(int(m % 60)).zfill(2)

def hitung_skor(pos, i, q, D, w, qmax, dmax):
    w1, w2, w3 = w
    s1 = D[pos, i + 2] / dmax          
    s2 = 1 - q[i] / qmax               
    s3 = 1 - D[i + 2, TP] / dmax       
    return w1 * s1 + w2 * s2 + w3 * s3


def jenis_truk(trips, df):
    """Jenis truk = jenis TPS yang dilayaninya (selalu seragam)."""
    for trip in trips:
        for i in trip:
            return str(df['armada'].iloc[i])
    return '-'


def greedy(df, D, speed, w=BOBOT, kap=KAPASITAS, log=None):
    solusi = []
    for jenis in sorted(df['armada'].astype(str).unique()):
        idx = set(i for i in range(len(df)) if str(df['armada'].iloc[i]) == jenis)
        solusi += _greedy_satu_jenis(df, D, speed, w, kap, log, idx, len(solusi))
    return solusi


def _greedy_satu_jenis(df, D, speed, w, kap, log, belum, offset):
    q = df['volume'].values
    qmax = q.max()
    dmax = D.max()
    solusi = []

    while len(belum) > 0:
        waktu = JAM_MULAI
        pos = PU
        muatan = 0
        trip = []
        trips = []
        langkah = 0

        while True:
            kandidat = []
            for i in belum:
                if muatan + q[i] > kap:
                    continue
                selesai = (waktu + menit(D, pos, i + 2, speed) + WAKTU_LAYANI
                           + menit(D, i + 2, TP, speed) + WAKTU_BONGKAR
                           + menit(D, TP, PU, speed))
                if selesai > JAM_SELESAI:
                    continue
                kandidat.append(i)

            if kandidat:
                pilih = min(kandidat, key=lambda i: hitung_skor(pos, i, q, D, w, qmax, dmax))
                if log is not None:
                    langkah += 1
                    log.append({'truk': offset + len(solusi) + 1, 'langkah': langkah, 'tps': pilih,
                                'skor': round(hitung_skor(pos, pilih, q, D, w, qmax, dmax), 4)})
                waktu += menit(D, pos, pilih + 2, speed) + WAKTU_LAYANI
                muatan += q[pilih]
                trip.append(pilih)
                belum.remove(pilih)
                pos = pilih + 2
            elif len(trip) > 0:
                waktu += menit(D, pos, TP, speed) + WAKTU_BONGKAR
                trips.append(trip)
                trip = []
                muatan = 0
                pos = TP
            else:
                break  

        if len(trips) == 0:
            raise ValueError("Ada TPS yang tidak bisa dilayani (cek kapasitas / jam kerja)")
        solusi.append(trips)

    return solusi


def jalankan_truk(trips, D, speed):
    waktu = JAM_MULAI
    pos = PU
    jarak = 0
    jadwal = []  
    for k, trip in enumerate(trips, start=1):
        for i in trip:
            jarak += D[pos, i + 2]
            waktu += menit(D, pos, i + 2, speed)
            jadwal.append((k, i, waktu))
            waktu += WAKTU_LAYANI
            pos = i + 2
        jarak += D[pos, TP]
        waktu += menit(D, pos, TP, speed) + WAKTU_BONGKAR
        pos = TP
    if trips:
        jarak += D[pos, PU]
        waktu += menit(D, pos, PU, speed)
    return jarak, waktu, jadwal


def total_jarak(solusi, D, speed):
    return sum(jalankan_truk(trips, D, speed)[0] for trips in solusi)


def simulated_annealing(solusi, df, D, speed, kap=KAPASITAS, iterasi=100000,
                        suhu=2.0, suhu_akhir=0.01, seed=1):
    random.seed(seed)
    q = df['volume'].values
    jenis = df['armada'].astype(str).values
    alpha = (suhu_akhir / suhu) ** (1 / iterasi)   # laju penurunan suhu

    sol = copy.deepcopy(solusi)
    jarak_now = total_jarak(sol, D, speed)
    terbaik = copy.deepcopy(sol)
    jarak_terbaik = jarak_now

    for it in range(iterasi):
        suhu *= alpha

        v1 = random.randrange(len(sol))
        v2 = random.randrange(len(sol))
        if len(sol[v1]) == 0 or len(sol[v2]) == 0:
            continue
        t1 = random.randrange(len(sol[v1]))
        t2 = random.randrange(len(sol[v2]))
        p1 = random.randrange(len(sol[v1][t1]))

        A = copy.deepcopy(sol[v1])
        B = A if v1 == v2 else copy.deepcopy(sol[v2])
        tps = A[t1].pop(p1)
        if v1 != v2 and jenis[tps] != jenis[sol[v2][0][0]]:
            continue   # jenis TPS harus sama dengan jenis truk tujuan
        B[t2].insert(random.randint(0, len(B[t2])), tps)

        if sum(q[i] for i in B[t2]) > kap:
            continue

        A = [t for t in A if len(t) > 0]
        B = A if v1 == v2 else [t for t in B if len(t) > 0]

        jarak_A, waktu_A, _ = jalankan_truk(A, D, speed)
        if waktu_A > JAM_SELESAI:
            continue
        if v1 == v2:
            baru = jarak_A
            lama = jalankan_truk(sol[v1], D, speed)[0]
        else:
            jarak_B, waktu_B, _ = jalankan_truk(B, D, speed)
            if waktu_B > JAM_SELESAI:
                continue
            baru = jarak_A + jarak_B
            lama = jalankan_truk(sol[v1], D, speed)[0] + jalankan_truk(sol[v2], D, speed)[0]

        delta = baru - lama
        if delta < 0 or random.random() < math.exp(-delta / suhu):
            sol[v1] = A
            sol[v2] = B
            jarak_now += delta
            if jarak_now < jarak_terbaik - 1e-9:
                jarak_terbaik = jarak_now
                terbaik = copy.deepcopy(sol)

    return [v for v in terbaik if len(v) > 0]

def cek_solusi(solusi, df, D, speed, kap=KAPASITAS):
    q = df['volume'].values
    terlayani = [i for trips in solusi for trip in trips for i in trip]
    return {
        'semua_terlayani': sorted(terlayani) == list(range(len(df))),
        'pelanggaran_kapasitas': int(sum(sum(q[i] for i in trip) > kap
                                         for trips in solusi for trip in trips)),
        'pelanggaran_jenis': int(sum(len({str(df['armada'].iloc[i]) for t in trips for i in t}) > 1
                                     for trips in solusi)),
        'pelanggaran_waktu': int(sum(jalankan_truk(trips, D, speed)[1] > JAM_SELESAI + 1e-6
                                     for trips in solusi))
    }


def buat_jadwal(solusi, df, D, speed):
    baris = []
    for no, trips in enumerate(solusi):
        _, _, jadwal = jalankan_truk(trips, D, speed)
        berjalan = {}   # muatan yang sudah terkumpul di tiap trip
        for (trip_ke, i, jam) in jadwal:
            berjalan[trip_ke] = berjalan.get(trip_ke, 0) + float(df['volume'].iloc[i])
            baris.append({
                'truk': no + 1,
                'trip': trip_ke,
                'jenis_truk': jenis_truk(trips, df),
                'id_tps': df['id_tps'].iloc[i],
                'tps': df['nama'].iloc[i],
                'jam_tiba': jam_str(jam),
                'volume': df['volume'].iloc[i],
                'muatan_trip': round(berjalan[trip_ke], 1)
            })
    return pd.DataFrame(baris)


def utilisasi(solusi, df, kap=KAPASITAS):
    q = df['volume'].values
    persen = [sum(q[i] for i in trip) / kap * 100
              for trips in solusi for trip in trips]
    return float(np.mean(persen))


def jalankan_semua(df, D, speed, w=BOBOT, kap=KAPASITAS, iterasi=100000):
    hasil = {}

    t0 = time.time()
    hasil['Nearest Neighbor'] = greedy(df, D, speed, w=(1, 0, 0), kap=kap)
    waktu_nn = time.time() - t0

    t0 = time.time()
    sol_g = greedy(df, D, speed, w=w, kap=kap)
    waktu_g = time.time() - t0
    hasil['Greedy Skor'] = sol_g

    t0 = time.time()
    hasil['Simulated Annealing'] = simulated_annealing(hasil['Nearest Neighbor'], df, D, speed,
                                                       kap=kap, iterasi=iterasi)
    waktu_sa = time.time() - t0

    waktu = {'Nearest Neighbor': waktu_nn, 'Greedy Skor': waktu_g,
             'Simulated Annealing': waktu_sa}
    tabel = pd.DataFrame({
        'Total jarak (km)': {m: total_jarak(s, D, speed) for m, s in hasil.items()},
        'Jumlah truk': {m: len(s) for m, s in hasil.items()},
        'Waktu proses (detik)': waktu
    }).round(2)
    return hasil, tabel
