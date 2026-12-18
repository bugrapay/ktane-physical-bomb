import math, itertools, json, sys
import cadquery as cq
from params import *
import model as m

def vol(a, b):
    try: return a.intersect(b).val().Volume()
    except Exception: return 0.0
def bb(o): return o.val().BoundingBox()
def bbo(a, b, pad=0):
    A, B = bb(a), bb(b)
    return not (A.xmax + pad < B.xmin or B.xmax + pad < A.xmin or A.ymax + pad < B.ymin or B.ymax + pad < A.ymin or A.zmax + pad < B.zmin or B.zmax + pad < A.zmin)

rep = {"hata": [], "uyari": [], "bilgi": []}
MDF = m.mdf_parts(); ST = m.wood_strips(); PR = m.printed_parts_world(); DF = m.dummies_fixed(); DP = m.dummies_panel()
panel_closed = m.place_panel(MDF["panel"])
fixed = {k: v for k, v in MDF.items() if k != "panel"}; fixed.update(ST); fixed.update(PR); fixed.update(DF)

# 1) Her parça tek gövde mi (ders 5)
singles = dict(MDF); singles.update(ST); singles.update(PR)
for k, o in singles.items():
    n = len(o.solids().vals())
    (rep["hata"] if n != 1 else rep["bilgi"]).append(f"tek gövde: {k} -> {n}")

# 2) Sabit parçalar birbirine girmesin (beklenen temaslar hariç)
expected = {("easypic_kart", "easypic_parcalar"), ("somun_blogu_sol", "kaput_cubugu"), ("usb_fis", "arka"), ("gx12_ic", "arka"), ("pim_sol", "yan_sol"), ("pim_sag", "yan_sag")}
fk = list(fixed)
for a, b in itertools.combinations(fk, 2):
    if not bbo(fixed[a], fixed[b]): continue
    v = vol(fixed[a], fixed[b])
    if v > 1.0:
        key = tuple(sorted((a, b)))
        exp = any(set(key) == set(e) for e in expected) or (a.startswith("port_") and b == "easypic_parcalar") or (b.startswith("port_") and a == "easypic_parcalar")
        (rep["bilgi"] if exp else rep["hata"]).append(f"kesişim {a} x {b}: {v:.0f} mm3" + (" (beklenen)" if exp else ""))

# 3) Panel kapalıyken panel altı kuklalar
inside = m.interior_ok_box()
PB = m.panel_bottom_parts()
for k, o in PB.items():
    n = len(o.solids().vals())
    if n != 1: rep["hata"].append(f"tek gövde: {k} -> {n}")
# PAK ayakları/plakası diğer panel kuklalarıyla
for k, o in PB.items():
    for k2, o2 in DP.items():
        if k2 == "pak_kart_ve_kablolar" or (k.startswith("lcd_araligi") and k2 == "lcd"): continue
        if bbo(o, o2) and vol(o, o2) > 1.0: rep["hata"].append(f"panel altı: {k} x {k2}: {vol(o, o2):.0f} mm3")
DP.update({k: v for k, v in PB.items() if k.startswith(("pak", "arka_serit", "cubuk"))})
for k, o in DP.items():
    w = m.place_panel(o)
    out = w.val().Volume() - vol(w, inside)
    if out > 1.0: rep["hata"].append(f"{k} kutu iç hacminden taşıyor: {out:.0f} mm3")
    for f, fo in fixed.items():
        if bbo(w, fo):
            v = vol(w, fo)
            if v > 1.0: rep["hata"].append(f"panel kapalı: {k} x {f}: {v:.0f} mm3")
for a, b in itertools.combinations(DP, 2):
    if bbo(m.place_panel(DP[a]), m.place_panel(DP[b])):
        v = vol(DP[a], DP[b])
        if {a, b} in ({"pak_plakasi", "pak_kart_ve_kablolar"},) or ({a, b} & {"pak_plakasi"} and any(x.startswith("pak_ayagi") for x in (a, b))) : continue
        if {a, b} == {"lcd", "lcd_backpack_kablo"}: rep["bilgi"].append("lcd x backpack (beklenen: backpack LCD'nin arkasında)"); continue
        if v > 1.0: rep["hata"].append(f"panel parçaları çakışıyor: {a} x {b}: {v:.0f} mm3")
# Panelin kendisi sabit parçalarla
for f, fo in fixed.items():
    if bbo(panel_closed, fo):
        v = vol(panel_closed, fo)
        if v > 1.0: rep["hata"].append(f"panel x {f}: {v:.0f} mm3")

# 4) En yakın mesafeler (bilgi)
def mind(a, b):
    return a.val().distance(b.val()) if hasattr(a.val(), "distance") else None
for k in ["arcade", "pot_3", "lcd_backpack_kablo", "simon_Y", "onay", "kablo_karti", "pak_kart_ve_kablolar"]:
    w = m.place_panel(DP[k]); best = (1e9, "")
    for f in ["easypic_parcalar", "port_A_kablolar", "port_B_kablolar", "port_C_kablolar", "port_D_kablolar", "yan_sag", "on", "somun_blogu_sol"]:
        d = w.val().distance(fixed[f].val())
        if d < best[0]: best = (d, f)
    rep["bilgi"].append(f"en yakın: {k} -> {best[1]} {best[0]:.1f} mm")

# 4b) Kaput çubuğu: kullanılmazken tabanda (sabit), 55°'de panel altındaki parçalara çarpmasın
rod_s = m.prop_world(); fixed["kaput_cubugu"] = rod_s
for f, fo in list(fixed.items()):
    if f == "kaput_cubugu" or f.startswith("somun_blogu_sol") or f == "taban": continue
    if bbo(rod_s, fo) and vol(rod_s, fo) > 1.0: rep["hata"].append(f"kaput çubuğu (tabanda) x {f}: {vol(rod_s, fo):.0f} mm3")
rod_o = m.prop_world(PROP_OPEN)
for k, o in DP.items():
    w = m.place_panel(o, PROP_OPEN)
    if k == "cubuk_yuvasi": continue
    if bbo(rod_o, w) and vol(rod_o, w) > 1.0: rep["hata"].append(f"kaput çubuğu ({PROP_OPEN:.0f}°) x {k}")
for f in ["easypic_parcalar", "on", "yan_sol", "port_A_kablolar"]:
    if bbo(rod_o, fixed[f]) and vol(rod_o, fixed[f]) > 1.0: rep["hata"].append(f"kaput çubuğu ({PROP_OPEN:.0f}°) x {f}")
rep["bilgi"].append(f"kaput çubuğu: pimden uca {PROP_LEN:.0f} mm, panel {PROP_OPEN:.0f}° açık tutulur")
# 5) Panel açık (85°): panel ve altındakiler kutuya çarpmasın
for ang in (30, PROP_OPEN, 85):
    po = m.place_panel(MDF["panel"], ang)
    for f in ["yan_sol", "yan_sag", "arka", "on", "easypic_parcalar", "destek_sol", "destek_sag", "pim_sol", "pim_sag", "kaput_cubugu"]:
        if bbo(po, fixed[f]) and vol(po, fixed[f]) > 1.0: rep["hata"].append(f"açık {ang}°: panel x {f}")
    for k, o in DP.items():
        w = m.place_panel(o, ang)
        for f in ["yan_sol", "yan_sag", "arka", "on", "taban", "gx12_ic", "usb_fis", "destek_sol", "destek_sag", "pim_sol", "pim_sag", "easypic_parcalar"]:
            if bbo(w, fixed[f]) and vol(w, fixed[f]) > 1.0: rep["hata"].append(f"açık {ang}°: {k} x {f}")

# 5b) Arka şerit: 0..85° boyunca en arka noktası arka duvara 0,5 mm'den fazla yaklaşmasın; pim deliği yan duvar kenarından uzak
for ang in range(0, 90, 5):
    for k in ("arka_serit_sol", "arka_serit_sag"):
        ymax = m.place_panel(PB[k], ang).val().BoundingBox().ymax
        if ymax > D - T - 0.5: rep["hata"].append(f"{ang}°: {k} arka duvara {D - T - ymax:.2f} mm")
pin_edge = (ztop(HINGE_Y) - HINGE_Z) * math.cos(TH) - 1.7
rep["bilgi"].append(f"pim deliği kenarı ile yan duvar üst kenarı arası {pin_edge:.1f} mm; arka boşluk {REAR_CLR} mm")
if pin_edge < 4.0: rep["hata"].append("pim deliği yan duvar üst kenarına çok yakın")
# 5c) Montaj yolu: somunlar yan duvara yapışıkken panel (arka şeritle) yukarıdan düşey indirilebilmeli
for d in range(0, 45, 3):
    for sd in ("sol", "sag"):
        nut = m.pin_nut_world(sd)
        for k in ("arka_serit_sol", "arka_serit_sag"):
            w = m.place_panel(PB[k]).translate((0, 0, d))
            if bbo(w, nut) and vol(w, nut) > 0.05: rep["hata"].append(f"montaj: panel {d} mm yukarıdayken {k} {sd} somuna çarpıyor")
    pw_ = m.place_panel(MDF["panel"]).translate((0, 0, d))
    for sd in ("sol", "sag"):
        if bbo(pw_, m.pin_nut_world(sd)) and vol(pw_, m.pin_nut_world(sd)) > 0.05: rep["hata"].append(f"montaj: panel {d} mm'de {sd} somuna çarpıyor")
# 6) Panel delikleri: aralarında >= 3 mm malzeme, kenarlara >= 8 mm, yan duvar şeridine binmesin
cut, eng = m.panel_2d()
def shape(p):
    if p[0] == "circle": return ("c", p[1], p[2], p[3] / 2)
    if p[0] == "poly":
        xs = [q[0] for q in p[1]]; ys = [q[1] for q in p[1]]; return ("r", min(xs), min(ys), max(xs), max(ys))
    return ("r", p[1], p[2], p[3], p[4])
def dist(a, b):
    if a[0] == "c" and b[0] == "c": return math.hypot(a[1] - b[1], a[2] - b[2]) - a[3] - b[3]
    if a[0] == "r" and b[0] == "c": a, b = b, a
    if a[0] == "c" and b[0] == "r":
        dx = max(b[1] - a[1], 0, a[1] - b[3]); dy = max(b[2] - a[2], 0, a[2] - b[4]); return math.hypot(dx, dy) - a[3]
    dx = max(b[1] - a[3], 0, a[1] - b[3]); dy = max(b[2] - a[4], 0, a[2] - b[4]); return math.hypot(dx, dy)
holes = [shape(p) for p in cut[1:]]
for a, b in itertools.combinations(holes, 2):
    d = dist(a, b)
    if d < 3.0: rep["hata"].append(f"panel delikleri çok yakın ({d:.1f} mm): {a} {b}")
for h in holes:
    if h[0] == "c": u0, v0, u1, v1 = h[1] - h[3], h[2] - h[3], h[1] + h[3], h[2] + h[3]
    else: u0, v0, u1, v1 = h[1:]
    lim = 4.0 if h[0] == "c" and any(abs(h[1] - a) < 0.01 and abs(h[2] - b) < 0.01 for a, b in SCREW_UV) else 5.0
    if min(u0 - PANEL_U[0], v0, PANEL_U[1] - u1, L - v1) < lim: rep["hata"].append(f"delik panel kenarına çok yakın: {h}")
# baş/flanş çakışmaları (panel üstü): Simon başı Ø18.4, arcade Ø44, knob Ø27, LED tutucu flanşı ~Ø11, PBS-33B başı Ø17.5
heads = [("simon_" + k, SIM_C[0] + du * SIM_S, SIM_C[1] + dv * SIM_S, 18.4) for k, (du, dv) in SIM_BTN.items()]
heads += [("arcade", *ARC_C, 44.0), ("onay", *SUB_C, 17.5)] + [(f"kadran{i+1}", u, v, 44.0) for i, (u, v) in enumerate(POTS)]
heads += [(f"P{i+1}_yazi", u, v + 30, 9.0) for i, (u, v) in enumerate(POTS)] + [("ONAY_yazi", SUB_C[0], SUB_C[1] - 14, 6.0)]
# çerçeve bandı: her baş, kendi hücresinin iç kenarından en az 1 mm içeride kalmalı
def cell_of(u, v):
    for cn, (a0, a1, b0, b1) in CELLS.items():
        if a0 <= u <= a1 and b0 <= v <= b1: return cn
heads += [(f"led_{c}_{r}", u, v, 11.0) for c in CELLS if c != "LCD" for (u, v, r) in status_leds(c)] + [(f"serit_{r}", u, v, 11.0) for (u, v, r) in STRIP]
for h in heads:
    cn = cell_of(h[1], h[2])
    if not cn: rep["hata"].append(f"{h[0]} hiçbir modül hücresinde değil"); continue
    a0, a1, b0, b1 = CELLS[cn]; r = h[3] / 2
    gap = min(h[1] - r - (a0 + FRAME_W), (a1 - FRAME_W) - (h[1] + r), h[2] - r - (b0 + FRAME_W), (b1 - FRAME_W) - (h[2] + r))
    if gap < 1.0: rep["hata"].append(f"{h[0]} {cn} çerçevesine çok yakın ({gap:.1f} mm)")
cu_, cv_ = LCD_C
hw = (CELLS["LCD"][1] - CELLS["LCD"][0]) / 2; hh = (CELLS["LCD"][3] - CELLS["LCD"][2]) / 2
if (LCD_WIN[0] / 2 + FRAME_W_LCD + 1 > hw) or (LCD_WIN[1] / 2 + FRAME_W_LCD + 1 > hh):
    rep["hata"].append("LCD penceresi çerçeveye giriyor")
# LCD M2,5 vida başları (Ø5) LCD çerçevesinin altında tamamen örtülmeli (çerçevede cep var), ya da tamamen açıkta kalmalı
for sx in (-1, 1):
    hu = LCD_HOLES[0] / 2; hv = LCD_HOLES[1] / 2
    covered_u = (hu - 2.5 >= hw - FRAME_W_LCD) and (hu + 3.0 <= hw)
    covered_v = (hv - 2.5 >= hh - FRAME_W_LCD) and (hv + 3.0 <= hh)
    if not (covered_u or covered_v): rep["hata"].append("LCD vida başı çerçeve bandının kenarına denk geliyor")
    if hu + 3.0 > hw or hv + 3.0 > hh: rep["hata"].append("LCD vida cebi çerçeve dışına taşıyor")
# Arcade pim olukları kafanın (Ø44) altında kalmalı, Ø24 deliğe 2 mm'den yakın olmamalı
if ARC_PIN[1] + ARC_PIN[2] / 2 > 44.0 / 2 - 0.5: rep["hata"].append("arcade pim oluğu kafanın dışına taşıyor")
if ARC_PIN[0] - ARC_PIN[2] / 2 - ARC_D / 2 < 2.0: rep["hata"].append("arcade pim oluğu ana deliğe çok yakın")
# Tüm vida/somun başlarının üstü: panel üstündeki vida delikleri bir çerçeve bandına denk gelirse çerçevede çentik olmalı
PT_ = m.panel_top_parts()
for (u, v) in list(SCREW_UV) + list(PAK_LEGS):
    head = m.cyl(u, v, T, 6.0, FRAME_H)
    for k, o in PT_.items():
        if bbo(head, o) and vol(head, o) > 0.5: rep["hata"].append(f"panel vidası ({u:.0f},{v:.0f}) başı {k} altında kalıyor")
PT = m.panel_top_parts()
for k, o in PT.items():
    n = len(o.solids().vals())
    if n != 1: rep["hata"].append(f"tek gövde: {k} -> {n}")
    bb_ = o.val().BoundingBox(); rep["bilgi"].append(f"{k}: {bb_.xlen:.0f} x {bb_.ylen:.0f} mm")
ku, kv = KAB_C
bez = (ku - KAB_AREA[0] / 2, kv - KAB_AREA[1] / 2, ku + KAB_AREA[0] / 2, kv + KAB_AREA[1] / 2)
for a, b in itertools.combinations(heads, 2):
    d = math.hypot(a[1] - b[1], a[2] - b[2]) - (a[3] + b[3]) / 2
    if d < 2.0: rep["hata"].append(f"panel üstü başlar çakışıyor ({d:.1f} mm): {a[0]} {b[0]}")
for h in heads:
    d = dist(("c", h[1], h[2], h[3] / 2), ("r", *bez))
    if d < 2.0: rep["hata"].append(f"{h[0]} kablo alanına çok yakın ({d:.1f})")
for (u, v) in SCREW_UV:
    if dist(("c", u, v, 3.5), ("r", *bez)) < 1.0: rep["hata"].append("ön vida kablo alanına giriyor")
# LCD PCB başka deliğe binmesin (alt yüz)
cu, cv = LCD_C
rep["bilgi"].append(f"panel eğimi {TH*180/math.pi:.1f}°, panel boyu {L:.1f} mm")

# 7) Tornavida yolu: ön vidalar ve kart vidaları dikey, üstünde engel yok (panel açıkken)
for i, (hx, hy) in enumerate(HOLES):
    shaft = m.cyl(EPX0 + hx, EPY0 + hy, EP_ZT, 8, 200)
    for f, fo in fixed.items():
        if f in ("easypic_kart", "easypic_parcalar", "taban") or f.startswith("tutma_ayagi") or f.startswith("silikon"): continue
        if bbo(shaft, fo) and vol(shaft, fo) > 1.0: rep["hata"].append(f"kart vidası {i+1}: tornavida yolu {f} ile kesişiyor")
json.dump(rep, open("checks.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("HATA:", len(rep["hata"])); [print(" -", x) for x in rep["hata"]]
print("UYARI:", len(rep["uyari"])); [print(" -", x) for x in rep["uyari"]]
print("BİLGİ:"); [print(" -", x) for x in rep["bilgi"] if not x.startswith("tek gövde")]
print("tek gövde:", all("-> 1" in x for x in rep["bilgi"] if x.startswith("tek gövde")))
