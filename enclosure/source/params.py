"""Kasa parametreleri. Her ölçünün kaynağı yorumda: [DS] datasheet/çizim, [K] elle ölçüm, [T] tahmin (ölç!)"""
import math
T = 4.0                 # MDF kalınlığı (tüm parçalar) [seçim]
W, D = 340.0, 280.0     # dış taban ölçüsü
ZB0, ZB1 = 86.0, 166.0  # panel alt yüzeyinin ön (y=0) ve arka (y=D) dış kenardaki yüksekliği
TH = math.atan((ZB1 - ZB0) / D)       # panel eğimi (~16°)
def zb(y): return ZB0 + y * math.tan(TH)
def ztop(y): return zb(y) + T / math.cos(TH)   # panel üst yüzü düzlemi (yan duvarların üst kenarı da bu)
# Pim menteşe (A): eksen yan duvarlardan geçer; panel yan duvarların arasında.
# Panelin arkasına yapışan baskı şeridin arka yüzü eksen merkezli yay -> açılırken geriye taşmaz.
PIN_DEPTH = 6.5                       # eksen, panel üst yüzünün (= yan duvar üst kenarı) bu kadar altında
ARC_R = 6.5                           # şeridin arka yayı (eksen merkezli)
PIN_BEHIND = 3.0                      # eksen panelin arka kenarının bu kadar gerisinde (şeridin içinde)
REAR_CLR = 0.8                        # yay ile arka duvar iç yüzü arası
HINGE_Y = D - T - REAR_CLR - ARC_R    # eksen (dünya y)
_wp = T - PIN_DEPTH                   # eksenin panel yerel w'si
_vp = (HINGE_Y + _wp * math.sin(TH)) / math.cos(TH)
HINGE_Z = ZB0 + _vp * math.sin(TH) + _wp * math.cos(TH)
HINGE_VW = (_vp, _wp)                 # eksen panel yerel (v, w)
L = _vp - PIN_BEHIND                  # panel boyu
PANEL_U = (T + 0.5, W - T - 0.5)      # panel yan duvarların arasında, her yanda 0,5 mm boşluk
REAR_TOP = HINGE_Z                    # arka duvar üstü eksen hizasında; üstünde şeridin yuvarlak sırtı görünür
STRIP_FL = 12.0                       # şeridin panel altına yapışan dili (v boyu)
SLOT_CLR = 0.3                        # baskı parçalarında geçme boşluğu (dil-oluk)
SUP_H = 8.0                           # yan destek çıtası (MDF, yan duvarın iç yüzüne yapışır) yüksekliği

# EasyPIC 5 (ön görünüş: USB/DC kenarı arkada, port konnektörleri sağda)
EPW, EPD = 250.0, 210.0               # [DS] kılavuz 25 x 21 cm
EP_T = 1.6                            # [T] kart kalınlığı
FOOT = 4.4                            # [K/T] silikon ayak: 20 (zeminden en yüksek) - 14 - 1.6; ayak yüksekliğini ölç
COMP = 14.0 + 3.0                     # [K] en yüksek parça 14 mm + 3 mm pay
EPX0, EPY0 = 34.0, 63.0               # kartın sol-ön köşesi (dış koordinat)
EP_Z0 = T + FOOT                      # kart alt yüzü
EP_ZT = EP_Z0 + EP_T                  # kart üst yüzü
CLR = 0.5                             # köşe yatağı boşluğu
HOLES = [(EPW - 82.0, 3.0), (4.0, EPD - 62.5)]   # [K] kart koordinatı (soldan, önden): sağ-alt ve sol delik; 1:1 A3 şablonla kart üstünde doğrulandı (6.12.2026)
PORT_EDGE = 7.0                       # [K] konnektörün kart sağ kenarına uzaklığı
PORT_Y = {"E": 12.0, "D": 39.0, "C": 66.0, "B": 93.0, "A": 120.0}  # [K] konnektör alt ucunun kart alt kenarına uzaklığı
PORT_W, PORT_L = 5.0, 12.5            # [K]
PORT_ENV_H = 40.0                     # [T] Dupont yuvası 14 mm + kablo bükümü
USB_X = (38.0, 53.0)                  # [K] programlama USB-B'si, kartın sol (DC jak) kenarından
USB_H = 11.0                          # [DS-genel] USB-B yuvası yüksekliği
USB_CUT = (16.0, 15.0)                # arka duvar deliği (genişlik, yükseklik): metal fiş 12 x 11 + pay

# Panel yerleşimi (u: soldan, v: ön kenardan eğim boyunca, alt yüzeyde)
M, G = 12.0, 6.0
VF = (M, 150.0)                       # ön sıra
VR = (156.0, L - M)                   # arka sıra
cw3 = (W - 2 * M - 2 * G) / 3
CELLS = {
 "KAB": (M, M + 155.0, *VF), "POT": (W - M - 155.0, W - M, *VF),
 "BTN": (M, M + cw3, *VR), "LCD": (M + cw3 + G, M + 2 * cw3 + G, *VR), "SIM": (W - M - cw3, W - M, *VR),
}
LED_D = 8.0                           # [DS] LED yuvası, 4 mm MDF'de iyi oturuyor (tedarikçi notu)
def status_leds(cell):
    u0, u1, v0, v1 = CELLS[cell]
    if cell == "LCD": return []      # PCF2'nin 8 çıkışı = 4 modül x 2 LED; LCD'nin durum LED'i yok
    return [(u1 - 30.0, v1 - 12.0, "kırmızı"), (u1 - 14.0, v1 - 12.0, "yeşil")]
SIM_C, SIM_S = ((CELLS["SIM"][0] + CELLS["SIM"][1]) / 2, 215.0), 26.0
SIM_BTN = {"M": (0, 1), "K": (-1, 0), "S": (1, 0), "Y": (0, -1)}   # rehber: mavi üstte, kırmızı solda, sarı sağda, yeşil altta
R16_D = 16.0                          # [DS] delik Ø16
LCD_C = ((CELLS["LCD"][0] + CELLS["LCD"][1]) / 2, 215.0)
LCD_WIN = (78.0, 27.0); LCD_PCB = (98.0, 60.0); LCD_HOLES = (93.0, 55.0); LCD_HOLE_D = 2.7
LCD_T2 = 9.0                          # [DS] çizimde T2 = 9,0: metal çerçevenin PCB önünden yüksekliği -> PCB panelden 9 mm geride
ARC_C, ARC_D = (CELLS["BTN"][0] + 50.7, 217.0), 24.0   # [DS] Ø24
ARC_PIN = (17.0, 19.5, 4.0)            # [K-foto] kafanın altındaki 2 karşılıklı pim (~Ø3, merkezden ~18,5): radyal oluk r 16,5..19,5, genişlik 4 (kafa Ø44 örter)
STRIP = [(CELLS["BTN"][0] + 30.7, 173.0, "R"), (CELLS["BTN"][0] + 50.7, 173.0, "G"), (CELLS["BTN"][0] + 70.7, 173.0, "B")]   # şerit: düğmenin altında yatay
POT_C = ((CELLS["POT"][0] + CELLS["POT"][1]) / 2, 78.0)   # Simon gibi: P1 solda, P2 üstte, P3 sağda, onay altta
POTS = [(POT_C[0] - 38.0, POT_C[1]), (POT_C[0], POT_C[1] + 30.0), (POT_C[0] + 38.0, POT_C[1])]; POT_D = 7.2    # [DS] M7 diş
POT_TAB = (6.7, 9.1, 3.4)               # [DS] WH148 çizimi: dönme tırnağı milin 7,8 mm solunda, 2,8 mm yüksek -> yuva u: 6,7..9,1 mm, yükseklik 3,4
POT_SWEEP = 300.0                     # [DS] WH148 toplam dönüş 300° ±5
SUB_C, SUB_D = (POT_C[0], POT_C[1] - 40.0), 12.0    # [DS] PBS-33B Ø12
KAB_C = ((CELLS["KAB"][0] + CELLS["KAB"][1]) / 2, 80.0)
KAB_HOLE_U = (-40.0, 40.0)            # her kablonun iki yarısı bu iki sütundaki deliklerden çıkar, ortada Dupont uçları birleşir
KAB_HOLE_D = 3.5                      # jumper kablosu (~1,5 mm) rahat geçsin, Dupont başı geçmesin
FRAME_W, FRAME_H = 5.0, 4.0 
FRAME_W_LCD = 9.0                     # LCD çerçevesi daha geniş: M2,5 vida başlarını (u ±46,5) altındaki ceplerde örter
          # modül çerçeveleri (3D baskı): kenar genişliği, yükseklik
KAB_AREA = (100.0, 80.0)              # kablo yaylarının panel üstünde kapladığı alan (başka parça girmesin)
KAB_PITCH = 12.7                      # kablolar arası (5 delik)
NB_X = 13.0                           # ön köşe somun bloğu genişliği (x); vida bloğun ortasında
SCREW_UV = [(T + NB_X / 2, 14.0 / math.cos(TH)), (W - T - NB_X / 2, 14.0 / math.cos(TH))]  # panel ön vidaları (M3 havşa), modül çerçevelerinin dışında

# Arka duvar
GX12 = (300.0, 60.0)                  # (x, z) dış koordinat
GX12_D, GX12_FLAT = 12.0, 11.0        # [K] çift-D, düz-düz 11 mm
# Panel ana kartı (PAK): 70 x 90 pertinaks, LCD'nin arkasında 3D baskı taşıyıcı plakaya bağlı.
# Modül kabloları panel içinde kalır; menteşeden yalnızca EasyPIC jumperları geçer.
PAK_LEGS = [(116.3, 165.0), (116.3, 255.0), (223.7, 165.0), (223.7, 255.0)]   # modül hücreleri arasındaki boşlukta   # (u, v) ayak merkezleri
PAK_LEG_H = 35.0                      # panel altından plakaya
PAK_PLATE = (105.0, 160.0, 237.0, 260.0, 3.0)   # u0, v0, u1, v1, kalınlık
PAK_ENV_DEPTH = 32.0                  # plakanın altında: pertinaks + PCF'ler + jumper uçları
# Kaput çubuğu (sol ön köşede pim, uç panelin altındaki yuvaya)
PROP_PIVOT = (14.0, 50.0)             # (y, z) dünya
PROP_X = T + NB_X + 2.7 + 4.0         # çubuk ekseni x: sol ön bloğun hemen yanında, kart köşe yatağının solunda
PROP_D = 8.0                          # ahşap çubuk (kavela) Ø8
PROP_OPEN = 55.0                      # çubukla açık tutulan açı (derece)
PROP_SOCKET_V = 130.0                 # yuvanın panel üzerindeki yeri (v)
def panel_world(v, w, alpha=0.0):
    y = v * math.cos(TH) - w * math.sin(TH); z = ZB0 + v * math.sin(TH) + w * math.cos(TH)
    if alpha:
        a = -math.radians(alpha); dy, dz = y - HINGE_Y, z - HINGE_Z
        y, z = HINGE_Y + dy * math.cos(a) - dz * math.sin(a), HINGE_Z + dy * math.sin(a) + dz * math.cos(a)
    return y, z
_ty, _tz = panel_world(PROP_SOCKET_V, -7.0, PROP_OPEN)
PROP_LEN = math.hypot(_ty - PROP_PIVOT[0], _tz - PROP_PIVOT[1])   # pim merkezinden uç merkezine
