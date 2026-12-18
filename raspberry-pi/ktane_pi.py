#!/usr/bin/env python3
"""
KTANE - Pi tarafı (konsol sürümü) v1.0

Protokol: "KTANE PIC–Pi Haberleşme Protokolü" belgesi.
Kurallar: "KTANE Bomba İmha Rehberi (KOM4670 Sürümü)".

Ne yapar:
  - PIC'ten START gelince bomba üretir (kablo cevabı 6 sokete eşit dağılır),
    SN / PIL / IND / KAB / BTN / SIM satırlarını ve GO'yu gönderir.
  - Oyun sırasında T / STRIKE / SOLVED / END mesajlarını ekrana basar.
  - POT gelince doğru değeri hesaplar, Rehber'e sorar: o = Onayla, r = Reddet.
  - Klavyeden başka bir şey yazarsan olduğu gibi PIC'e gönderir (PING, ABORT ...).

Flask'lı Rehber ekranı sonraki adım; bu sürüm Proteus'ta test içindir.

Kullanım:
  python ktane_pi.py --port COM6              (PC + Proteus + com0com)
  python3 ktane_pi.py --port /dev/serial0     (Raspberry Pi)
  --cevap  : üretilen bombanın doğru cevaplarını da göster (test için)
"""

import argparse
import queue
import random
import string
import sys
import threading
import time

try:
    import serial
except ImportError as e:
    print(f"[HATA] serial modülü yüklenemedi: {e!r}\n  Python: {sys.executable}\n  Kur: py -m pip install pyserial")
    sys.exit(1)

# ---------------------------------------------------------------- bomba kuralları
INDIKATORLER = ["SND", "CLR", "CAR", "IND", "FRQ", "SIG", "NSA", "MSA",
                "TRN", "BOB", "FRK", "BGR", "HLL"]
SESLI = set("AEIOU")
HARFLER = [c for c in string.ascii_uppercase if c not in "OY"]   # O/0 ve Y karışmasın
KABLO_RENK = ["kırmızı", "mavi", "sarı", "beyaz", "mavi", "siyah"]  # soket 1..6

RENK_AD = {1: "kırmızı", 2: "yeşil", 3: "sarı", 4: "mavi", 5: "mor", 6: "camgöbeği", 7: "beyaz"}
ETIKET = ["IPTAL ET", "PATLAT", "BASILI TUT", "BAS"]
BIRAK = {4: "4", 7: "1", 3: "5", 1: "2", 2: "3", 6: "0", 5: "D"}  # şerit maskesi -> bırakma kodu


def yanan(ind, ad):
    return ind.get(ad) is True


def kablo_cevap(sn, pil, ind):
    son = int(sn[-1])
    sesli = any(c in SESLI for c in sn)
    if yanan(ind, "CAR") and pil > 2:
        return 1                                   # kırmızı
    if son == 0:
        return 6                                   # son kablo
    if not sesli and pil == 0:
        return 3                                   # sarı
    if yanan(ind, "FRK") or yanan(ind, "BOB"):
        return 2                                   # ilk mavi
    if son % 2 == 1:
        return 5                                   # son mavi
    return 4                                       # beyaz


def dugme_eylem(renk, etiket, pil, ind):
    if renk == 4 and etiket == 0:
        return "H"
    if pil > 1 and etiket == 1:
        return "T"
    if renk == 7 and yanan(ind, "CAR"):
        return "H"
    if pil > 2 and yanan(ind, "FRK"):
        return "T"
    if renk == 3:
        return "H"
    if renk == 1 and etiket == 2:
        return "T"
    return "H"


def pot_cevap(b, hata):
    ilk = next(c for c in b["sn"] if c.isdigit())
    p2 = min(9, b["pil"] + sum(1 for v in b["ind"].values() if v))
    p3 = (int(b["sn"][-1]) + hata) % 10
    return int(ilk), p2, p3


def bomba_uret():
    hedef = random.randint(1, 6)                   # kablo cevabı eşit dağılsın
    for _ in range(100000):
        sn = "".join(random.choice(HARFLER + list("0123456789")) for _ in range(5))
        sn += random.choice("0123456789")
        pil = random.randint(0, 4)
        ind = {a: random.random() < 0.5 for a in random.sample(INDIKATORLER, random.randint(0, 3))}
        if kablo_cevap(sn, pil, ind) == hedef:
            break
    renk = random.choice([1, 3, 4, 7])
    etiket = random.randint(0, 3)
    eylem = dugme_eylem(renk, etiket, pil, ind)
    serit = random.randint(1, 7)
    return {
        "sn": sn, "pil": pil, "ind": ind, "kab": hedef,
        "renk": renk, "etiket": etiket, "eylem": eylem, "serit": serit, "birak": BIRAK[serit],
        "sesli": int(any(c in SESLI for c in sn)),
        "simon": "".join(random.choice("KYMS") for _ in range(random.randint(3, 5))),
    }


def bomba_mesajlari(b):
    ind = ",".join(("*" if v else "") + a for a, v in b["ind"].items())
    return [
        f"SN:{b['sn']}",
        f"PIL:{b['pil']}",
        f"IND:{ind}",
        f"KAB:{b['kab']}",
        f"BTN:{b['renk']},{b['etiket']},{b['eylem']},{b['serit']},{b['birak']}",
        f"SIM:{b['sesli']},{b['simon']}",
        "GO",
    ]


# ---------------------------------------------------------------- seri port
class Pi:
    def __init__(self, port, baud, cevap):
        self.ser = serial.Serial(port, baud, timeout=0.1)
        self.cevap = cevap
        self.bomba = None
        self.pot_bekleyen = None                   # (p1,p2,p3,hata)
        self.olaylar = queue.Queue()
        self.dur = threading.Event()

    def gonder(self, satir):
        self.ser.write((satir + "\n").encode("ascii"))

    def bomba_gonder(self):
        for m in bomba_mesajlari(self.bomba):
            self.gonder(m)
            time.sleep(0.02)                       # PIC'in 32 baytlık tamponu rahat etsin

    def yaz(self, s):
        print(f"\r[{time.strftime('%H:%M:%S')}] {s}")
        print("> ", end="", flush=True)

    def mesaj(self, m):
        if m.startswith("START:"):
            sure, hak = m[6:].split(",")
            self.bomba = bomba_uret()
            b = self.bomba
            self.yaz(f"YENİ OYUN  süre {int(sure)//60}:{int(sure)%60:02d}, {hak}. hatada patlar")
            self.yaz(f"  SN {b['sn']}  PIL {b['pil']}  IND {' '.join(('*' if v else '') + a for a, v in b['ind'].items())}")
            if self.cevap:
                self.yaz(f"  [cevap] kablo {b['kab']} ({KABLO_RENK[b['kab']-1]}), düğme {RENK_AD[b['renk']]} "
                         f"'{ETIKET[b['etiket']]}' -> {'bas-bırak' if b['eylem']=='T' else 'basılı tut'}"
                         + (f", şerit {RENK_AD[b['serit']]} -> bırak '{b['birak']}'" if b['eylem'] == 'H' else "")
                         + f", Simon {b['simon']} (sesli={b['sesli']})")
            self.bomba_gonder()
        elif m == "RESEND":
            self.yaz("PIC eksik bilgi dedi, yeniden gönderiliyor")
            if self.bomba:
                self.bomba_gonder()
        elif m.startswith("T:"):
            kalan, hata = m[2:].split(",")
            k = int(kalan)
            print(f"\r  süre {k//60}:{k%60:02d}  hata {hata}   ", end="", flush=True)
        elif m.startswith("POT:"):
            p = [int(x) for x in m[4:].split(",")]
            self.pot_bekleyen = tuple(p)
            self.yaz(f"POT okundu: {p[0]} {p[1]} {p[2]}  (hata {p[3]})  ->  o = Onayla, r = Reddet")
            if self.cevap and self.bomba:
                self.yaz(f"  [cevap] doğrusu {pot_cevap(self.bomba, p[3])}")
        elif m == "PONG" or m.startswith(("HELLO", "STRIKE", "SOLVED", "END")):
            self.yaz(f"PIC> {m}")
        else:
            self.yaz(f"PIC> {m}")

    def rehber_karar(self, onay):
        p1, p2, p3, hata = self.pot_bekleyen
        dogru = (p1, p2, p3) == pot_cevap(self.bomba, hata)
        if onay and dogru:
            cvp = "POT:OK"
        elif onay or dogru:                        # yanlışı onayladı ya da doğruyu reddetti
            cvp = "POT:STRIKE"
        else:
            cvp = "POT:RETRY"
        self.pot_bekleyen = None
        self.gonder(cvp)
        self.yaz(f"-> {cvp}")

    def oku(self):
        buf = b""
        while not self.dur.is_set():
            try:
                data = self.ser.read(64)
            except serial.SerialException as e:
                print(f"\n[HATA] Seri port: {e}")
                self.dur.set()
                break
            buf += data
            while b"\n" in buf:
                satir, buf = buf.split(b"\n", 1)
                s = satir.decode("ascii", errors="replace").strip()
                if s:
                    self.mesaj(s)


def main():
    varsayilan = "COM6" if sys.platform.startswith("win") else "/dev/serial0"
    ap = argparse.ArgumentParser(description="KTANE Pi tarafı (konsol)")
    ap.add_argument("--port", default=varsayilan)
    ap.add_argument("--baud", type=int, default=9600)
    ap.add_argument("--cevap", action="store_true", help="doğru cevapları göster (test)")
    a = ap.parse_args()
    try:
        pi = Pi(a.port, a.baud, a.cevap)
    except serial.SerialException as e:
        print(f"[HATA] {a.port} açılamadı: {e}")
        sys.exit(1)
    print(f"{a.port} açıldı. PIC'te beyaz düğmeye basınca oyun başlar.")
    print("Pot onayı: o / r   |   Diğer her şey olduğu gibi PIC'e gider (PING, ABORT).   Çıkış: Ctrl+C")
    threading.Thread(target=pi.oku, daemon=True).start()
    try:
        while not pi.dur.is_set():
            s = input("> ").strip()
            if not s:
                continue
            if s.lower() in ("o", "r") and pi.pot_bekleyen:
                pi.rehber_karar(s.lower() == "o")
            else:
                pi.gonder(s.upper())
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        pi.dur.set()
        pi.ser.close()
        print("\nKapatıldı.")


if __name__ == "__main__":
    main()
