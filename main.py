import re
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta

import certifi
import requests
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

Window.clearcolor = (0.059, 0.090, 0.165, 1)  # #0f172a

TR_TZ = timezone(timedelta(hours=3))
HEDEF_ADET = 5
CACHE_SURE = 180

MARKET_BILGI = {
    "dnb": {"ad": "Beraberlikte İade", "kisa": "Berab. İade", "renk": (0.133, 0.773, 0.369, 1)},
    "btts": {"ad": "İki Takım da Gol Atar", "kisa": "KG Var/Yok", "renk": (0.961, 0.620, 0.043, 1)},
    "oddeven": {"ad": "Tek / Çift", "kisa": "Tek / Çift", "renk": (0.659, 0.333, 0.969, 1)},
}

HDRS = {
    "X-Betr-Brand": "youwin",
    "X-Betr-Language": "tr",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Sec-Ch-Ua": '"Chromium";v="120", "Not:A-Brand";v="99", "Google Chrome";v="120"',
    "Sec-Ch-Ua-Mobile": "?1",
    "Sec-Ch-Ua-Platform": '"Android"',
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
    "User-Agent": "Mozilla/5.0 (Linux; Android 13; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
}




import json as _json
import urllib.parse as _up

class _NativeYanit:
    def __init__(self, status_code, text):
        self.status_code = status_code
        self.text = text or ""

    def json(self):
        return _json.loads(self.text)

_WV_DURUM = {"webview": None, "hazir_url": "", "kilit": threading.Lock()}

def _wv_baslat(hedef_base):
    from jnius import autoclass
    from android.runnable import run_on_ui_thread

    PythonActivity = autoclass("org.kivy.android.PythonActivity")
    WebView = autoclass("android.webkit.WebView")
    WebViewClient = autoclass("android.webkit.WebViewClient")
    CookieManager = autoclass("android.webkit.CookieManager")
    View = autoclass("android.view.View")
    LayoutParams = autoclass("android.view.ViewGroup$LayoutParams")

    event = threading.Event()
    hata = {"msg": ""}

    @run_on_ui_thread
    def _kur():
        try:
            act = PythonActivity.mActivity
            wv = _WV_DURUM["webview"]
            if wv is None:
                wv = WebView(act)
                s = wv.getSettings()
                s.setJavaScriptEnabled(True)
                s.setDomStorageEnabled(True)
                s.setDatabaseEnabled(True)
                s.setUserAgentString(HDRS["User-Agent"])
                CookieManager.getInstance().setAcceptCookie(True)
                CookieManager.getInstance().setAcceptThirdPartyCookies(wv, True)
                wv.setWebViewClient(WebViewClient())
                wv.setVisibility(View.GONE)
                act.addContentView(wv, LayoutParams(1, 1))
                _WV_DURUM["webview"] = wv
            if _WV_DURUM["hazir_url"] != hedef_base:
                wv.loadUrl(hedef_base + "/tr/sportsbook/football")
                _WV_DURUM["hazir_url"] = hedef_base
            event.set()
        except Exception as e:
            hata["msg"] = f"WV_INIT:{type(e).__name__}:{e}"
            event.set()

    _kur()
    event.wait(10)
    if hata["msg"]:
        raise RuntimeError(hata["msg"])

def _wv_js_ve_baslik(js, bekle_sn=0.25):
    from android.runnable import run_on_ui_thread
    ev = threading.Event()
    sonuc = {"t": ""}

    @run_on_ui_thread
    def _calistir():
        try:
            wv = _WV_DURUM["webview"]
            if js:
                wv.evaluateJavascript(js, None)
        finally:
            ev.set()

    @run_on_ui_thread
    def _oku():
        try:
            wv = _WV_DURUM["webview"]
            t = wv.getTitle()
            sonuc["t"] = "" if t is None else str(t)
        finally:
            ev.set()

    _calistir()
    ev.wait(3)
    if bekle_sn > 0:
        time.sleep(bekle_sn)
    ev.clear()
    _oku()
    ev.wait(3)
    return sonuc["t"]

def _android_webview_get(url, headers=None, timeout=15):
    p = _up.urlparse(url)
    base = f"{p.scheme}://{p.netloc}"

    with _WV_DURUM["kilit"]:
        yeni_mi = _WV_DURUM["hazir_url"] != base
        _wv_baslat(base)
        if yeni_mi:
            time.sleep(4.5)

        url_js = _json.dumps(url)
        hdrs_js = _json.dumps({
            "X-Betr-Brand": "youwin",
            "X-Betr-Language": "tr",
            "Accept": "application/json, text/plain, */*",
        })
        baslat_js = f"""
        (function() {{
            window.__py_str = null;
            window.__py_status = 0;
            document.title = 'PYWAIT';
            fetch({url_js}, {{ credentials: 'include', headers: {hdrs_js} }})
              .then(function(r) {{
                  window.__py_status = r.status;
                  return r.text().then(function(t) {{
                      window.__py_str = t || '';
                      document.title = 'PYRDY:' + r.status + ':' + window.__py_str.length;
                  }});
              }})
              .catch(function(e) {{
                  window.__py_str = String(e);
                  window.__py_status = -1;
                  document.title = 'PYRDY:-1:' + window.__py_str.length;
              }});
        }})()
        """
        _wv_js_ve_baslik(baslat_js, bekle_sn=0.05)

        bitis = time.time() + timeout
        durum_kodu = 0
        toplam_uz = 0
        while time.time() < bitis:
            t = _wv_js_ve_baslik("", bekle_sn=0.35)
            if t.startswith("PYRDY:"):
                parcalar = t.split(":")
                if len(parcalar) >= 3:
                    durum_kodu = int(parcalar[1])
                    toplam_uz = int(parcalar[2])
                    break

        if durum_kodu == 0:
            return _NativeYanit(504, "WV_TIMEOUT")

        if toplam_uz == 0:
            return _NativeYanit(durum_kodu, "")

        parca_boy = 16000
        birlesen = []
        idx = 0
        while idx < toplam_uz:
            imza = f"PYP:{idx}:"
            js_p = f"document.title = '{imza}' + window.__py_str.slice({idx}, {idx + parca_boy});"
            t = _wv_js_ve_baslik(js_p, bekle_sn=0.08)
            for _ in range(8):
                if t.startswith(imza):
                    break
                t = _wv_js_ve_baslik("", bekle_sn=0.1)
            if not t.startswith(imza):
                return _NativeYanit(502, f"WV_CHUNK_ERR:{idx}")
            birlesen.append(t[len(imza):])
            idx += parca_boy

        return _NativeYanit(durum_kodu, "".join(birlesen))

def akilli_get(session, url, headers=None, timeout=12):
    try:
        from kivy.utils import platform
        if platform == "android":
            return _android_webview_get(url, headers=headers, timeout=max(timeout, 15))
    except Exception as e:
        return _NativeYanit(500, f"WV_EXC:{type(e).__name__}:{e}")
    try:
        return session.get(url, headers=headers, timeout=timeout)
    except requests.exceptions.SSLError:
        session.verify = False
        return session.get(url, headers=headers, timeout=timeout)

ORTAK_ONBELLEK = {"ts": 0, "no": "", "lig": 0, "adaylar": [], "detay": {}}


def devalue_coz(data_list):
    if not isinstance(data_list, list) or not data_list:
        return {}
    n = len(data_list)
    sonuclar = [None] * n
    durum = [0] * n
    yigin = [0]
    while yigin:
        idx = yigin[-1]
        if not isinstance(idx, int) or idx < 0 or idx >= n or durum[idx] == 2:
            yigin.pop()
            continue
        val = data_list[idx]
        if durum[idx] == 0:
            durum[idx] = 1
            if isinstance(val, dict):
                sonuclar[idx] = {}
                for v in val.values():
                    if isinstance(v, int) and 0 <= v < n and durum[v] == 0:
                        yigin.append(v)
            elif isinstance(val, list):
                sonuclar[idx] = []
                for v in val:
                    if isinstance(v, int) and 0 <= v < n and durum[v] == 0:
                        yigin.append(v)
            else:
                sonuclar[idx] = val
                durum[idx] = 2
                yigin.pop()
        else:
            if isinstance(val, dict):
                d = sonuclar[idx]
                for k, v in val.items():
                    d[k] = sonuclar[v] if (isinstance(v, int) and 0 <= v < n) else v
            elif isinstance(val, list):
                lst = sonuclar[idx]
                for v in val:
                    lst.append(sonuclar[v] if (isinstance(v, int) and 0 <= v < n) else v)
            durum[idx] = 2
            yigin.pop()
    return sonuclar[0]


def iteratif_topla(kok, kosul_fn):
    sonuc = []
    yigin = [kok]
    gorulen = set()
    while yigin:
        cur = yigin.pop()
        if isinstance(cur, dict):
            oid = id(cur)
            if oid in gorulen:
                continue
            gorulen.add(oid)
            if kosul_fn(cur):
                sonuc.append(cur)
            yigin.extend(cur.values())
        elif isinstance(cur, list):
            oid = id(cur)
            if oid in gorulen:
                continue
            gorulen.add(oid)
            yigin.extend(cur)
    return sonuc


def turnuva_bul(metin):
    return {f"sr:tournament:{m}" for m in re.findall(r"sr(?::|%3A)tournament(?::|%3A)(\d+)", metin or "", flags=re.I)}


def market_kontrol(market_listesi, ev, dep, market_turu, min_oran):
    hedef_tip = {
        "dnb": "FOOTBALL_DRAW_NO_BET",
        "btts": "FOOTBALL_BOTH_TEAMS_TO_SCORE",
        "oddeven": "FOOTBALL_EVEN_ODD_GOALS",
    }.get(market_turu)
    tum_taraflar = {}
    for m in market_listesi or []:
        if not isinstance(m, dict):
            continue
        m_tip = str(m.get("type", "")).upper()
        sec = str(m.get("section", "")).lower()
        if m_tip != hedef_tip or (sec and sec != "match"):
            continue
        for out in m.get("outcomes") or []:
            st = str(out.get("status") or "").lower()
            if st and st != "active":
                continue
            try:
                oran = float(out.get("odds") or 0)
            except (ValueError, TypeError):
                oran = 0
            if oran <= 1.0:
                continue
            val = str(out.get("value") or "").upper()
            if market_turu == "dnb":
                if val in ("1", "HOME"):
                    anahtar = ("Ev Sahibi", ev)
                elif val in ("2", "AWAY"):
                    anahtar = ("Deplasman", dep)
                else:
                    continue
            elif market_turu == "btts":
                if val == "YES":
                    anahtar = ("Seçenek", "KG Var (Evet)")
                elif val == "NO":
                    anahtar = ("Seçenek", "KG Yok (Hayır)")
                else:
                    continue
            elif market_turu == "oddeven":
                if val == "ODD":
                    anahtar = ("Toplam Gol", "Tek")
                elif val == "EVEN":
                    anahtar = ("Toplam Gol", "Çift")
                else:
                    continue
            tum_taraflar[anahtar] = oran

    if len(tum_taraflar) != 2 or not all(oran >= min_oran for oran in tum_taraflar.values()):
        return []

    if market_turu == "dnb":
        sirali = sorted(tum_taraflar.items(), key=lambda x: 0 if x[0][0] == "Ev Sahibi" else 1)
    elif market_turu == "btts":
        sirali = sorted(tum_taraflar.items(), key=lambda x: 0 if "Var" in x[0][1] else 1)
    else:
        sirali = sorted(tum_taraflar.items(), key=lambda x: 0 if x[0][1] == "Tek" else 1)
    return [{"taraf": k[0], "takim": k[1], "oran": v} for k, v in sirali]


def mac_detay_cek(session, base, mid):
    if mid in ORTAK_ONBELLEK["detay"]:
        return ORTAK_ONBELLEK["detay"][mid]
    for deneme in range(4):
        try:
            r2 = akilli_get(session, f"{base}/tr/sportsbook/fixture/{mid}/__data.json", headers=HDRS, timeout=12)
            if r2.status_code == 200:
                ham = r2.json()
                veriler = [devalue_coz(n["data"]) for n in ham.get("nodes", []) if n and n.get("type") == "data"]
                sonuc = iteratif_topla(veriler, lambda d: "outcomes" in d and ("market" in d or "type" in d or "name" in d))
                ORTAK_ONBELLEK["detay"][mid] = sonuc
                return sonuc
            if r2.status_code == 429:
                time.sleep(0.5 * (deneme + 1))
                continue
        except Exception:
            time.sleep(0.4 * (deneme + 1))
    return []


class YuvarlakKutu(BoxLayout):
    def __init__(self, bg=(0.118, 0.161, 0.231, 1), radius=dp(12), **kwargs):
        super().__init__(**kwargs)
        self._bg = bg
        self._radius = radius
        with self.canvas.before:
            self._color = Color(*bg)
            self._rect = RoundedRectangle(radius=[radius])
        self.bind(pos=self._guncelle, size=self._guncelle)

    def _guncelle(self, *_):
        self._rect.pos = self.pos
        self._rect.size = self.size


class BahisApp(App):
    def build(self):
        self.aktif_market = "dnb"
        self.sekme_onbellek = {"dnb": None, "btts": None, "oddeven": None}
        self.tarama_no = 0

        ana = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))

        # Üst başlık + Yenile
        ust = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        self.baslik = Label(
            text="Berab. İade (>=1.49)",
            font_size="17sp",
            bold=True,
            color=(0.220, 0.741, 0.973, 1),
            halign="left",
            valign="middle",
        )
        self.baslik.bind(size=lambda w, s: setattr(w, "text_size", s))
        btn_yenile = Button(
            text="Yenile",
            size_hint_x=None,
            width=dp(86),
            bold=True,
            background_normal="",
            background_color=(0.145, 0.388, 0.922, 1),
            color=(1, 1, 1, 1),
        )
        btn_yenile.bind(on_release=lambda *_: self.tara(zorla=True))
        ust.add_widget(self.baslik)
        ust.add_widget(btn_yenile)
        ana.add_widget(ust)

        # Sekmeler
        sekme_satir = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        self.sekme_btn = {}
        for key in ("dnb", "btts", "oddeven"):
            b = Button(
                text=MARKET_BILGI[key]["kisa"],
                bold=True,
                font_size="13sp",
                background_normal="",
                background_color=(0.145, 0.388, 0.922, 1) if key == "dnb" else (0.118, 0.161, 0.231, 1),
                color=(1, 1, 1, 1),
            )
            b.bind(on_release=lambda _, m=key: self.sekme_sec(m))
            self.sekme_btn[key] = b
            sekme_satir.add_widget(b)
        ana.add_widget(sekme_satir)

        # Site No + Min Oran + Uygula
        ayar = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        self.inp_no = TextInput(
            text="9488",
            multiline=False,
            background_normal="",
            background_color=(0.118, 0.161, 0.231, 1),
            foreground_color=(1, 1, 1, 1),
            padding=[dp(10), dp(10)],
        )
        self.inp_oran = TextInput(
            text="1.49",
            multiline=False,
            size_hint_x=None,
            width=dp(76),
            background_normal="",
            background_color=(0.118, 0.161, 0.231, 1),
            foreground_color=(0.290, 0.871, 0.502, 1),
            padding=[dp(10), dp(10)],
        )
        btn_uygula = Button(
            text="Uygula",
            size_hint_x=None,
            width=dp(84),
            bold=True,
            background_normal="",
            background_color=(0.220, 0.741, 0.973, 1),
            color=(0.059, 0.090, 0.165, 1),
        )
        btn_uygula.bind(on_release=lambda *_: self.tara(zorla=False))
        ayar.add_widget(self.inp_no)
        ayar.add_widget(self.inp_oran)
        ayar.add_widget(btn_uygula)
        ana.add_widget(ayar)

        # Durum satırı
        self.durum = Label(
            text="Hazır. Taramak için Yenile veya Uygula'ya basın.",
            size_hint_y=None,
            height=dp(26),
            font_size="12sp",
            color=(0.580, 0.639, 0.722, 1),
            halign="left",
            valign="middle",
        )
        self.durum.bind(size=lambda w, s: setattr(w, "text_size", s))
        ana.add_widget(self.durum)

        # Kaydırılabilir liste
        scroll = ScrollView()
        self.liste = BoxLayout(orientation="vertical", spacing=dp(10), size_hint_y=None)
        self.liste.bind(minimum_height=self.liste.setter("height"))
        scroll.add_widget(self.liste)
        ana.add_widget(scroll)

        return ana

    def _oran_al(self):
        try:
            return float(self.inp_oran.text.strip().replace(",", "."))
        except Exception:
            return 1.49

    def sekme_sec(self, market):
        self.aktif_market = market
        for k, b in self.sekme_btn.items():
            b.background_color = (0.145, 0.388, 0.922, 1) if k == market else (0.118, 0.161, 0.231, 1)

        veri = self.sekme_onbellek.get(market)
        if veri:
            self.baslik.text = veri["baslik"]
            self.durum.text = veri["durum"]
            self._kartlari_ciz(veri["sonuclar"], veri["market_ad"], veri["renk"], veri["oran"])
        else:
            oran = self._oran_al()
            self.baslik.text = f"{MARKET_BILGI[market]['kisa']} (>={oran:.2f})"
            self.durum.text = "Hazır. Taramak için Yenile veya Uygula'ya basın."
            self.liste.clear_widgets()

    def _kartlari_ciz(self, sonuclar, market_ad, renk, oran):
        self.liste.clear_widgets()
        if not sonuclar:
            kutu = YuvarlakKutu(size_hint_y=None, height=dp(58), padding=dp(12))
            kutu.add_widget(Label(text=f"{market_ad} için >= {oran:.2f} maç bulunamadı.", color=(0.58, 0.64, 0.72, 1)))
            self.liste.add_widget(kutu)
            return

        for i, b in enumerate(sonuclar, 1):
            yukseklik = dp(64 + len(b["secimler"]) * 54)
            kart = YuvarlakKutu(orientation="vertical", size_hint_y=None, height=yukseklik, padding=dp(12), spacing=dp(6))

            ust = BoxLayout(size_hint_y=None, height=dp(20))
            lbl_sol = Label(text=f"YAKLAŞAN MAÇ #{i}", font_size="11sp", color=(0.58, 0.64, 0.72, 1), halign="left")
            lbl_sol.bind(size=lambda w, s: setattr(w, "text_size", s))
            lbl_sag = Label(text=f"{b['tarih']} | {b['saat']}", font_size="11sp", bold=True, color=(0.22, 0.74, 0.97, 1), halign="right")
            lbl_sag.bind(size=lambda w, s: setattr(w, "text_size", s))
            ust.add_widget(lbl_sol)
            ust.add_widget(lbl_sag)
            kart.add_widget(ust)

            lbl_mac = Label(text=b["mac"], size_hint_y=None, height=dp(24), font_size="15sp", bold=True, color=(0.95, 0.96, 0.98, 1), halign="left")
            lbl_mac.bind(size=lambda w, s: setattr(w, "text_size", s))
            kart.add_widget(lbl_mac)

            for s in b["secimler"]:
                satir = YuvarlakKutu(bg=(0.067, 0.094, 0.153, 1), radius=dp(8), size_hint_y=None, height=dp(48), padding=[dp(10), dp(6)])
                sol = BoxLayout(orientation="vertical")
                e1 = Label(text=f"{market_ad} • {s['taraf']}", font_size="11sp", color=(0.58, 0.64, 0.72, 1), halign="left")
                e1.bind(size=lambda w, sz: setattr(w, "text_size", sz))
                e2 = Label(text=s["takim"], font_size="13sp", bold=True, color=(1, 1, 1, 1), halign="left")
                e2.bind(size=lambda w, sz: setattr(w, "text_size", sz))
                sol.add_widget(e1)
                sol.add_widget(e2)
                lbl_oran = Label(text=f"{float(s['oran']):.2f}", size_hint_x=None, width=dp(64), font_size="17sp", bold=True, color=(0.29, 0.87, 0.50, 1), halign="right")
                lbl_oran.bind(size=lambda w, sz: setattr(w, "text_size", sz))
                satir.add_widget(sol)
                satir.add_widget(lbl_oran)
                kart.add_widget(satir)

            self.liste.add_widget(kart)

    def tara(self, zorla=False):
        self.tarama_no += 1
        aktif_no = self.tarama_no
        market = self.aktif_market
        no = self.inp_no.text.strip() or "9488"
        min_oran = self._oran_al()
        baslik = f"{MARKET_BILGI[market]['kisa']} (>={min_oran:.2f})"

        self.baslik.text = baslik
        self.durum.text = f"hepsibahis{no}.com • Tarama başlatılıyor..."
        self.liste.clear_widgets()

        threading.Thread(target=self._arka_plan, args=(aktif_no, market, no, min_oran, baslik, zorla), daemon=True).start()

    def _durum_yaz(self, aktif_no, market, metin):
        if aktif_no == self.tarama_no and self.aktif_market == market:
            Clock.schedule_once(lambda *_: setattr(self.durum, "text", metin))

    def _arka_plan(self, aktif_no, market, no, min_oran, baslik, zorla):
        try:
            base = f"https://www.hepsibahis{no}.com"
            su_an = datetime.now(TR_TZ)
            session = requests.Session()
            session.headers.update(HDRS)
            session.headers.update({"Referer": f"{base}/tr/sportsbook/football", "Origin": base})
            session.verify = certifi.where()

            simdi_ts = time.time()
            if not zorla and ORTAK_ONBELLEK["no"] == no and ORTAK_ONBELLEK["adaylar"] and (simdi_ts - ORTAK_ONBELLEK["ts"] < CACHE_SURE):
                adaylar = list(ORTAK_ONBELLEK["adaylar"])
                lig_sayisi = ORTAK_ONBELLEK["lig"]
                self._durum_yaz(aktif_no, market, f"hepsibahis{no}.com • Önbellekten {lig_sayisi} lig / {len(adaylar)} maç")
            else:
                tum_turnuvalar = set()
                adaylar = []
                gorulen_mac = set()

                def aday_ekle(m):
                    mid = str(m.get("id") or "")
                    comps = m.get("competitors") or []
                    if not mid or len(comps) < 2:
                        return
                    ev = comps[0].get("name", "Ev")
                    dep = comps[1].get("name", "Dep")
                    try:
                        dt = datetime.fromisoformat(str(m.get("startTime", "")).replace("Z", "+00:00")).astimezone(TR_TZ)
                        if dt < su_an:
                            return
                    except Exception:
                        return
                    anahtar = f"{ev.lower()}|{dep.lower()}|{int(dt.timestamp())}"
                    if anahtar in gorulen_mac:
                        return
                    gorulen_mac.add(anahtar)
                    adaylar.append({"id": mid, "ev": ev, "dep": dep, "dt": dt, "markets": m.get("markets") or []})

                self._durum_yaz(aktif_no, market, f"hepsibahis{no}.com • Lig ağacı alınıyor...")
                kok_yollar = [
                    "/api/client/v4/offer/competitions?sport=Football&first=1000",
                    "/tr/sportsbook/football/__data.json",
                    "/tr/sportsbook/football/today/__data.json",
                    "/tr/sportsbook/football/tomorrow/__data.json",
                ]
                hatalar = []
                for yol in kok_yollar:
                    try:
                        r = akilli_get(session, base + yol, timeout=12)
                        if r.status_code != 200:
                            hatalar.append(f"{yol.split('/')[-2]}:{r.status_code}({(r.text or '')[:120]})")
                            continue
                        tum_turnuvalar.update(turnuva_bul(r.text))
                        ham = r.json()
                        if isinstance(ham, dict) and "nodes" in ham:
                            veriler = [devalue_coz(n["data"]) for n in ham.get("nodes", []) if n and n.get("type") == "data"]
                        else:
                            veriler = [ham]
                        for m in iteratif_topla(veriler, lambda d: d.get("sport") == "Football" and isinstance(d.get("competitors"), list) and "startTime" in d):
                            aday_ekle(m)
                    except Exception as e:
                        hatalar.append(f"{type(e).__name__}")
                        continue

                if not tum_turnuvalar:
                    detay = f" [{' | '.join(hatalar)}]" if hatalar else " [Bos yanit]"
                    self._durum_yaz(aktif_no, market, f"Hata: Lig listesi alınamadı{detay}")
                    return

                tamamlanan = set()

                def lig_cek(tid):
                    for deneme in range(4):
                        try:
                            r = akilli_get(session, f"{base}/api/client/v4/offer/competitions/{tid}?first=500", timeout=12)
                            if r.status_code == 200:
                                return tid, r.text, r.json()
                            if r.status_code == 429:
                                time.sleep(0.5 * (deneme + 1))
                                continue
                        except Exception:
                            time.sleep(0.4 * (deneme + 1))
                    return tid, "", None

                for _ in range(3):
                    bekleyen = sorted(tum_turnuvalar - tamamlanan)
                    if not bekleyen:
                        break
                    with ThreadPoolExecutor(max_workers=2) as ex:
                        for tid, txt, js in ex.map(lig_cek, bekleyen):
                            tamamlanan.add(tid)
                            if txt:
                                tum_turnuvalar.update(turnuva_bul(txt))
                            if js is not None:
                                for m in iteratif_topla(js, lambda d: d.get("sport") == "Football" and isinstance(d.get("competitors"), list) and "startTime" in d):
                                    aday_ekle(m)
                            self._durum_yaz(aktif_no, market, f"Ligler: {len(tamamlanan)}/{len(tum_turnuvalar)} ({len(adaylar)} maç)")

                adaylar.sort(key=lambda x: (x["dt"], x["ev"].lower(), x["dep"].lower()))
                lig_sayisi = len(tamamlanan)
                ORTAK_ONBELLEK["ts"] = time.time()
                ORTAK_ONBELLEK["no"] = no
                ORTAK_ONBELLEK["lig"] = lig_sayisi
                ORTAK_ONBELLEK["adaylar"] = list(adaylar)
                ORTAK_ONBELLEK["detay"] = {}

            bulunanlar = []
            taranan = 0

            def mac_isle(m):
                secimler = market_kontrol(m["markets"], m["ev"], m["dep"], market, min_oran)
                if not secimler:
                    detay_m = mac_detay_cek(session, base, m["id"])
                    secimler = market_kontrol(detay_m, m["ev"], m["dep"], market, min_oran)
                if secimler:
                    return {
                        "ts": m["dt"].timestamp(),
                        "mac": f"{m['ev']} - {m['dep']}",
                        "tarih": m["dt"].strftime("%d.%m.%Y"),
                        "saat": m["dt"].strftime("%H:%M"),
                        "secimler": secimler,
                    }
                return None

            with ThreadPoolExecutor(max_workers=4) as ex:
                for i in range(0, len(adaylar), 8):
                    grup = adaylar[i:i + 8]
                    futures = [ex.submit(mac_isle, m) for m in grup]
                    for f in as_completed(futures):
                        taranan += 1
                        sonuc = f.result()
                        if sonuc:
                            bulunanlar.append(sonuc)
                    self._durum_yaz(aktif_no, market, f"{lig_sayisi} lig • Maç: {taranan}/{len(adaylar)} • Bulunan: {len(bulunanlar)}/{HEDEF_ADET}")
                    if len(bulunanlar) >= HEDEF_ADET:
                        bulunanlar.sort(key=lambda x: (x["ts"], x["mac"].lower()))
                        esik_ts = bulunanlar[HEDEF_ADET - 1]["ts"]
                        sonraki_idx = i + len(grup)
                        if sonraki_idx >= len(adaylar) or adaylar[sonraki_idx]["dt"].timestamp() > esik_ts:
                            break

            bulunanlar.sort(key=lambda x: (x["ts"], x["mac"].lower()))
            sonuclar = bulunanlar[:HEDEF_ADET]
            durum_txt = f"hepsibahis{no}.com • {lig_sayisi} lig / {len(adaylar)} maçtan en yakın {len(sonuclar)} sonuç • {su_an.strftime('%H:%M')}"

            self.sekme_onbellek[market] = {
                "baslik": baslik,
                "durum": durum_txt,
                "sonuclar": sonuclar,
                "market_ad": MARKET_BILGI[market]["ad"],
                "renk": MARKET_BILGI[market]["renk"],
                "oran": min_oran,
            }

            if aktif_no == self.tarama_no and self.aktif_market == market:
                Clock.schedule_once(lambda *_: (
                    setattr(self.baslik, "text", baslik),
                    setattr(self.durum, "text", durum_txt),
                    self._kartlari_ciz(sonuclar, MARKET_BILGI[market]["ad"], MARKET_BILGI[market]["renk"], min_oran),
                ))
        except Exception as e:
            self._durum_yaz(aktif_no, market, f"Hata: {e}")


if __name__ == "__main__":
    BahisApp().run()
