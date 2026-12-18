#!/usr/bin/env python3
"""
KTANE - Rehber ekranı (Flask) v1.0

Pi'de (ya da test için bilgisayarda) çalışır:
  - Seri porttan PIC'i dinler, START gelince bomba üretip gönderir
    (kurallar ve üretim ktane_pi.py'de).
  - Rehber'in telefonuna/bilgisayarına bir web sayfası sunar:
    kılavuz, canlı süre / hata / çözülen modüller, pot onay penceresi.

Bomba bilgisi ve doğru cevaplar web sayfasında GÖSTERİLMEZ.
--cevap verilirse yalnızca bu konsola yazılır (test için).

Kullanım:
  PC + Proteus :  py app.py --port COM6 --cevap        -> http://localhost:5000
  Raspberry Pi :  python3 app.py --port /dev/ttyUSB0 --web 80 -> http://ktane.local
"""

import argparse
import subprocess
import logging
import sys
import threading
import time

from flask import Flask, jsonify, render_template, request

import ktane_pi as k

try:
    import serial
except ImportError as e:
    print(f"[HATA] pyserial yok: {e!r}  ->  pip install pyserial")
    sys.exit(1)

MODUL_AD = {"KAB": "Kablolar", "BTN": "Devasa Düğme", "SIM": "Simon Diyor Ki", "POT": "Üçlü Pot"}


class Oyun:
    """Seri port + oyun durumu. Web istekleri ve seri okuma iş parçacığı paylaşır."""

    def __init__(self, port, baud, cevap):
        # Seri port burada açılmaz: PL2303 takılı olmasa da web sayfası açılsın; oku() bağlanana kadar dener.
        self.port, self.baud, self.ser = port, baud, None
        self.cevap = cevap
        self.kilit = threading.Lock()
        self.bomba = None
        self.son_mesaj = 0.0
        self.sifirla("menu")

    # ---------------------------------------------------------------- durum
    def sifirla(self, durum):
        self.durum = durum              # menu | hazirlik | oyun | bitti
        self.sure = 0
        self.kalan = 0
        self.hak = 3
        self.hata = 0
        self.cozulen = []
        self.pot = None                 # {"p": [a,b,c], "hata": n}
        self.sonuc = None               # WIN | BOOM
        self.sebep = None
        self.olaylar = []

    def olay(self, kod, metin, **arg):
        """kod + arg sayfaya gider (sayfa TR/EN metni kendisi yazar); metin konsola."""
        self.olaylar.insert(0, {"t": time.strftime("%H:%M:%S"), "k": kod, "a": arg})
        del self.olaylar[8:]
        print(f"[{time.strftime('%H:%M:%S')}] {metin}")

    def ozet(self):
        with self.kilit:
            return {
                "durum": self.durum, "kalan": self.kalan, "sure": self.sure,
                "hak": self.hak, "hata": self.hata, "cozulen": self.cozulen,
                "pot": self.pot, "sonuc": self.sonuc, "sebep": self.sebep,
                "olaylar": self.olaylar,
                # oyunda PIC her saniye T yollar; 3 sn sessizlik = bağlantı koptu
                "seri": self.ser is not None,
                "baglanti": self.son_mesaj > 0 and (self.durum != "oyun" or time.time() - self.son_mesaj < 3),
            }

    # ---------------------------------------------------------------- seri
    def gonder(self, satir):
        if self.ser is None:
            print(f"[UYARI] seri port bağlı değil, gönderilemedi: {satir}")
            return
        try:
            self.ser.write((satir + "\n").encode("ascii"))
        except serial.SerialException as e:
            print(f"[HATA] gönderilemedi: {e}")

    def bomba_gonder(self):
        for m in k.bomba_mesajlari(self.bomba):
            self.gonder(m)
            time.sleep(0.02)

    def mesaj(self, m):
        self.son_mesaj = time.time()
        with self.kilit:
            if m.startswith("HELLO"):
                self.sifirla("menu")
                self.olay("menu", "Bomba açıldı (menü)")
            elif m.startswith("START:"):
                sure, hak = (int(x) for x in m[6:].split(","))
                self.sifirla("hazirlik")
                self.sure, self.kalan, self.hak = sure, sure, hak
                self.bomba = k.bomba_uret()
                self.olay("yeni", f"Yeni oyun: {sure // 60} dk, {hak}. hatada patlar", dk=sure // 60, hak=hak)
                if self.cevap:
                    b = self.bomba
                    print(f"   [cevap] SN {b['sn']} PIL {b['pil']} IND {b['ind']} | kablo {b['kab']} | "
                          f"düğme renk {b['renk']} etiket {k.ETIKET[b['etiket']]} -> {b['eylem']} "
                          f"şerit {b['serit']} bırak {b['birak']} | Simon {b['simon']} sesli={b['sesli']}")
                gonder = True
            elif m == "RESEND":
                gonder = self.bomba is not None
                self.olay("resend", "PIC bilgileri yeniden istedi")
            elif m.startswith("T:"):
                kalan, hata = (int(x) for x in m[2:].split(","))
                self.durum, self.kalan, self.hata = "oyun", kalan, hata
            elif m.startswith("STRIKE:"):
                mod, hata = m[7:].split(",")
                self.hata = int(hata)
                self.olay("hata", f"HATA: {MODUL_AD.get(mod, mod)} ({self.hata}/{self.hak})", mod=mod, n=self.hata, hak=self.hak)
            elif m.startswith("SOLVED:"):
                mod = m[7:]
                if mod not in self.cozulen:
                    self.cozulen.append(mod)
                self.olay("cozuldu", f"Çözüldü: {MODUL_AD.get(mod, mod)}", mod=mod)
            elif m.startswith("POT:"):
                p = [int(x) for x in m[4:].split(",")]
                self.pot = {"p": p[:3], "hata": p[3]}
                self.olay("pot", "Pot onayı bekleniyor")
                if self.cevap and self.bomba:
                    print(f"   [cevap] doğrusu {k.pot_cevap(self.bomba, p[3])}")
            elif m.startswith("END:"):
                parca = m[4:].split(",")
                self.durum, self.sonuc = "bitti", parca[0]
                self.pot = None
                if parca[0] == "WIN":
                    self.kalan = int(parca[1]) if len(parca) > 1 else self.kalan
                    self.olay("win", "BOMBA İMHA EDİLDİ")
                else:
                    self.sebep = parca[1] if len(parca) > 1 else ""
                    self.olay("boom", "BOOM! " + ("Süre bitti" if self.sebep == "TIME" else "Hata hakkı bitti"), sebep=self.sebep)
            elif m == "PONG":
                self.olay("pong", "PIC cevap verdi (PONG)")
            if not m.startswith(("START:", "RESEND")):
                gonder = False
        if gonder:
            self.bomba_gonder()

    def oku(self):
        buf = b""
        uyarildi = False
        while True:
            if self.ser is None:                       # bağlan (kablo sonradan takılabilir, çıkarılıp takılabilir)
                try:
                    self.ser = serial.Serial(self.port, self.baud, timeout=0.1)
                    print(f"Seri port bağlandı: {self.port}")
                    uyarildi = False
                except serial.SerialException as e:
                    if not uyarildi:
                        print(f"[BEKLE] {self.port} açılamadı ({e}); kablo takılınca bağlanacak")
                        uyarildi = True
                    time.sleep(1)
                    continue
            try:
                buf += self.ser.read(64)
            except (serial.SerialException, OSError) as e:
                print(f"[HATA] Seri port koptu: {e}")
                try: self.ser.close()
                except Exception: pass
                self.ser = None
                time.sleep(1)
                continue
            while b"\n" in buf:
                satir, buf = buf.split(b"\n", 1)
                s = satir.decode("ascii", errors="replace").strip()
                if s:
                    self.mesaj(s)

    # ---------------------------------------------------------------- Rehber kararları
    def pot_karar(self, onay):
        with self.kilit:
            if not self.pot or not self.bomba:
                return None
            dogru = tuple(self.pot["p"]) == k.pot_cevap(self.bomba, self.pot["hata"])
            if onay and dogru:
                cvp = "POT:OK"
            elif onay or dogru:          # yanlışı onayladı ya da doğruyu reddetti
                cvp = "POT:STRIKE"
            else:
                cvp = "POT:RETRY"
            self.pot = None
            self.olay("karar", f"Rehber {'onayladı' if onay else 'reddetti'}", onay=onay)
        self.gonder(cvp)
        return cvp

    def iptal(self):
        self.gonder("ABORT")
        with self.kilit:
            self.sifirla("menu")
            self.olay("iptal", "Oyun Rehber ekranından iptal edildi")


# -------------------------------------------------------------------- web
app = Flask(__name__)
oyun: Oyun = None


@app.get("/")
def sayfa():
    return render_template("index.html")


@app.get("/api/durum")
def api_durum():
    return jsonify(oyun.ozet())


@app.post("/api/pot")
def api_pot():
    onay = bool((request.get_json(silent=True) or {}).get("onay"))
    sonuc = oyun.pot_karar(onay)
    return jsonify({"ok": sonuc is not None})


@app.post("/api/iptal")
def api_iptal():
    oyun.iptal()
    return jsonify({"ok": True})


KAPAT = ["sudo", "-n", "/usr/bin/systemctl", "poweroff"]   # izin: /etc/sudoers.d/ktane-kapat (kapat_kur.sh)


@app.post("/api/kapat")
def api_kapat():
    """Pi'yi düzgünce kapatır (SD kart bozulmasın). Sonra güç kesilebilir."""
    if not sys.platform.startswith("linux"):
        return jsonify({"ok": False, "hata": "Bu bilgisayarda kapatma kapalı (yalnızca Pi'de çalışır)."})
    izin = subprocess.run(["sudo", "-n", "-l"] + KAPAT[2:], capture_output=True)
    if izin.returncode != 0:
        return jsonify({"ok": False, "hata": "Kapatma izni yok: bir kez bash ~/ktane_rehber/kapat_kur.sh çalıştır."})
    print("Kapatma isteği alındı, Pi kapanıyor.")
    threading.Timer(1.0, lambda: subprocess.run(KAPAT)).start()   # önce cevap sayfaya ulaşsın
    return jsonify({"ok": True})


def main():
    global oyun
    varsayilan = "COM6" if sys.platform.startswith("win") else "/dev/ttyUSB0"
    ap = argparse.ArgumentParser(description="KTANE Rehber ekranı")
    ap.add_argument("--port", default=varsayilan)
    ap.add_argument("--baud", type=int, default=9600)
    ap.add_argument("--web", type=int, default=5000, help="web portu (varsayılan 5000)")
    ap.add_argument("--cevap", action="store_true", help="doğru cevapları konsola yaz (test)")
    a = ap.parse_args()
    oyun = Oyun(a.port, a.baud, a.cevap)
    threading.Thread(target=oyun.oku, daemon=True).start()
    logging.getLogger("werkzeug").setLevel(logging.ERROR)   # her yarım saniyelik sorguyu yazmasın
    print(f"Seri: {a.port} @ {a.baud}.  Rehber ekranı: http://<bu bilgisayar>:{a.web}")
    app.run(host="0.0.0.0", port=a.web, threaded=True, debug=False)


if __name__ == "__main__":
    main()
