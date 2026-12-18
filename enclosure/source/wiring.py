"""KTANE kasa bağlantı listesi: tek kaynak. Bu dosya wiring.json üretir;
HTML ve doğrulama betiği yalnızca wiring.json'u okur."""
import json

# ---------- Bileşenler ve pin düzenleri (fotoğraf / kılavuzdan) ----------
def ep_port(port, cn):
    p = [f"R{port}{i}" for i in range(8)] if port != "E" else ["RE0","RE1","RE2","RE3","NC","NC","NC","NC"]
    return {"ad": f"EasyPIC PORT{port} ({cn})", "tur": "idc", "kaynak": "EasyPIC5 kılavuzu Şekil 46 + kart üstü baskı",
            "satirlar": [[p[0], p[1]], [p[2], p[3]], [p[4], p[5]], [p[6], p[7]], ["VCC", "GND"]],
            "not": "Kartın sağ kenarındaki 2x5 erkek pin. Üstten bakış, kart yazıları okunur yönde. Sağ sütun (tek numaralar ve GND) kart kenarına yakın olan."}

PAKP_PINS = ["RA0","RA1","RA3","RB0","RB1","RB2","RB3","RB4","RB5","RC2","RD0","RD1","RD2","RD3","RD4","RD5","RD6","RD7"]
C = {
 "CN8":  ep_port("A", "CN8"),
 "CN9":  ep_port("B", "CN9"),
 "CN10": ep_port("C", "CN10"),
 "CN11": ep_port("D", "CN11"),
 "PCF1": {"ad": "PCF8574 #1 (0x20, girişler)", "tur": "pcf", "adres": "0x20", "dip": "A2=0 A1=0 A0=0",
          "ust": ["P0","P1","P2","P3","P4","P5","P6","P7","INT"], "yan": ["VCC","GND","SDA","SCL"],
          "not": "Bileşen yüzü yukarıda, 4'lü açılı pinler solda: 9'lu başlık soldan sağa P0…P7, INT; 4'lü başlık yukarıdan aşağı VCC, GND, SDA, SCL (kartın arka yüzündeki yazılarla doğrulandı)."},
 "PCF2": {"ad": "PCF8574 #2 (0x21, durum LED'leri)", "tur": "pcf", "adres": "0x21", "dip": "A2=0 A1=0 A0=1",
          "ust": ["P0","P1","P2","P3","P4","P5","P6","P7","INT"], "yan": ["VCC","GND","SDA","SCL"],
          "not": "PCF #1 ile aynı düzen. INT boş kalır."},
 "LCD":  {"ad": "20x4 LCD backpack (0x27)", "tur": "sira", "pinler": ["GND","VCC","SDA","SCL"],
          "not": "LCD arkadan bakış, backpack sağ üstte: 4'lü başlık yukarıdan aşağı GND, VCC, SDA, SCL."},
 "BUZ":  {"ad": "MH-FMD buzzer (RC2)", "tur": "sira", "pinler": ["GND","I/O","VCC"],
          "not": "Bileşen yüzü yukarıda, pinler sağda: yukarıdan aşağı GND, I/O, VCC. LOW = ses."},
 "R5V":  {"ad": "PAK +5V hattı (G satırı)", "tur": "ray", "pinler": [f"G{i}" for i in range(1, 17)],
          "not": "PAK'ta G1-G16 dişi header; alttan çıplak telle hepsi birbirine bağlı. Her 5V ucu kendi deliğine."},
 "RGND": {"ad": "PAK GND hattı (E satırı)", "tur": "ray", "pinler": [f"E{i}" for i in range(1, 25)],
          "yedek": ["E12", "E13", "E14", "E15"],
          "not": "PAK'ta E1-E24 dişi header; alttan çıplak telle hepsi birbirine bağlı. E12-E15 yedek GND."},
 "RSDA": {"ad": "PAK SDA hattı (C1-C4)", "tur": "ray", "pinler": [f"C{i}" for i in range(1, 5)], "not": "Dişi header, alttan birbirine bağlı."},
 "RSCL": {"ad": "PAK SCL hattı (C6-C9)", "tur": "ray", "pinler": [f"C{i}" for i in range(6, 10)], "not": "Dişi header, alttan birbirine bağlı."},
 "PAKJ": {"ad": "PAK J satırı (EasyPIC tarafı)", "tur": "sira", "pinler": [f"J{i}" for i in range(1, 19)], "adlar": PAKP_PINS,
          "not": "Dişi header. J1-J18 soldan sağa RA0, RA1, RA3, RB0-RB5, RC2, RD0-RD7. EasyPIC'ten gelen jumperın erkek ucu buraya."},
 "PAKI": {"ad": "PAK I satırı (modül tarafı)", "tur": "sira", "pinler": [f"I{i}" for i in range(1, 19)], "adlar": PAKP_PINS,
          "not": "Dişi header. Her I deliği hemen üstündeki J ile alttan köprülü (aynı PIC pini). Modül kablosunun erkek ucu buraya."},
 "GX12": {"ad": "GX12 soket (arka duvar)", "tur": "sira", "pinler": ["1","2","3"],
          "not": "Numaralar soketin plastiğinde yazılı. 1 = PIC TX, 2 = PIC RX, 3 = GND."},
 "KAB":  {"ad": "Kablo modülü kartı", "tur": "sira", "pinler": ["K1","K2","K3","K4","K5","K6","5V","GND"],
          "not": "Kablo modülü kartının altındaki lehim noktaları."},
 "SIM":  {"ad": "Simon modülü", "tur": "modul", "pinler": [f"{r}-anahtar" for r in "KYMS"] + [f"{r}-LED+" for r in "KYMS"] + [f"{r}-GND (anahtarın diğer ucu + LED−)" for r in "KYMS"]
          + ["Kırmızı LED anot (470 Ω)", "Yeşil LED anot (470 Ω)", "Kırmızı LED katot", "Yeşil LED katot"]},
 "BTN":  {"ad": "Büyük Buton modülü", "tur": "modul", "pinler": ["NO", "COM", "LED+", "LED−", "Şerit R+", "Şerit G+", "Şerit B+", "Şerit R−", "Şerit G−", "Şerit B−",
          "Kırmızı LED anot (470 Ω)", "Yeşil LED anot (470 Ω)", "Kırmızı LED katot", "Yeşil LED katot"]},
 "POT":  {"ad": "Üçlü Pot modülü", "tur": "modul", "pinler": [f"Pot{i} orta" for i in (1, 2, 3)] + [f"Pot{i} 5V ucu" for i in (1, 2, 3)] + [f"Pot{i} GND ucu" for i in (1, 2, 3)]
          + ["Onay", "Onay GND ucu", "Onay pull-up (10 kΩ)", "Kırmızı LED anot (470 Ω)", "Yeşil LED anot (470 Ω)", "Kırmızı LED katot", "Yeşil LED katot"]},
 "KABM": {"ad": "Kablo modülü durum LED'leri", "tur": "modul", "pinler": ["Kırmızı LED katot","Yeşil LED katot"]},
}

R = "kırmızı"; S = "siyah"; YE = "yeşil"; SA = "sarı"; MO = "mor"; TU = "turuncu"; MA = "mavi"; KA = "kahverengi"; GR = "gri"; BE = "beyaz"

W = []
def w(i, adim, a, b, renk, ara="", nt=""):
    def e(x): return {"c": x[0], "p": x[1], "lehim": len(x) > 2 and x[2] == "L"}
    W.append({"id": i, "adim": adim, "a": e(a), "b": e(b), "renk": renk, "ara": ara, "not": nt})

PJ = {p: f"J{n}" for n, p in enumerate(PAKP_PINS, 1)}
PI_ = {p: f"I{n}" for n, p in enumerate(PAKP_PINS, 1)}
# 2) Panel ana kartı (PAK) üzerindeki kısa bağlantılar (PCF, LCD, buzzer modüllerinin erkek pinleri -> PAK dişi header)
for n, k, g in (("PCF1", "P1", 2), ("PCF2", "P2", 3)):
    w(f"{k}a", 2, (n, "VCC"), ("R5V", f"G{g}"), R)
    w(f"{k}b", 2, (n, "GND"), ("RGND", f"E{g+1}"), S)
    w(f"{k}c", 2, (n, "SDA"), ("RSDA", f"C{g}"), YE)
    w(f"{k}d", 2, (n, "SCL"), ("RSCL", f"C{g+5}"), SA)
w("L1", 2, ("LCD", "VCC"), ("R5V", "G4"), R)
w("L2", 2, ("LCD", "GND"), ("RGND", "E5"), S)
w("L3", 2, ("LCD", "SDA"), ("RSDA", "C4"), YE)
w("L4", 2, ("LCD", "SCL"), ("RSCL", "C9"), SA)
w("Z1", 2, ("BUZ", "VCC"), ("R5V", "G5"), R)
w("Z2", 2, ("BUZ", "GND"), ("RGND", "E6"), S)
w("Z3", 2, ("BUZ", "I/O"), ("PAKI", PI_["RC2"]), TU, nt="Buzzer I/O; LOW = ses")
w("N1", 2, ("PCF1", "INT"), ("PAKI", PI_["RB0"]), BE, nt="Kablo/onay değişince kesme")
# 3) Modül kabloları: modül ucu lehimli, PAK ucu erkek (dişi headera takılır), PCF ucu dişi
for i in range(6):
    w(f"K{i+1}", 3, ("KAB", f"K{i+1}", "L"), ("PCF1", f"P{i}"), GR, nt=f"Kablo {i+1} ({['kırmızı','mavi','sarı','beyaz','mavi','siyah'][i]})")
w("K7", 3, ("KAB", "5V", "L"), ("R5V", "G6"), R, nt="Kablo kartının 5V hattı (pull-up ve durum LED'leri)")
w("K8", 3, ("KAB", "GND", "L"), ("RGND", "E7"), S, nt="Kablo kartının GND hattı")
w("KL1", 3, ("KABM", "Kırmızı LED katot", "L"), ("PCF2", "P0"), MA)
w("KL2", 3, ("KABM", "Yeşil LED katot", "L"), ("PCF2", "P1"), MA)
for i, (r, ad) in enumerate((("K", "kırmızı"), ("Y", "yeşil"), ("M", "mavi"), ("S", "sarı"))):
    w(f"S{i+1}", 3, ("SIM", f"{r}-anahtar", "L"), ("PAKI", PI_[f"RB{i+1}"]), MO, nt=f"{ad} buton anahtarı")
    w(f"S{i+5}", 3, ("SIM", f"{r}-LED+", "L"), ("PAKI", PI_[f"RD{i}"]), TU, ara="470 Ω (LED bacağında)", nt=f"{ad} buton ışığı")
for i, r in enumerate("KYMS"):
    w(f"SG{i+1}", 3, ("SIM", f"{r}-GND (anahtarın diğer ucu + LED−)", "L"), ("RGND", f"E{8+i}"), S,
      nt="Butonun ikinci anahtar bacağı ile LED(−) bacağı birlikte bu tek kabloya (basılınca PIC pini GND'ye çekilir)")
w("SV1", 3, ("SIM", "Kırmızı LED anot (470 Ω)", "L"), ("R5V", "G7"), R, ara="470 Ω (LED bacağında)", nt="Durum LED'i")
w("SV2", 3, ("SIM", "Yeşil LED anot (470 Ω)", "L"), ("R5V", "G8"), R, ara="470 Ω (LED bacağında)", nt="Durum LED'i")
w("SL1", 3, ("SIM", "Kırmızı LED katot", "L"), ("PCF2", "P2"), MA)
w("SL2", 3, ("SIM", "Yeşil LED katot", "L"), ("PCF2", "P3"), MA)
w("B1", 3, ("BTN", "NO", "L"), ("PAKI", PI_["RB5"]), MO, nt="Arcade mikroswitch NO")
w("B2", 3, ("BTN", "LED+", "L"), ("PAKI", PI_["RD4"]), TU, nt="Butonun 220 Ω'u içinde, ek direnç yok")
for i, (r, ad) in enumerate((("R", "kırmızı"), ("G", "yeşil"), ("B", "mavi"))):
    w(f"B{i+3}", 3, ("BTN", f"Şerit {r}+", "L"), ("PAKI", PI_[f"RD{5+i}"]), TU, ara="470 Ω (LED bacağında)", nt=f"Şerit {ad}")
w("BG1", 3, ("BTN", "COM", "L"), ("RGND", "E16"), S, nt="Arcade mikroswitch COM")
w("BG2", 3, ("BTN", "LED−", "L"), ("RGND", "E17"), S, nt="Arcade LED (−)")
for i, r in enumerate("RGB"):
    w(f"BG{i+3}", 3, ("BTN", f"Şerit {r}−", "L"), ("RGND", f"E{18+i}"), S)
w("BV1", 3, ("BTN", "Kırmızı LED anot (470 Ω)", "L"), ("R5V", "G9"), R, ara="470 Ω (LED bacağında)", nt="Durum LED'i")
w("BV2", 3, ("BTN", "Yeşil LED anot (470 Ω)", "L"), ("R5V", "G10"), R, ara="470 Ω (LED bacağında)", nt="Durum LED'i")
w("BL1", 3, ("BTN", "Kırmızı LED katot", "L"), ("PCF2", "P6"), MA)
w("BL2", 3, ("BTN", "Yeşil LED katot", "L"), ("PCF2", "P7"), MA)
for i, (p, nt) in enumerate((("RA0", "AN0; menüde süre"), ("RA1", "AN1; menüde zorluk"), ("RA3", "AN3"))):
    w(f"T{i+1}", 3, ("POT", f"Pot{i+1} orta", "L"), ("PAKI", PI_[p]), KA, nt=nt)
    w(f"TV{i+1}", 3, ("POT", f"Pot{i+1} 5V ucu", "L"), ("R5V", f"G{11+i}"), R)
    w(f"TG{i+1}", 3, ("POT", f"Pot{i+1} GND ucu", "L"), ("RGND", f"E{21+i}"), S)
w("T4", 3, ("POT", "Onay", "L"), ("PCF1", "P6"), MO, nt="Onay düğmesi; 10 kΩ pull-up TV4 ile 5V'a")
w("TV4", 3, ("POT", "Onay pull-up (10 kΩ)", "L"), ("R5V", "G14"), R, ara="10 kΩ (onay ucunda)")
w("TG4", 3, ("POT", "Onay GND ucu", "L"), ("RGND", "E24"), S)
w("TV5", 3, ("POT", "Kırmızı LED anot (470 Ω)", "L"), ("R5V", "G15"), R, ara="470 Ω (LED bacağında)", nt="Durum LED'i")
w("TV6", 3, ("POT", "Yeşil LED anot (470 Ω)", "L"), ("R5V", "G16"), R, ara="470 Ω (LED bacağında)", nt="Durum LED'i")
w("PL1", 3, ("POT", "Kırmızı LED katot", "L"), ("PCF2", "P4"), MA)
w("PL2", 3, ("POT", "Yeşil LED katot", "L"), ("PCF2", "P5"), MA)
# 4) Panel ↔ EasyPIC jumperları (menteşe tarafından geçer)
w("G1", 4, ("CN10", "VCC"), ("R5V", "G1"), R, nt="Tüm panelin 5 V beslemesi")
w("G2", 4, ("CN10", "GND"), ("RGND", "E1"), S)
w("G3", 4, ("CN11", "GND"), ("RGND", "E2"), S, nt="İkinci GND yolu")
w("I1", 4, ("CN10", "RC3"), ("RSCL", "C6"), SA, nt="I2C SCL")
w("I2", 4, ("CN10", "RC4"), ("RSDA", "C1"), YE, nt="I2C SDA")
RENKP = {"RA": KA, "RB": MO, "RC": TU, "RD": TU}
CNP = {"RA": "CN8", "RB": "CN9", "RC": "CN10", "RD": "CN11"}
for p in PAKP_PINS:
    w(f"X{p[1:]}", 4, (CNP[p[:2]], p), ("PAKJ", PJ[p]), BE if p == "RB0" else RENKP[p[:2]], nt=f"{p}")
# 5) UART (kutu içinde sabit)
w("U1", 5, ("CN10", "RC6"), ("GX12", "1", "L"), BE, nt="PIC TX → Pi")
w("U2", 5, ("CN10", "RC7"), ("GX12", "2", "L"), BE, nt="PIC RX ← Pi")
w("U3", 5, ("CN8", "GND"), ("GX12", "3", "L"), S)

ADIMLAR = {2: "Panel ana kartı (PAK): PCF'ler, LCD, buzzer", 3: "Modül kabloları (panel içinde, lehimli)",
           4: "Panel ↔ EasyPIC jumperları", 5: "UART (GX12)"}

# Modül içi lehimler (kablo değil; modül plakasında yapılır)
ICI = {
 "PAK": ["PCF DIP anahtarlarını yapıştırmadan önce ayarla: #1 = 0 0 0 (0x20), #2 = yalnızca A0 = 1 (0x21).",
         "Pertinakstaki bütün bağlantı noktaları DİŞİ header: EasyPIC'ten, PCF'lerden, LCD'den, buzzer'dan ve modüllerden gelen kabloların ERKEK ucu takılır. Delik delik harita aşağıda.",
         "PCF #1, PCF #2 ve buzzer'ı köpük bantla PAK plakasına yapıştır; pertinaksı plakaya köşe deliklerinden kablo bağıyla bağla."],
 "KAB": ["Oyun kabloları: 6 adet 20 cm erkek-dişi jumper (renk sırası yukarıdan aşağı kırmızı, mavi, sarı, beyaz, mavi, siyah). Her birini tam ortasından kes.",
         "Her kablonun DİŞİ yarısını paneldeki sol delikten, ERKEK yarısını aynı hizadaki sağ delikten aşağı geçir. Dupont uçları panelin üstünde kalır ve ortada birbirine takılır.",
         "Panelin altında tek bir 2 x 8 cm pertinaks; delik delik aşağıdaki haritada.",
         "Pertinaksı panelin altına çift taraflı köpük bantla yapıştır; kablolar deliklerden geçerken gergin olmasın.",
         "Durum LED'leri: karttaki H9'dan gelen 5V → 470 Ω → LED anodu (uzun bacak); katotlar KL1/KL2 kablolarına.",
         "Çalışma: iki uç birbirine takılıyken PCF pini GND'ye bağlı (kablo sağlam). Uçlar ayrılınca 10 kΩ pini 5V'a çeker (kablo kesildi)."],
 "SIM": ["Her uç kendi kablosuyla PAK'a gider (modülde ortak hat yok). Kablonun modül ucunu kesip lehimle, makaronla kapat; diğer ucu erkek (PAK'taki dişi headera takılır) ya da dişi (PCF #2'nin pinine takılır) kalır.",
         "Her ışıklı R16 buton 3 kablo alır: anahtarın bir bacağı → S1…S4 (mor, PIC); LED(+) bacağına 470 Ω, direncin ucu → S5…S8 (turuncu, PIC); anahtarın diğer bacağı ile LED(−) birlikte → SG1…SG4 (tek siyah, GND). Basılınca PIC pini GND'ye çekilir (firmware dahili pull-up kullanır; anahtar 5V'a bağlanırsa çalışmaz).",
         "Durum LED'leri butonlardan AYRI: hücrenin sağ üst köşesindeki iki 5 mm LED (kırmızı = hata, yeşil = modül çözüldü). Her biri 2 kablo alır: anot (uzun bacak) → 470 Ω → SV1/SV2 (5V); katot (kısa bacak) → SL1/SL2 (PCF #2).",
         "Toplam: 4 buton x 3 kablo = 12, durum LED'leri 2 x 2 = 4; hepsi 16 kablo (4 GND, 2 adet 5V, 8 PIC, 2 PCF).",
         "Yerleşim (rehberle aynı): mavi üstte, kırmızı solda, sarı sağda, yeşil altta."],
 "BTN": ["Her uç kendi kablosuyla PAK'a gider.",
         "Arcade mikroswitch: NO → B1 (PIC), COM → BG1 (GND). NC boş.",
         "Arcade LED: (+) (kasanın büyük tarafı) → B2; (−) → BG2 (GND). Butonun içinde 220 Ω var, ek direnç yok.",
         "Şerit LED'leri: her birinin anoduna 470 Ω, direncin diğer ucu B3/B4/B5; katotlar BG3/BG4/BG5 (GND).",
         "Durum LED'leri: anoda 470 Ω, direnç ucu BV1/BV2 (5V); katot BL1/BL2 (PCF #2).",
         "Toplam: 5 GND, 2 adet 5V, 5 PIC kablosu, 2 PCF kablosu."],
 "POT": ["Her uç kendi kablosuyla PAK'a gider.",
         "Her pot: bir dış uç TV1/TV2/TV3 (5V), diğer dış uç TG1/TG2/TG3 (GND), orta uç T1/T2/T3 (PIC).",
         "Yerleşim Simon gibi: P1 solda, P2 üstte, P3 sağda, onay düğmesi altta. Potu panele ayakları öne (oyuncuya) bakacak şekilde tak; yan tırnağı paneldeki küçük yuvaya otursun (gövde dönmez).",
         "Topuz (MF-A03) vidalı: potu sonuna kadar saat yönünün tersine çevir, topuzun beyaz çizgisini kadrandaki 0'ın solundaki ilk çizgiye getir ve vidayı sık.",
         "Yön testi: menüde pot 1'i saat yönünde çevir, süre artmalı. Azalıyorsa o potun TV ve TG kablolarını yer değiştir.",
         "Onay düğmesi: bir ucu T4 (PCF #1 P6) kablosuna ve 10 kΩ'un bir bacağına; 10 kΩ'un diğer bacağı TV4 (5V). Düğmenin diğer ucu TG4 (GND).",
         "Durum LED'leri: anoda 470 Ω, direnç ucu TV5/TV6 (5V); katot PL1/PL2 (PCF #2).",
         "Toplam: 4 GND, 6 adet 5V, 3 PIC kablosu, 3 PCF kablosu."],
}

EASYPIC_AYAR = [
 ("SW1–SW5", "Hepsi OFF", "Kart üstü pull-up/pull-down dirençleri butonları ve pot okumasını bozmasın"),
 ("SW6", "1–8 hepsi OFF", "Port LED'leri ve 7-segment kapalı"),
 ("SW7, SW8", "Hepsi OFF", "RS-232 hattı RC6/RC7'den ayrılsın"),
 ("SW9", "1–6 OFF", "Dokunmatik ve PS/2 RA0, RA1, RC0, RC1'den ayrılsın"),
 ("J15 ve J16", "Jumper'ları ÇIKAR", "Fotoğrafta takılı görünüyorlar: J15 kart potunu RA1'e (bizim Pot 2) bağlıyor"),
 ("J12", "DISABLE (şu anki konum)", "RC3/RC4 I2C için serbest"),
 ("J6", "USB", "Kart USB'den beslenir"),
 ("Güç anahtarı", "ON'da bırak", "Kutu USB fişi takılınca açılır"),
]

json.dump({"bilesen": C, "kablo": W, "adim": ADIMLAR, "ici": ICI, "easypic": EASYPIC_AYAR},
          open("wiring.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(W), "kablo")
