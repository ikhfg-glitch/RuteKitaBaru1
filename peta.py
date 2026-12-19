"""Peta rute interaktif: garis mengikuti jalan, sorot per truk dan per trip."""
import json

import folium
from branca.element import MacroElement
from jinja2 import Template

import algoritma as alg
from jalan import geometri_rute

SKRIP = """
{% macro header(this, kwargs) %}
<style>
  .rk-box{background:#fff;border-radius:10px;box-shadow:0 4px 16px rgba(0,0,0,.2);
          padding:10px;font:12px/1.5 Arial,sans-serif;color:#1d2a24;overflow:auto}
  .rk-list{width:170px;max-height:260px}
  .rk-info{width:250px;max-height:240px}
  .rk-item{display:flex;gap:7px;align-items:center;padding:3px 5px;border-radius:6px;cursor:pointer}
  .rk-item:hover,.rk-item.on{background:#e8f0ec}
  .rk-item i{width:18px;height:5px;border-radius:3px;flex:none}
  .rk-info ol{margin:6px 0 0;padding-left:20px}
</style>
{% endmacro %}
{% macro script(this, kwargs) %}
(function () {
  var map = {{ this._parent.get_name() }};
  var truk = {{ this.data }};
  var kunci = null;

  function aman(t) {
    var d = document.createElement('div');
    d.textContent = t;
    return d.innerHTML;
  }
  function kotak(posisi, kelas) {
    var c = L.control({position: posisi}), el = L.DomUtil.create('div', 'rk-box ' + kelas);
    c.onAdd = function () {
      L.DomEvent.disableClickPropagation(el);
      L.DomEvent.disableScrollPropagation(el);
      return el;
    };
    c.addTo(map);
    return el;
  }
  var daftar = kotak('topright', 'rk-list'), info = kotak('bottomleft', 'rk-info');

  function sorot(n, k, depan) {
    truk.forEach(function (t, i) {
      var aktif = n === null || i === n;
      t.trips.forEach(function (tr, j) {
        var utama = aktif && (k === null || n === null || j === k);
        tr.tepi.setStyle({opacity: utama ? 1 : 0, weight: n === null ? 6 : 10});
        tr.garis.setStyle({opacity: utama ? 1 : (aktif ? 0.45 : 0.08), weight: n === null ? 3 : 6});
        if (depan && aktif && n !== null) { tr.tepi.bringToFront(); tr.garis.bringToFront(); }
      });
      t.titik.forEach(function (m) {
        m.setStyle({opacity: aktif ? 1 : 0.15, fillOpacity: aktif ? 1 : 0.15});
        if (depan && aktif && n !== null) m.bringToFront();
      });
      t.baris.classList.toggle('on', i === n);
    });
    tulis(n, k);
  }
  function tulis(n, k) {
    if (n === null) {
      info.innerHTML = '<b>Arahkan mouse ke jalur</b><br>atau ke nama truk. Klik untuk mengunci.';
      return;
    }
    var t = truk[n];
    var html = '<b style="color:' + t.warna + '">Truk ' + t.no + '</b><br>' +
               'Jenis truk: <b>' + aman(t.jenis) + '</b><br>' + t.trips.length + ' trip \\u00b7 ' + t.tps + ' TPS \\u00b7 ' + t.jarak + ' km';
    if (k !== null) {
      var tr = t.trips[k];
      html += '<br><br><b>Trip ' + (k + 1) + '</b>: ' + aman(tr.dari) + ' \\u2192 TPA Benowo' +
              '<br>Muatan ' + tr.muatan + ' / ' + t.kapasitas + '<ol>' +
              tr.stop.map(function (s) { return '<li>' + s.jam + ' ' + aman(s.nama) + '</li>'; }).join('') +
              '</ol>';
    }
    info.innerHTML = html;
  }
  function pasang(layer, n, k) {
    layer.on('mouseover', function () { if (!kunci) sorot(n, k); });
    layer.on('mouseout', function () { if (!kunci) sorot(null, null); });
    layer.on('click', function (e) { L.DomEvent.stopPropagation(e); kunci = [n, k]; tutup(); sorot(n, k, true); });
  }

  // hanya boleh ada satu info melayang, dan hilang saat mouse pergi
  var terbuka = null;
  function tutup() { if (terbuka) { map.closeTooltip(terbuka); terbuka = null; } }
  map.on('tooltipopen', function (e) {
    if (terbuka && terbuka !== e.tooltip) map.closeTooltip(terbuka);
    terbuka = e.tooltip;
  });
  map.getContainer().addEventListener('mouseleave', function () {
    tutup();
    if (!kunci) sorot(null, null);
  });

  truk.forEach(function (t, n) {
    t.titik = [];
    t.trips.forEach(function (tr, k) {
      var gaya = tr.jalan ? null : '6 6';
      tr.tepi = L.polyline(tr.garis_data, {color: '#fff', weight: 6, dashArray: gaya}).addTo(map);
      tr.garis = L.polyline(tr.garis_data, {color: t.warna, weight: 3, dashArray: gaya}).addTo(map);
      tr.garis.bindTooltip('Truk ' + t.no + ' \\u00b7 Trip ' + (k + 1), {sticky: true});
      pasang(tr.garis, n, k);
      pasang(tr.tepi, n, k);
    });
    t.trips.forEach(function (tr, k) {
      tr.stop.forEach(function (s, u) {
        var m = L.circleMarker(s.pos, {radius: 5, color: '#fff', weight: 1.5,
                                       fillColor: t.warna, fillOpacity: 1}).addTo(map);
        m.bindTooltip('<b>' + aman(s.nama) + '</b><br>Truk ' + t.no + ' \\u00b7 Trip ' + (k + 1) +
                      ' \\u00b7 urutan ' + (u + 1) + '<br>Tiba ' + s.jam + '<br>Jenis TPS: ' + aman(s.armada) + ' (truk ' + aman(t.jenis) + ')');
        pasang(m, n, k);
        t.titik.push(m);
      });
    });
    var b = L.DomUtil.create('div', 'rk-item', daftar);
    b.innerHTML = '<i style="background:' + t.warna + '"></i>Truk ' + t.no + ' ' + aman(t.jenis) + ' (' + t.jarak + ' km)';
    b.onmouseenter = function () { if (!kunci) sorot(n, null, true); };
    b.onmouseleave = function () { if (!kunci) sorot(null, null); };
    b.onclick = function () { kunci = [n, null]; tutup(); sorot(n, null, true); };
    t.baris = b;
  });
  var semua = L.DomUtil.create('div', 'rk-item', daftar);
  semua.textContent = 'Tampilkan semua';
  semua.onclick = function () { kunci = null; sorot(null, null); };
  map.on('click', semua.onclick);
  tulis(null, null);
})();
{% endmacro %}
"""


def _warna(i):
    # sudut emas: warna tetap berbeda walau jumlah truk banyak
    return f"hsl({(i * 137.508) % 360:.0f},75%,{38 if i % 2 else 48}%)"


def buat_peta(solusi, df, D, speed):
    """Mengembalikan (html_peta, semua_mengikuti_jalan)."""
    titik = [alg.POOL, alg.TPA] + [(float(a), float(b)) for a, b in zip(df["lat"], df["lon"])]
    jalur = []
    for trips in solusi:
        pos, segmen = alg.PU, []
        for k, trip in enumerate(trips):
            urut = [pos] + [i + 2 for i in trip] + [alg.TP]
            segmen.append([titik[j] for j in urut])
            pos = alg.TP
        segmen.append([titik[alg.TP], titik[alg.PU]])     # pulang ke pool
        jalur.append(segmen)
    garis = iter([g for truk in geometri_rute(jalur) for g in truk])

    data, lengkap = [], True
    for no, trips in enumerate(solusi):
        jarak, _, jadwal = alg.jalankan_truk(trips, D, speed)
        daftar = []
        for k, trip in enumerate(trips, start=1):
            g, jalan = next(garis)
            lengkap &= jalan
            daftar.append({
                "dari": "Pool" if k == 1 else "TPA Benowo",
                "garis_data": g, "jalan": jalan,
                "muatan": round(float(sum(df["volume"].iloc[i] for i in trip)), 1),
                "stop": [{"pos": titik[i + 2], "nama": str(df["nama"].iloc[i]),
                          "jam": alg.jam_str(jam), "armada": str(df["armada"].iloc[i])} for t, i, jam in jadwal if t == k],
            })
        pulang, jalan = next(garis)
        lengkap &= jalan
        daftar[-1]["garis_data"] = daftar[-1]["garis_data"] + pulang
        daftar[-1]["jalan"] &= jalan
        data.append({"no": no + 1, "warna": _warna(no), "jarak": round(float(jarak), 1), "jenis": alg.jenis_truk(trips, df),
                     "kapasitas": alg.KAPASITAS, "tps": sum(len(t) for t in trips), "trips": daftar})

    peta = folium.Map(location=[-7.27, 112.71], zoom_start=12)
    folium.Marker(alg.POOL, tooltip="Pool (start & pulang)",
                  icon=folium.Icon(color="red", icon="home")).add_to(peta)
    folium.Marker(alg.TPA, tooltip="TPA Benowo",
                  icon=folium.Icon(color="green", icon="trash")).add_to(peta)
    lapisan = MacroElement()
    lapisan._template = Template(SKRIP)
    lapisan.data = json.dumps(data).replace("<", "\\u003c")
    lapisan.add_to(peta)
    return peta.get_root().render(), bool(lengkap)
