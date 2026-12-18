import math, json
import cadquery as cq
from params import *

DEG = 180 / math.pi
# ---------------- 2D tanımlar (tek kaynak: DXF ve 3D buradan) ----------------
def dd_pts(cx, cy, d, flat, n=48):
    r = d / 2; h = flat / 2; pts = []
    for i in range(n):
        a = 2 * math.pi * i / n; x, y = r * math.cos(a), r * math.sin(a)
        x = max(-h, min(h, x)); pts.append((cx + x, cy + y))
    return pts

def pot_scale():
    """Firmware ile aynı bölmeler: zone = ADC / 103 (0..9), pot 300° döner (WH148).
    Açı: 0 = yukarı (arka), saat yönü pozitif. Tik = bölme sınırı, sayı = bölme ortası."""
    out = []
    ang = lambda adc: -POT_SWEEP / 2 + POT_SWEEP * adc / 1023.0
    for k in range(10):
        lo, hi = 103 * k, min(103 * k + 102, 1023)
        out.append((ang(lo), "tik", None))
        out.append((ang((lo + hi) / 2), "sayi", str(k)))
    out.append((ang(1023), "tik", None))
    return out

def panel_2d():
    cut, eng = [("rect", PANEL_U[0], 0, PANEL_U[1], L)], []
    for c, (u0, u1, v0, v1) in CELLS.items():
        eng.append(("frame", u0, v0, u1, v1))
        for (u, v, _) in status_leds(c): cut.append(("circle", u, v, LED_D))
    for k, (du, dv) in SIM_BTN.items(): cut.append(("circle", SIM_C[0] + du * SIM_S, SIM_C[1] + dv * SIM_S, R16_D))
    cu, cv = LCD_C
    cut.append(("rect", cu - LCD_WIN[0] / 2, cv - LCD_WIN[1] / 2, cu + LCD_WIN[0] / 2, cv + LCD_WIN[1] / 2))
    for sx in (-1, 1):
        for sy in (-1, 1): cut.append(("circle", cu + sx * LCD_HOLES[0] / 2, cv + sy * LCD_HOLES[1] / 2, LCD_HOLE_D))
    cut.append(("circle", *ARC_C, ARC_D))
    r0, r1, sw = ARC_PIN                   # pim olukları: sağda ve solda radyal (obround)
    for sg in (-1, 1):
        pts = []
        for a in range(90, 271, 15): pts.append((ARC_C[0] + sg * r0 + sw / 2 * math.cos(math.radians(a)) * sg, ARC_C[1] + sw / 2 * math.sin(math.radians(a))))
        for a in range(-90, 91, 15): pts.append((ARC_C[0] + sg * r1 + sw / 2 * math.cos(math.radians(a)) * sg, ARC_C[1] + sw / 2 * math.sin(math.radians(a)) * sg * sg))
        cut.append(("poly", pts))
    for (u, v, _) in STRIP: cut.append(("circle", u, v, LED_D))
    for i, (u, v) in enumerate(POTS):
        cut.append(("circle", u, v, POT_D)); eng.append(("text", u, v + 30, 5, f"P{i + 1}"))
        t0, t1, th = POT_TAB      # tırnak yuvası: ayaklar aşağıda (öne) iken milin solunda
        cut.append(("rect", u - t1, v - th / 2, u - t0, v + th / 2))
        for a, kind, txt in pot_scale():
            ar = math.radians(a)
            if kind == "tik":
                eng.append(("line", u + 15.0 * math.sin(ar), v + 15.0 * math.cos(ar), u + 17.5 * math.sin(ar), v + 17.5 * math.cos(ar)))
            else:
                eng.append(("text", u + 19.8 * math.sin(ar), v + 19.8 * math.cos(ar), 3.5, txt))
    cut.append(("circle", *SUB_C, SUB_D)); eng.append(("text", SUB_C[0], SUB_C[1] - 14, 4, "ONAY"))
    ku, kv = KAB_C
    for i in range(6):                     # kablo 1 en üstte (arka tarafa yakın)
        v = kv + (2.5 - i) * KAB_PITCH
        for du in KAB_HOLE_U: cut.append(("circle", ku + du, v, KAB_HOLE_D))
    for (u, v) in SCREW_UV: cut.append(("circle", u, v, 3.4))
    for (u, v) in PAK_LEGS: cut.append(("circle", u, v, 3.4))
    return cut, eng

# ---------------- Parmak geçme ----------------
FINGER = 20.0   # hedef diş genişliği
def segs(a, b):
    """[a, b] aralığını tek sayıda eşit dişe böler. (s0, s1, cift) -> cift=True olan dişler 'birinci' parçanın."""
    n = max(3, int(round((b - a) / FINGER)));  n += (n % 2 == 0)
    w = (b - a) / n
    return [(a + i * w, a + (i + 1) * w, i % 2 == 0) for i in range(n)]
SEG_YAN_TABAN = segs(T, D - T)            # yan duvar ↔ taban (y): çiftler TABANIN (köşeler bütün kalsın), tekler duvarın dişi
SEG_ONARKA_TABAN = segs(T, W - T)         # ön/arka ↔ taban (x): aynı kural
SEG_ON_KOLON = segs(0, ZB0 - T)           # yan ↔ ön köşe (z - T): çiftler yan duvarın
SEG_ARKA_KOLON = segs(0, REAR_TOP - T)    # yan ↔ arka köşe

def edge(p0, p1, segments, owner_even, off_owner, off_other):
    """p0 -> p1 düz kenar (eksene paralel). Kenar boyunca t (p0'dan, kenar koordinatında) segment aralığında,
    segment sahibine göre kenara dik ofset uygular. off_*: (dx, dy). Segment dışı: ofset 0. Noktaları döndürür."""
    (x0, y0), (x1, y1) = p0, p1
    horiz = abs(y1 - y0) < 1e-9
    sgn = 1 if (x1 - x0 if horiz else y1 - y0) > 0 else -1
    pts = [p0]
    ss = segments if sgn > 0 else [(b, a, e) for a, b, e in reversed(segments)]
    for a, b, ev in ss:
        mine = (ev == owner_even)
        dx, dy = off_owner if mine else off_other
        if horiz: pts += [(a, y0), (a + 0 * dx, y0 + dy), (b, y0 + dy), (b, y0)]
        else: pts += [(x0, a), (x0 + dx, a), (x0 + dx, b), (x0, b)]
    pts.append(p1)
    out = []
    for p in pts:                         # ardışık tekrarları ve aynı doğrudaki ara noktaları at
        p = (round(p[0], 4), round(p[1], 4))
        if out and p == out[-1]: continue
        if len(out) >= 2:
            (ax, ay), (bx, by) = out[-2], out[-1]
            if abs((bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)) < 1e-6: out[-1] = p; continue
        out.append(p)
    return out

def chain(*edges):
    pts = []
    for e in edges:
        for p in e:
            if not pts or (round(p[0], 4), round(p[1], 4)) != pts[-1]: pts.append((round(p[0], 4), round(p[1], 4)))
    if pts[0] == pts[-1]: pts.pop()
    return pts

def base_2d():
    # taban: duvar dişlerinin geldiği yerlerde kenardan T kadar içeri oyuk; köşe küpleri tabanın
    E1 = edge((0, 0), (W, 0), SEG_ONARKA_TABAN, True, (0, 0), (0, T))         # ön kenar
    E2 = edge((W, 0), (W, D), SEG_YAN_TABAN, True, (0, 0), (-T, 0))           # sağ kenar
    E3 = edge((W, D), (0, D), SEG_ONARKA_TABAN, True, (0, 0), (0, -T))        # arka kenar
    E4 = edge((0, D), (0, 0), SEG_YAN_TABAN, True, (0, 0), (T, 0))            # sol kenar
    cut = [("poly", chain(E1, E2, E3, E4))]
    for hx, hy in HOLES: cut.append(("circle", EPX0 + hx, EPY0 + hy, 3.4))
    eng = [("frame", EPX0, EPY0, EPX0 + EPW, EPY0 + EPD)]     # kart yeri (kazıma, köşe yataklarını hizalamak için)
    return cut, eng

def side_2d(side="sol"):
    """(y, z) düzleminde, z taban üstünden; İÇ yüzden bakış (kazıma iç yüze). Sol duvarda y sağa artar,
    sağ duvar içeriden bakınca bunun aynasıdır. Üst kenar panel üst yüzü hizasında; pim deliği arka üst köşede.
    Kazıma: destek çıtasının yeri (çıta bu dörtgenin içine yapışır) ve duvar adı."""
    c, s_ = math.cos(TH), math.sin(TH)
    def wp(v, w): return (v * c - w * s_, ZB0 + v * s_ + w * c - T)
    q = [wp(SUP_V[0], 0), wp(SUP_V[1], 0), wp(SUP_V[1], -SUP_H), wp(SUP_V[0], -SUP_H)]
    eng = [("line", *q[i], *q[(i + 1) % 4]) for i in range(4)]
    eng.append(("text", D / 2, 45.0, 6, ("SOL" if side == "sol" else "SAG") + " DUVAR - IC YUZ"))
    eng.append(("text", D / 2, 35.0, 4, "DESTEK CITASI EGIK CIZGININ ICINE"))
    E1 = edge((0, 0), (D, 0), SEG_YAN_TABAN, True, (0, 0), (0, -T))                       # alt: dişler tabana iner
    E2 = edge((D, 0), (D, REAR_TOP - T), SEG_ARKA_KOLON, True, (0, 0), (-T, 0))            # arka köşe: arka duvarın dişleri için oyuk
    E3 = [(D, REAR_TOP - T), (D, ztop(D) - T), (0, ztop(0) - T), (0, ZB0 - T)]
    E4 = edge((0, ZB0 - T), (0, 0), SEG_ON_KOLON, True, (0, 0), (T, 0))                    # ön köşe
    cut = [("poly", chain(E1, E2, E3, E4)), ("circle", HINGE_Y, HINGE_Z - T, 3.4)]
    if side == "sag":
        mx = lambda y: D - y
        cut = [("poly", [(mx(y), z) for y, z in cut[0][1]]), ("circle", mx(HINGE_Y), HINGE_Z - T, 3.4)]
        eng = [("line", mx(e[1]), e[2], mx(e[3]), e[4]) if e[0] == "line" else ("text", mx(e[1]), e[2], e[3], e[4]) for e in eng]
    return cut, eng

def test_joint_2d(part):
    """Geçme deneme parçası (60 x 40): A'nın dişleri B'nin oyuklarına girer. Kerf/sıkılık denemesi için."""
    sg = segs(0, 60.0)
    if part == "A": e = edge((0, 0), (60, 0), sg, True, (0, -T), (0, 0))
    else: e = edge((0, 0), (60, 0), sg, True, (0, T), (0, 0))
    return [("poly", chain(e, [(60, 0), (60, 40), (0, 40)]))], [("text", 30, 22, 12, part)]

def support_2d():   # yan destek çıtası (MDF): panelin yan kenarı bunun üstüne oturur
    return [("rect", 0, 0, SUP_V[1] - SUP_V[0], SUP_H)], []

def wall_x_outline(H):
    """Ön/arka duvar (yerel x = dünya x - T, z = dünya z - T): alt dişler tabana, yan dişler yan duvarlara."""
    Wf = W - 2 * T
    sb = [(a - T, b - T, e) for a, b, e in SEG_ONARKA_TABAN]
    sk = SEG_ON_KOLON if H == ZB0 - T else SEG_ARKA_KOLON
    E1 = edge((0, 0), (Wf, 0), sb, True, (0, 0), (0, -T))
    E2 = edge((Wf, 0), (Wf, H), sk, True, (0, 0), (T, 0))
    E3 = [(Wf, H), (0, H)]
    E4 = edge((0, H), (0, 0), sk, True, (0, 0), (-T, 0))
    return ("poly", chain(E1, E2, E3, E4))

def front_2d():
    return [wall_x_outline(ZB0 - T)], []

def rear_2d():   # dış yüzden bakış: x soldan sağa (oyuncu tarafıyla aynı yön, arkadan bakınca ayna olur)
    hr = REAR_TOP - T
    usb_cx = EPX0 + (USB_X[0] + USB_X[1]) / 2 - T
    usb_cz = EP_ZT + USB_H / 2 - T
    cut = [wall_x_outline(hr),
           ("rect", usb_cx - USB_CUT[0] / 2, usb_cz - USB_CUT[1] / 2, usb_cx + USB_CUT[0] / 2, usb_cz + USB_CUT[1] / 2),
           ("poly", dd_pts(GX12[0] - T, GX12[1] - T, GX12_D, GX12_FLAT))]
    eng = [("text", usb_cx, usb_cz + 14, 5, "USB 5V"), ("text", GX12[0] - T, GX12[1] - T + 14, 5, "Pi")]
    return cut, eng

SUP_V = (30.0, L - STRIP_FL - 4.0)    # destek çıtasının panel boyunca kapladığı aralık (ön somun bloğundan arka şeride kadar)
PARTS2D = {"panel": panel_2d, "taban": base_2d, "yan_sol": lambda: side_2d("sol"), "yan_sag": lambda: side_2d("sag"), "on": front_2d, "arka": rear_2d}

def solid_from_2d(prims, th):
    outer = prims[0]
    if outer[0] == "rect": s = cq.Workplane("XY").moveTo(outer[1], outer[2]).rect(outer[3] - outer[1], outer[4] - outer[2], centered=False).extrude(th)
    else: s = cq.Workplane("XY").polyline(outer[1]).close().extrude(th)
    for p in prims[1:]:
        if p[0] == "circle": h = cq.Workplane("XY").center(p[1], p[2]).circle(p[3] / 2).extrude(th)
        elif p[0] == "rect": h = cq.Workplane("XY").moveTo(p[1], p[2]).rect(p[3] - p[1], p[4] - p[2], centered=False).extrude(th)
        else: h = cq.Workplane("XY").polyline(p[1]).close().extrude(th)
        s = s.cut(h)
    return s

# ---------------- Yerleştirme ----------------
def place_panel(obj, alpha=0.0):
    """panel yerel (u, v, w) -> dünya. alpha: açılma açısı (derece, ön kenar yukarı)."""
    o = obj.rotate((0, 0, 0), (1, 0, 0), TH * DEG).translate((0, 0, ZB0))
    if alpha:
        o = o.rotate((0, HINGE_Y, HINGE_Z), (1, HINGE_Y, HINGE_Z), -alpha)   # içerideki pim menteşe ekseni
    return o

def box(x0, y0, z0, x1, y1, z1): return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
def teardrop_x(cy, cz, r, length, x0=0.0):
    """x yönünde yatay delik (baskıda yukarısı +z): damla kesit, tepesi 45° -> destek gerekmez, sarkmaz."""
    pts = [(cy + r * math.cos(math.radians(a)), cz + r * math.sin(math.radians(a))) for a in range(135, 406, 15)]
    pts.append((cy, cz + r * math.sqrt(2)))
    return cq.Workplane("YZ").polyline(pts).close().extrude(length).translate((x0, 0, 0))

def cyl(cx, cy, z0, d, h): return cq.Workplane("XY").center(cx, cy).circle(d / 2).extrude(h).translate((0, 0, z0))

def mdf_parts():
    P = {}
    P["taban"] = solid_from_2d(base_2d()[0], T)
    s = solid_from_2d(side_2d()[0], T)          # XY'de (y,z); dünyaya çevir
    s = s.rotate((0, 0, 0), (1, 0, 0), 90).rotate((0, 0, 0), (0, 0, 1), 90)   # x->y, y->z, z->-x
    P["yan_sol"] = s.translate((0, 0, T)); P["yan_sag"] = s.translate((W - T, 0, T))
    f = solid_from_2d(front_2d()[0], T).rotate((0, 0, 0), (1, 0, 0), 90)       # z->-y
    P["on"] = f.translate((T, T, T))
    r = solid_from_2d(rear_2d()[0], T).rotate((0, 0, 0), (1, 0, 0), 90)
    P["arka"] = r.translate((T, D, T))
    P["panel"] = solid_from_2d(panel_2d()[0], T)   # yerel; place_panel ile
    sup = box(0, SUP_V[0], -SUP_H, T, SUP_V[1], 0)    # panel yerel: u 0..T, v, w<0
    P["destek_sol"] = place_panel(sup.translate((T, 0, 0)))
    P["destek_sag"] = place_panel(sup.translate((W - 2 * T, 0, 0)))
    return P

def wood_strips():
    return {}      # parmak geçmeli kutuda çıta yok
    S = {}
    a = 12.0
    S["cita_on_sol"] = box(T, T, T, T + a, T + a, PROP_PIVOT[1] - 12)    # üstünde kaput çubuğu pimli blok var
    S["cita_on_sag"] = box(W - T - a, T, T, W - T, T + a, zb(T) - 26)
    S["cita_ark_sol"] = box(T, D - T - a, T, T + a, D - T, REAR_TOP - ARC_R - 6)    # arka şeridin dönme alanının altında biter
    S["cita_ark_sag"] = box(W - T - a, D - T - a, T, W - T, D - T, REAR_TOP - ARC_R - 6)
    S["cita_tab_on"] = box(T + a, T, T, W - T - a, T + a, T + a)
    S["cita_tab_sol"] = box(T, T + a, T, T + a, D - T - a, T + a)
    S["cita_tab_sag"] = box(W - T - a, T + a, T, W - T, D - T - a, T + a)
    return S

# ---------------- 3D baskı parçaları ----------------
def corner_locator(back=False):
    """Kart köşesine oturan yatak (yerel: köşe orijinde, kart +x,+y yönünde).
    back=True: arka köşeler için yalnızca yan kol (kartın arkasında arka duvara 3 mm var, duvar dayanak olur)."""
    t, arm, h = 3.0, 22.0, (EP_ZT + 2.0) - T
    if back:
        o = cq.Workplane("XY").polyline([(-CLR - t, -CLR), (-CLR, -CLR), (-CLR, arm), (-CLR - t, arm)]).close().extrude(h)
    else:
        o = cq.Workplane("XY").polyline([(-CLR - t, -CLR - t), (arm, -CLR - t), (arm, -CLR), (-CLR, -CLR), (-CLR, arm), (-CLR - t, arm)]).close().extrude(h)
    return o.edges("|Z").fillet(0.4)

def standoff():
    return cq.Workplane("XY").circle(4.0).circle(1.7).extrude(FOOT - 0.3)

def nut_block(mirror=False, pivot=False):
    """Ön köşe somun bloğu: üst yüzü panel eğiminde, M3 somun yuvası yandan.
    pivot=True (sol): aşağı uzar ve kaput çubuğunun pim deliğini (x yönünde) taşır."""
    s = 20.0; h0 = zb(T) - T          # tabandan panelin altına kadar (çıta yok); duvarların köşesine yapışır
    prof = [(0, 0), (s, 0), (s, h0 + s * math.tan(TH)), (0, h0)]   # (y, z) yerel
    o = cq.Workplane("YZ").polyline(prof).close().extrude(NB_X)
    hole = cq.Workplane("XY").center(NB_X / 2, 10).circle(1.7).extrude(400)
    nut = cq.Workplane("XY").box(5.9, 20, 2.8, centered=(True, False, True)).translate((NB_X / 2, 10, h0 - 8))
    o = o.cut(hole).cut(nut)
    if pivot:   # pim deliği: dünya (y, z) = PROP_PIVOT; blok tabanı z = PROP_PIVOT z - 10
        o = o.cut(teardrop_x(PROP_PIVOT[0] - T, PROP_PIVOT[1] - T, 1.4, 11.0, NB_X - 11.0))   # Ø2,8 kör kılavuz: M3x20 çubuk tarafından vidalanır
    return o.mirror("YZ") if mirror else o

def cell_frame(cell):
    """Modülü çevreleyen 3D baskı çerçeve (panel yerel koordinatta, panelin üstünde). Panel vidalarının üstü açık kalır."""
    u0, u1, v0, v1 = CELLS[cell]
    fw = FRAME_W_LCD if cell == "LCD" else FRAME_W
    o = (cq.Workplane("XY").box(u1 - u0, v1 - v0, FRAME_H, centered=False).translate((u0, v0, T)).edges("|Z").fillet(3))
    inner = (cq.Workplane("XY").box(u1 - u0 - 2 * fw, v1 - v0 - 2 * fw, FRAME_H, centered=False)
             .translate((u0 + fw, v0 + fw, T)).edges("|Z").fillet(1.5))
    o = o.cut(inner)
    if cell == "LCD":   # alt yüzde M2,5 vida başı cepleri (Ø6, 2,5 derin); baskıda kısa köprü
        cu, cv = LCD_C
        for sx in (-1, 1):
            for sy in (-1, 1):
                o = o.cut(cq.Workplane("XY").center(cu + sx * LCD_HOLES[0] / 2, cv + sy * LCD_HOLES[1] / 2).circle(3.0).extrude(2.5).translate((0, 0, T)))
    for (u, v) in list(SCREW_UV) + list(PAK_LEGS):
        o = o.cut(cq.Workplane("XY").center(u, v).circle(3.5).extrude(FRAME_H).translate((0, 0, T)))
    return o

def hinge_local():
    """Menteşe ekseninin panel yerel (v, w) koordinatı."""
    return HINGE_VW

def rear_strip(side):
    """Arka şerit yarısı (panel yerel). Panelin arka kenarına ve altına yapışır; arka yüzü eksen merkezli yay,
    üst yüzü panel üstüyle aynı hizada. Yan duvara bakan ucunda pim deliği (Ø3,4, serbest döner) ve
    duvara yapışık somun için Ø8 x 3 cep. side: 'sol' / 'sag'."""
    vp, wp = HINGE_VW
    u0, u1 = (PANEL_U[0], W / 2 - 0.25) if side == "sol" else (W / 2 + 0.25, PANEL_U[1])
    # alt yüz düz (baskıda tablaya gelir), alt çeyrek 45° pah (destek gerekmez, yayın içinde kalır), üst çeyrek yay
    c45 = ARC_R * math.sqrt(0.5)
    prof = (cq.Workplane("YZ").moveTo(L - STRIP_FL, wp - ARC_R).lineTo(L - STRIP_FL, 0).lineTo(L, 0).lineTo(L, T).lineTo(vp, T)
            .threePointArc((vp + c45, wp + c45), (vp + ARC_R, wp)).lineTo(vp, wp - ARC_R).close())
    o = prof.extrude(u1 - u0).translate((u0, 0, 0))
    end = u0 if side == "sol" else u1
    hx0 = end if side == "sol" else end - 14.0
    px0 = end if side == "sol" else end - 3.0
    o = o.cut(teardrop_x(vp, wp, 1.7, 14.0, hx0)).cut(teardrop_x(vp, wp, 4.0, 3.0, px0))
    # somun cebi aşağı açık: panel yukarıdan indirilirken duvara yapışık somun bu kanaldan cebe girer (dünya düşeyi yönünde)
    dv, dw = -math.sin(TH), -math.cos(TH)
    ln = 20.0
    ch = (cq.Workplane("YZ").polyline([(vp - 4.0 * dw * -1 * 0 + (-dw) * 4.0, wp + dv * 4.0), (vp - (-dw) * 4.0, wp - dv * 4.0),
                                         (vp - (-dw) * 4.0 + dv * ln, wp - dv * 4.0 + dw * ln), (vp + (-dw) * 4.0 + dv * ln, wp + dv * 4.0 + dw * ln)])
          .close().extrude(3.0).translate((px0, 0, 0)))
    o = o.cut(ch)
    # ortada iki yarıyı birleştiren dil (sol yarıda) / oluk (sağ yarıda); alt yüzden başlar -> tablada destek gerekmez
    wb = wp - ARC_R
    if side == "sol":
        o = o.union(cq.Workplane("XY").box(10.0, 8.0, 5.0, centered=False).translate((u1, L - 9.0, wb)))
    else:
        c = SLOT_CLR
        o = o.cut(cq.Workplane("XY").box(10.5 + 0.5, 8.0 + 2 * c, 5.0 + c, centered=False).translate((u0 - 0.5, L - 9.0 - c, wb)))
    return o

def pin_nut_world(side):
    x0, sgn = (0.0, 1) if side == "sol" else (W, -1)
    return cq.Workplane("YZ").center(HINGE_Y, HINGE_Z).polygon(6, 6.35).extrude(2.4 * sgn).translate((x0 + sgn * T, 0, 0))

def pin_world(side):
    """M3x16 havşa cıvata + yan duvarın iç yüzüne yapışık somun (sabit)."""
    x0, sgn = (0.0, 1) if side == "sol" else (W, -1)
    bolt = cq.Workplane("YZ").center(HINGE_Y, HINGE_Z).circle(1.5).extrude(16.0 * sgn).translate((x0, 0, 0))
    nut = cq.Workplane("YZ").center(HINGE_Y, HINGE_Z).polygon(6, 6.35).extrude(2.4 * sgn).translate((x0 + sgn * T, 0, 0))
    return bolt.union(nut)

def prop_socket():
    """Panelin altına yapışan çubuk yuvası (panel yerel). Huni: ağzı Ø17 (aşağıda), dibi Ø8."""
    o = cq.Workplane("XY").circle(11.0).extrude(-10.0)
    cone = cq.Solid.makeCone(8.5, 4.0, 8.0, pnt=cq.Vector(0, 0, -10.0), dir=cq.Vector(0, 0, 1))
    return o.cut(cq.Workplane().add(cone)).translate((PROP_X, PROP_SOCKET_V, 0))

PROP_A, PROP_B, LAP = 8.0, 10.0, 30.0    # baskı çubuk kesiti: x yönünde 8 (pim ekseni), panel düzleminde 10; ortada 30 mm bindirme

def prop_bar(length):
    """Çubuk yerel: +Y boyunca, iki uç merkezi (0,0,0) ve (0,length,0); uçlar yarım daire (plan görünüşte), Ø3,4 delik."""
    bar = cq.Workplane("XY").box(PROP_A, length, PROP_B, centered=(True, False, True))
    for yy in (0, length):
        bar = bar.union(cq.Workplane("YZ").center(yy, 0).circle(PROP_B / 2).extrude(PROP_A).translate((-PROP_A / 2, 0, 0)))
    return bar

def prop_half():
    """Çubuğun yarısı (iki kez basılır). Baskı yönü: 8 mm kalınlık dikey. Bir uçta pim deliği (dikey), diğer uçta
    yarı kalınlıkta bindirme; ikinci yarı ters çevrilip bindirmeler üst üste yapıştırılır."""
    hl = PROP_LEN / 2 + LAP / 2
    o = cq.Workplane("XY").box(PROP_B, hl, PROP_A, centered=(True, False, False))
    o = o.union(cq.Workplane("XY").circle(PROP_B / 2).extrude(PROP_A))
    o = o.cut(cq.Workplane("XY").circle(1.7).extrude(PROP_A))
    o = o.cut(cq.Workplane("XY").box(PROP_B, LAP, PROP_A / 2, centered=(True, False, False)).translate((0, hl - LAP, PROP_A / 2)))
    return o

def prop_world(alpha=None):
    """Çubuk dünya koordinatında. alpha=None: kullanılmıyor, tabana yaslı."""
    py, pz = PROP_PIVOT
    if alpha is None:
        dz = (T + PROP_B / 2) - pz; dy = math.sqrt(PROP_LEN ** 2 - dz ** 2)
        ty, tz = py + dy, pz + dz
    else:
        ty, tz = panel_world(PROP_SOCKET_V, -7.0, alpha)
    ang = math.degrees(math.atan2(tz - pz, ty - py))
    return prop_bar(PROP_LEN).rotate((0, 0, 0), (1, 0, 0), ang).translate((PROP_X, py, pz))

def lcd_spacer():
    return cq.Workplane("XY").circle(3.0).circle(1.45).extrude(LCD_T2)

def printed_parts_world():
    P = {}
    # ön köşeler L, arka köşeler tek kol (kol kartın yan kenarı boyunca öne uzanır)
    P["kose_yatagi_1"] = corner_locator().translate((EPX0, EPY0, T))
    P["kose_yatagi_2"] = corner_locator().rotate((0, 0, 0), (0, 0, 1), 90).translate((EPX0 + EPW, EPY0, T))
    P["kose_yatagi_3"] = corner_locator(True).mirror("XZ").mirror("YZ").translate((EPX0 + EPW, EPY0 + EPD, T))
    P["kose_yatagi_4"] = corner_locator(True).mirror("XZ").translate((EPX0, EPY0 + EPD, T))
    for i, (hx, hy) in enumerate(HOLES):
        P[f"tutma_ayagi_{i+1}"] = standoff().translate((EPX0 + hx, EPY0 + hy, T))
    P["somun_blogu_sol"] = nut_block(pivot=True).translate((T, T, T))
    P["somun_blogu_sag"] = nut_block(True).translate((W - T, T, T))
    return P

# ---------------- Kukla (dummy) hacimler ----------------
def dummies_fixed():
    Dm = {}
    Dm["easypic_kart"] = box(EPX0, EPY0, EP_Z0, EPX0 + EPW, EPY0 + EPD, EP_ZT)
    Dm["easypic_parcalar"] = box(EPX0 + 1, EPY0 + 1, EP_ZT, EPX0 + EPW - 1, EPY0 + EPD - 1, EP_ZT + COMP)
    for p, yo in PORT_Y.items():
        x1 = EPX0 + EPW - PORT_EDGE; x0 = x1 - PORT_W
        Dm[f"port_{p}_kablolar"] = box(x0 - 3, EPY0 + yo - 2, EP_ZT, x1 + 3, EPY0 + yo + PORT_L + 2, EP_ZT + PORT_ENV_H)
    ux0, ux1 = EPX0 + USB_X[0], EPX0 + USB_X[1]
    Dm["usb_fis"] = box(ux0 + 1.5, EPY0 + EPD - 1, EP_ZT + 0.5, ux1 - 1.5, D + 35, EP_ZT + USB_H - 0.5)
    for (cx, cy) in [(EPX0 + 6, EPY0 + 6), (EPX0 + EPW - 6, EPY0 + 6), (EPX0 + EPW - 6, EPY0 + EPD - 6), (EPX0 + 6, EPY0 + EPD - 6)]:
        Dm[f"silikon_ayak_{cx:.0f}_{cy:.0f}"] = cyl(cx, cy, T, 9, FOOT)
    Dm["pim_sol"] = pin_world("sol"); Dm["pim_sag"] = pin_world("sag")
    Dm["gx12_ic"] = cq.Workplane("XZ").center(GX12[0], GX12[1]).circle(8).extrude(22).translate((0, D - T, 0))
    return Dm

def dummies_panel():
    """panel yerel koordinatta, alt yüzün altı (w<0)."""
    Dm = {}
    def c(u, v, d, depth): return cq.Workplane("XY").center(u, v).circle(d / 2).extrude(-depth)
    def b(u0, v0, u1, v1, w0, w1): return cq.Workplane("XY").box(u1 - u0, v1 - v0, w1 - w0, centered=False).translate((u0, v0, w0))
    for k, (du, dv) in SIM_BTN.items(): Dm[f"simon_{k}"] = c(SIM_C[0] + du * SIM_S, SIM_C[1] + dv * SIM_S, 22, 40)
    for cell in CELLS:
        if cell == "LCD": continue
        for (u, v, r) in status_leds(cell): Dm[f"durum_{cell}_{r}"] = c(u, v, 12, 25)
    cu, cv = LCD_C; pw, ph = LCD_PCB
    Dm["lcd"] = b(cu - pw / 2, cv - ph / 2, cu + pw / 2, cv + ph / 2, -LCD_T2 - 1.6 - 5, 0)
    Dm["lcd_backpack_kablo"] = b(cu - pw / 2 - 22, cv + ph / 2 - 20, cu - pw / 2 + 45, cv + ph / 2, -LCD_T2 - 1.6 - 18, -LCD_T2 - 1.6)
    Dm["arcade"] = c(*ARC_C, 34, 67)
    for (u, v, r) in STRIP: Dm[f"serit_{r}"] = c(u, v, 12, 25)
    for i, (u, v) in enumerate(POTS): Dm[f"pot_{i+1}"] = c(u, v, 18, 30)
    Dm["onay"] = c(*SUB_C, 15, 28)
    ku, kv = KAB_C
    Dm["kablo_karti"] = b(ku - 45, kv - 25, ku + 45, kv + 25, -25, 0)   # tek 2 x 8 cm pertinaks + kablo yarıları
    u0, v0, u1, v1, pt = PAK_PLATE
    Dm["pak_kart_ve_kablolar"] = b(u0 + 5, v0 + 5, u1 - 5, v1 - 5, -PAK_LEG_H - pt - PAK_ENV_DEPTH, -PAK_LEG_H - pt)
    return Dm

def pak_leg():
    o = cq.Workplane("XY").circle(5.0).extrude(PAK_LEG_H)
    return o.cut(cq.Workplane("XY").circle(1.7).extrude(PAK_LEG_H))

def pak_plate():
    u0, v0, u1, v1, pt = PAK_PLATE
    o = cq.Workplane("XY").box(u1 - u0, v1 - v0, pt, centered=False).translate((u0, v0, 0)).edges("|Z").fillet(4)
    for (u, v) in PAK_LEGS:
        o = o.cut(cq.Workplane("XY").center(u, v).circle(1.7).extrude(pt))
    # 3 x 7 cm pertinaks için kablo bağı delikleri: kartın köşelerinin hemen dışında 4 çift (kart 70 x 30, merkez 171, 210)
    for (u, v) in [(131, 192), (211, 192), (131, 228), (211, 228)]:
        for d in (-3, 3):
            o = o.cut(cq.Workplane("XY").center(u + d, v).rect(2.0, 4.0).extrude(pt))
    return o

def panel_bottom_parts():
    """panel yerel koordinatta (w<0) 3D baskı parçaları"""
    P = {}
    for i, (u, v) in enumerate(PAK_LEGS):
        P[f"pak_ayagi_{i+1}"] = pak_leg().translate((u, v, -PAK_LEG_H))
    P["pak_plakasi"] = pak_plate().translate((0, 0, -PAK_LEG_H - PAK_PLATE[4]))
    P["arka_serit_sol"] = rear_strip("sol"); P["arka_serit_sag"] = rear_strip("sag")
    P["cubuk_yuvasi"] = prop_socket()
    cu, cv = LCD_C
    for sx in (-1, 1):
        for sy in (-1, 1):
            P[f"lcd_araligi_{sx}_{sy}"] = lcd_spacer().translate((cu + sx * LCD_HOLES[0] / 2, cv + sy * LCD_HOLES[1] / 2, -LCD_T2))
    return P

def panel_top_parts():
    ku, kv = KAB_C
    return {f"cerceve_{c}": cell_frame(c) for c in CELLS}

def interior_ok_box(): return box(T, T, T, W - T, D - T, ZB1 + 10)
