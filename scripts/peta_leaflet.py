"""Peta bergaya Leaflet: peta dasar laut Esri, data sebagai gambar di atasnya, pengatur di kanan."""
import base64
import io
import json

import numpy as np
from PIL import Image
from plotly.colors import get_colorscale, sample_colorscale, unlabel_rgb, hex_to_rgb

ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/"
UBIN_DASAR = ESRI + "World_Ocean_Base/MapServer/tile/{z}/{y}/{x}"
UBIN_NAMA = ESRI + "World_Ocean_Reference/MapServer/tile/{z}/{y}/{x}"


def tabel_warna(skala):
    """Skala warna plotly (nama atau daftar) -> larik 256 x 3."""
    if isinstance(skala, str):
        terbalik = skala.endswith("_r")
        s = get_colorscale(skala[:-2] if terbalik else skala)
        if terbalik:
            s = [[1 - p, c] for p, c in reversed(s)]
    else:
        s = skala
    s = [[p, "rgb(%d,%d,%d)" % hex_to_rgb(c) if c.startswith("#") else c] for p, c in s]
    warna = sample_colorscale(s, list(np.linspace(0, 1, 256)))
    return np.array([unlabel_rgb(c) for c in warna]).astype(np.uint8)


def gambar(z, lut, vmin, vmax):
    """Larik 2D (lintang naik) -> PNG data-URL; sel kosong (darat/awan) transparan.

    Penghalusan hanya untuk tampilan: interpolasi antar sel yang berisi, tanpa mengisi daerah kosong.
    """
    z = np.asarray(z, dtype=float)[::-1]
    ada = np.isfinite(z)
    skala = max(1, min(8, round(300 / max(z.shape))))
    ukuran = (z.shape[1] * skala, z.shape[0] * skala)

    def besar(a):
        return np.asarray(Image.fromarray(a.astype(np.float32)).resize(ukuran, Image.BILINEAR))

    bobot = besar(ada.astype(float))
    halus = besar(np.where(ada, z, 0.0)) / np.maximum(bobot, 1e-6)
    idx = np.clip((halus - vmin) / max(vmax - vmin, 1e-12) * 63, 0, 63).round().astype(np.uint8)
    idx[bobot < 0.5] = 64                       # indeks 64 = transparan
    img = Image.fromarray(idx, "P")
    palet = lut[np.linspace(0, 255, 64).round().astype(int)]
    img.putpalette(np.vstack([palet, [[0, 0, 0]]]).astype(np.uint8).tobytes())
    buf = io.BytesIO()
    img.save(buf, "PNG", transparency=64)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def garis_kontur(z, lon, lat, ambang):
    """Potongan garis tempat z = ambang (marching squares sederhana). Keluaran [[lat, lon], [lat, lon]]."""
    z = np.asarray(z, dtype=float) - ambang
    seg = []
    for j in range(len(lat) - 1):
        for i in range(len(lon) - 1):
            sudut = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
            v = [z[s] for s in sudut]
            if not np.all(np.isfinite(v)):
                continue
            potong = []
            for k in range(4):
                a, b = v[k], v[(k + 1) % 4]
                if (a < 0) != (b < 0):
                    t = a / (a - b)
                    (j0, i0), (j1, i1) = sudut[k], sudut[(k + 1) % 4]
                    potong.append([round(float(lat[j0] + t * (lat[j1] - lat[j0])), 4),
                                   round(float(lon[i0] + t * (lon[i1] - lon[i0])), 4)])
            seg += [potong[n:n + 2] for n in range(0, len(potong) - 1, 2)]
    return seg


def html_peta(data, tinggi=620):
    return HTML.replace("__DATA__", json.dumps(data)).replace("__TINGGI__", str(tinggi)) \
               .replace("__DASAR__", UBIN_DASAR).replace("__NAMA__", UBIN_NAMA)


HTML = """<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
body{margin:0;font-family:"Source Sans Pro",system-ui,sans-serif;color:#14233a}
.bungkus{display:flex;gap:14px;height:__TINGGI__px;flex-wrap:wrap}
#peta{flex:1 1 420px;height:__TINGGI__px;border:1px solid #dbe4f0;border-radius:10px}
.panel{width:250px;box-sizing:border-box;border:1px solid #dbe4f0;border-radius:10px;padding:14px;font-size:14px;overflow:auto}
.panel select,.panel input[type=range]{width:100%;margin:4px 0 10px}
.panel select{padding:6px;border:1px solid #b9c6da;border-radius:6px}
.panel button{padding:4px 14px;margin-bottom:10px;cursor:pointer}
.panel label.cek{display:block;margin:8px 0}
.kecil{color:#6a7891;font-size:12px}
.legenda{background:#fff;border-radius:8px;padding:8px 10px;font-size:12px;box-shadow:0 1px 5px #0003}
.bar{width:180px;height:10px;margin:4px 0 2px}
.angka{display:flex;justify-content:space-between}
.grat{background:#ffffffcc;font-size:11px;padding:0 3px;white-space:nowrap;color:#4a5a73}
</style></head><body>
<div class="bungkus"><div id="peta"></div>
<div class="panel">
 <div>Lapisan</div><select id="lapisan"></select>
 <div>Rentang</div><select id="mode">
  <option value="bulan">Per bulan</option><option value="timur">Musim timur (Jun–Sep)</option>
  <option value="barat">Musim barat (Des–Feb)</option><option value="semua">Rata-rata 2019–2023</option></select>
 <div id="judulwaktu"></div><input type="range" id="waktu" min="0" value="0">
 <button id="putar">▶</button>
 <div class="kecil" id="satuan"></div>
 <label class="cek"><input type="checkbox" id="cfront" checked> Garis front pasut</label>
 <label class="cek"><input type="checkbox" id="ctitik" checked> Titik analisis & stasiun</label>
 <label class="cek"><input type="checkbox" id="cdata" checked> Lapisan data</label>
 <div class="kecil" id="posisi" style="font-family:monospace;margin-top:10px"></div>
 <div class="kecil" style="margin-top:12px">● titik zona &nbsp; ◆ stasiun pasut<br>Garis front: utuh = rata-rata, putus = purnama, titik = perbani<br>Kotak putus-putus = domain inti</div>
</div></div>
<script>
const D=__DATA__;
const peta=L.map('peta',{minZoom:6,maxZoom:11}).setView([-8.95,114.75],8);
L.tileLayer('__DASAR__',{maxNativeZoom:10,attribution:'Basemap © Esri, GEBCO, NOAA'}).addTo(peta);
L.tileLayer('__NAMA__',{maxNativeZoom:10}).addTo(peta);
L.control.scale({imperial:false}).addTo(peta);
for(let a=-12;a<=-6;a+=0.5){L.polyline([[a,111],[a,118]],{color:'#8899aa',weight:.6,dashArray:'4 4'}).addTo(peta);}
for(let b=112;b<=118;b+=0.5){L.polyline([[-12,b],[-6,b]],{color:'#8899aa',weight:.6,dashArray:'4 4'}).addTo(peta);}
const grat=L.layerGroup().addTo(peta);
function labelGrat(){grat.clearLayers();const s=peta.getBounds();
 const taruh=(ll,t)=>L.marker(ll,{interactive:false,icon:L.divIcon({className:'',html:'<span class="grat">'+t+'</span>',iconSize:[0,0]})}).addTo(grat);
 for(let a=-12;a<=-6;a+=0.5) if(a>s.getSouth()&&a<s.getNorth()) taruh([a,s.getWest()],Math.abs(a)+'° LS');
 const bawah=peta.containerPointToLatLng([0,peta.getSize().y-38]).lat;
 for(let b=112;b<=118;b+=0.5) if(b>s.getWest()&&b<s.getEast()) taruh([bawah,b],b+'° BT');}
peta.on('moveend',labelGrat);labelGrat();
L.rectangle([[-10,114],[-8,115.5]],{color:'#333',weight:1.5,dashArray:'6 4',fill:false,interactive:false}).addTo(peta);
const front=L.layerGroup().addTo(peta);
D.front.forEach(f=>f.seg.forEach(s=>L.polyline(s,{color:'#111',weight:2,dashArray:f.putus}).bindTooltip(f.nama,{sticky:true}).addTo(front)));
const titik=L.layerGroup().addTo(peta);
D.titik.forEach(t=>{const m=t.stasiun
 ? L.marker([t.lat,t.lon],{icon:L.divIcon({className:'',html:'<div style="width:11px;height:11px;background:#f47230;border:2px solid #fff;transform:rotate(45deg)"></div>',iconSize:[15,15]})})
 : L.circleMarker([t.lat,t.lon],{radius:7,color:'#fff',weight:2,fillColor:t.warna,fillOpacity:1});
 m.bindTooltip(t.nama).addTo(titik);});
const legenda=L.control({position:'bottomright'});
legenda.onAdd=()=>L.DomUtil.create('div','legenda');legenda.addTo(peta);
let hamparan=null,jalan=null;
const $=id=>document.getElementById(id);
D.lapisan.forEach((l,i)=>$('lapisan').add(new Option(l.nama,i)));
function gambar(){
 if(!D.lapisan.length){['lapisan','mode','waktu','putar','cdata'].forEach(i=>$(i).disabled=true);$('lapisan').add(new Option('Belum ada data'));legenda.getContainer().style.display='none';return;}
 const l=D.lapisan[$('lapisan').value], adaWaktu=l.bulan.length>0, musiman=!adaWaktu&&!!l.rata;
 [...$('mode').options].forEach(o=>o.disabled=musiman&&!(o.value in l.rata));
 if(musiman&&!($('mode').value in l.rata))$('mode').value='timur';
 $('mode').disabled=!adaWaktu&&!musiman;
 const bulanan=adaWaktu&&$('mode').value==='bulan';
 if(!bulanan&&jalan)henti();
 $('waktu').disabled=$('putar').disabled=!bulanan;
 if(adaWaktu)$('waktu').max=l.bulan.length-1;
 const i=+$('waktu').value;
 const url=musiman?l.rata[$('mode').value]:!adaWaktu?l.tetap:bulanan?l.gambar[i]:l.rata[$('mode').value];
 $('judulwaktu').textContent=bulanan?'Waktu '+l.bulan[i]+((l.kosong||[]).includes(i)?' · tidak ada data bulan ini':''):musiman?'Data hanya tersedia sebagai rata-rata musim':adaWaktu?'':'Tidak berubah terhadap waktu';
 if(hamparan)peta.removeLayer(hamparan);
 hamparan=$('cdata').checked?L.imageOverlay(url,l.batas,{opacity:.8}).addTo(peta):null;
 $('satuan').textContent=l.satuan;
 const k=legenda.getContainer();
 k.innerHTML='<b>'+l.nama+'</b><div class="kecil">'+l.satuan+'</div><div class="bar" style="background:linear-gradient(90deg,'+l.warna.join(',')+')"></div><div class="angka"><span>'+l.vmin+'</span><span>'+l.vtengah+'</span><span>'+l.vmax+'</span></div>';
}
function henti(){clearInterval(jalan);jalan=null;$('putar').textContent='▶';}
$('putar').onclick=()=>{if(jalan)return henti();$('putar').textContent='❚❚';
 jalan=setInterval(()=>{$('waktu').value=(+$('waktu').value+1)%(+$('waktu').max+1);gambar();},450);};
['lapisan','mode'].forEach(id=>$(id).onchange=()=>{henti();gambar();});
$('waktu').oninput=gambar;$('cdata').onchange=gambar;
$('cfront').onchange=e=>e.target.checked?front.addTo(peta):peta.removeLayer(front);
$('ctitik').onchange=e=>e.target.checked?titik.addTo(peta):peta.removeLayer(titik);
peta.on('mousemove',e=>$('posisi').textContent=e.latlng.lng.toFixed(2)+'° BT, '+Math.abs(e.latlng.lat).toFixed(2)+'° LS');
gambar();
</script></body></html>"""
