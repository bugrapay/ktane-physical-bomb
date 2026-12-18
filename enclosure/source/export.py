import math, json, os, shutil
import cadquery as cq
import ezdxf
from params import *
import model as m

OUT = "out"
for _d in ("MDF_lazer", "3D_baski", "web", "ekstra"): shutil.rmtree(f"{OUT}/{_d}", ignore_errors=True)
for d in ("MDF_lazer", "3D_baski", "web", "ekstra"): os.makedirs(f"{OUT}/{d}", exist_ok=True)

# ---------- MDF: DXF + SVG ----------
def mirror_x(prims, width):
    out = []
    for p in prims:
        if p[0] == "rect": out.append(("rect", width - p[3], p[2], width - p[1], p[4]))
        elif p[0] == "circle": out.append(("circle", width - p[1], p[2], p[3]))
        elif p[0] == "poly": out.append(("poly", [(width - x, y) for x, y in p[1]]))
        elif p[0] == "text": out.append(("text", width - p[1], p[2], p[3], p[4]))
        else: out.append(p)
    return out

from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties
_FP = FontProperties(family="DejaVu Sans")
def text_polys(x, y, h, s):
    """Yazıyı çizgiye çevirir (lazer yazılımı font/TEXT nesnesi okumasa da kazınır). h: büyük harf yüksekliği."""
    tp = TextPath((0, 0), s, size=h / 0.73, prop=_FP)
    polys = [p for p in tp.to_polygons() if len(p) > 2]
    xs = [q[0] for p in polys for q in p]; ys = [q[1] for p in polys for q in p]
    cx = (min(xs) + max(xs)) / 2; cy = (min(ys) + max(ys)) / 2
    return [[(x + q[0] - cx, y + q[1] - cy) for q in p] for p in polys]

def write_dxf_svg(name, cut, eng, note, sub="MDF_lazer"):
    doc = ezdxf.new("R2010", setup=True); doc.units = ezdxf.units.MM
    doc.layers.add("KESIM", color=7); doc.layers.add("KAZIMA", color=1)
    ms = doc.modelspace()
    xs, ys = [], []
    def rect(x0, y0, x1, y1, layer):
        ms.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": layer}); xs.extend([x0, x1]); ys.extend([y0, y1])
    svg = []
    for p in cut:
        if p[0] == "rect": rect(*p[1:], "KESIM"); svg.append(f'<rect x="{p[1]:.2f}" y="{p[2]:.2f}" width="{p[3]-p[1]:.2f}" height="{p[4]-p[2]:.2f}" class="k"/>')
        elif p[0] == "circle": ms.add_circle((p[1], p[2]), p[3] / 2, dxfattribs={"layer": "KESIM"}); svg.append(f'<circle cx="{p[1]:.2f}" cy="{p[2]:.2f}" r="{p[3]/2:.2f}" class="k"/>')
        elif p[0] == "poly":
            ms.add_lwpolyline(p[1], close=True, dxfattribs={"layer": "KESIM"}); xs.extend(x for x, _ in p[1]); ys.extend(y for _, y in p[1])
            svg.append('<polygon points="' + " ".join(f"{x:.2f},{y:.2f}" for x, y in p[1]) + '" class="k"/>')
    for p in eng:
        if p[0] == "frame": rect(*p[1:], "KAZIMA"); svg.append(f'<rect x="{p[1]:.2f}" y="{p[2]:.2f}" width="{p[3]-p[1]:.2f}" height="{p[4]-p[2]:.2f}" class="z"/>')
        elif p[0] == "line": ms.add_line((p[1], p[2]), (p[3], p[4]), dxfattribs={"layer": "KAZIMA"}); svg.append(f'<line x1="{p[1]}" y1="{p[2]}" x2="{p[3]}" y2="{p[4]}" class="z"/>')
        elif p[0] == "text":
            for poly in text_polys(p[1], p[2], p[3], p[4]):
                ms.add_lwpolyline(poly, close=True, dxfattribs={"layer": "KAZIMA"})
                svg.append('<polygon points="' + " ".join(f"{x:.2f},{y:.2f}" for x, y in poly) + '" class="z"/>')
    doc.saveas(f"{OUT}/{sub}/{name}.dxf")
    X0, Y0 = min(xs), min(ys); W_, H_ = max(xs) - X0, max(ys) - Y0
    body = "\n".join(svg)
    s = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W_+2:.1f}mm" height="{H_+2:.1f}mm" viewBox="{X0-1:.2f} -1 {W_+2:.1f} {H_+2:.1f}">
<style>.k{{fill:none;stroke:#000;stroke-width:0.1}}.z{{fill:none;stroke:#f00;stroke-width:0.1}}.t{{fill:#f00;font-family:Arial;text-anchor:middle;dominant-baseline:middle}}</style>
<!-- {note} --><g transform="translate(0,{H_ + Y0:.2f}) scale(1,-1)">{body}</g></svg>'''
    open(f"{OUT}/{sub}/{name}.svg", "w", encoding="utf-8").write(s)
    return W_, H_

parts = {
 "panel": (m.panel_2d, "üst yüz yukarı; kazıma üst yüze", 1),
 "taban": (m.base_2d, "üst yüz yukarı; kazıma kartın yeri", 1),
 "yan_sol": (lambda: m.side_2d("sol"), "kazıma iç yüze (destek çıtasının yeri); pim deliği dış yüzden havşalanır", 1),
 "yan_sag": (lambda: m.side_2d("sag"), "yan_sol'un aynası; kazıma iç yüze", 1),
 "destek": (m.support_2d, "2 adet; yan duvarın iç yüzüne, üst kenarı panelin alt yüzü hizasında yapışır", 2),
 "on": (m.front_2d, "", 1),
 "arka": (lambda: (mirror_x(m.rear_2d()[0], W - 2 * T), mirror_x(m.rear_2d()[1], W - 2 * T)), "dış yüz yukarı (USB ve Pi yazıları dışta okunur)", 1),
}
mdf_list = []
LET = "abcd"
def names(n, q): return [n] if q == 1 else [f"{n}_{LET[i]}" for i in range(q)]
for n, (fn, note, qty) in parts.items():
    cut, eng = fn()
    fl = names(n, qty)
    for nn in fl: w_, h_ = write_dxf_svg(nn, cut, eng, note)
    mdf_list.append({"ad": n, "adet": qty, "olcu": f"{w_:.1f} x {h_:.1f} mm", "not": note, "dosyalar": fl, "kazima": bool(eng)})

for p_ in ("A", "B"): write_dxf_svg(f"gecme_deneme_{p_}", *m.test_joint_2d(p_), "deneme", sub="ekstra")

# ---------- 3D baskı STL (baskı yönünde) ----------
pb = m.panel_bottom_parts(); pw = m.printed_parts_world()
prints = [
 ("kose_yatagi_on", m.corner_locator(), 2, "Kartın ön köşeleri (biri ayna değil, aynı parça 90° döndürülerek kullanılır)"),
 ("kose_yatagi_arka", m.corner_locator(True), 2, "Kartın arka köşeleri"),
 ("tutma_ayagi", m.standoff(), 2, f"Kart vidası altı; yükseklik {FOOT-0.3:.1f} mm (silikon ayak yüksekliğine göre)"),
 ("somun_blogu_sol", m.nut_block(pivot=True), 1, "Panel ön vidası (M3 somun yandan sokulur) + kaput çubuğu için Ø2,8 kılavuz deliği"),
 ("somun_blogu_sag", m.nut_block(True), 1, "Ayna"),
 ("pak_ayagi", m.pak_leg(), 4, "Panel ana kartı taşıyıcısı"),
 ("arka_serit_sol", m.rear_strip("sol"), 1, "Sol yarı; ortadaki dili sağ yarının oluğuna girer"),
 ("arka_serit_sag", m.rear_strip("sag"), 1, "Sağ yarı; oluklu"),
 ("cubuk_yuvasi", m.prop_socket().rotate((0, 0, 0), (1, 0, 0), 180), 1, "Kaput çubuğunun ucunun oturduğu huni; yapışma yüzü tablada, huni yukarı bakar"),
 ("cubuk", m.prop_half(), 2, "Kaput çubuğunun iki yarısı (aynı parça); biri ters çevrilip ortadaki bindirmeler üst üste yapıştırılır"),
 ("cerceve_kablo", m.cell_frame("KAB").rotate((0, 0, 0), (1, 0, 0), 180), 1, "Kablo modülü çerçevesi; siyah PLA önerilir"),
 ("cerceve_pot", m.cell_frame("POT").rotate((0, 0, 0), (1, 0, 0), 180), 1, "Pot modülü çerçevesi"),
 ("cerceve_simon", m.cell_frame("SIM").rotate((0, 0, 0), (1, 0, 0), 180), 1, "Simon çerçevesi"),
 ("cerceve_buyuk_buton", m.cell_frame("BTN").rotate((0, 0, 0), (1, 0, 0), 180), 1, "Büyük Buton çerçevesi"),
 ("cerceve_lcd", m.cell_frame("LCD").rotate((0, 0, 0), (1, 0, 0), 180), 1, "LCD çerçevesi; altındaki 4 cep LCD vida başlarını örter"),
 ("pak_plakasi", m.pak_plate().translate((-PAK_PLATE[0], -PAK_PLATE[1], 0)), 1, "Panel ana kartı plakası"),
 ("lcd_araligi", m.lcd_spacer(), 4, f"LCD ile panel arası {LCD_T2} mm"),
]
print_list = []
for n, o, q, note in prints:
    bb = o.val().BoundingBox()
    o = o.translate((-bb.xmin, -bb.ymin, -bb.zmin))
    fl = names(n, q)
    for nn in fl: cq.exporters.export(o, f"{OUT}/3D_baski/{nn}.stl", tolerance=0.05, angularTolerance=0.1)
    bb = o.val().BoundingBox()
    print_list.append({"ad": n, "adet": q, "olcu": f"{bb.xlen:.0f} x {bb.ylen:.0f} x {bb.zlen:.0f} mm", "not": note, "dosyalar": fl,
                       "siyah": n.startswith("cerceve")})

# ---------- GLB (etkileşimli sayfa için) ----------
assy = cq.Assembly(name="kutu")
MDFC = cq.Color(0.80, 0.68, 0.50); PRC = cq.Color(0.95, 0.55, 0.15)
mdf = m.mdf_parts()
for n in ("taban", "yan_sol", "yan_sag", "on", "arka", "destek_sol", "destek_sag"): assy.add(mdf[n], name="mdf_" + n, color=MDFC)
for n, o in m.wood_strips().items(): assy.add(o, name="cita_" + n, color=cq.Color(0.65, 0.5, 0.33))
for n, o in pw.items(): assy.add(o, name="baski_" + n, color=PRC)
fx = m.dummies_fixed()
assy.add(fx["easypic_kart"], name="easypic_kart", color=cq.Color(0.1, 0.45, 0.2))
assy.add(fx["easypic_parcalar"], name="easypic_parcalar", color=cq.Color(0.2, 0.2, 0.2, 0.35))
for p in PORT_Y:
    x1 = EPX0 + EPW - PORT_EDGE; y0 = EPY0 + PORT_Y[p]
    assy.add(m.box(x1 - PORT_W, y0, EP_ZT, x1, y0 + PORT_L, EP_ZT + 8.5), name=f"port_{p}", color=cq.Color(0.05, 0.05, 0.05))
assy.add(fx["usb_fis"], name="usb_fis", color=cq.Color(0.3, 0.3, 0.3))
assy.add(fx["gx12_ic"], name="gx12", color=cq.Color(0.75, 0.75, 0.78))
for sd in ("sol", "sag"): assy.add(fx["pim_" + sd], name="pim_" + sd, color=cq.Color(0.08, 0.08, 0.08))
# panel grubu (yerel koordinatta; sayfa menteşe ekseni etrafında döndürür)
pan = cq.Assembly(name="panel_grubu")
pan.add(mdf["panel"], name="mdf_panel", color=MDFC)
for n, o in pb.items(): pan.add(o, name="baski_" + n, color=PRC)
assy.add(m.prop_world(), name="kaput_cubugu", color=cq.Color(0.72, 0.55, 0.35))
assy.add(m.prop_world(PROP_OPEN), name="kaput_cubugu_acik", color=cq.Color(0.72, 0.55, 0.35))
for n, o in m.panel_top_parts().items(): pan.add(o, name="baski_" + n, color=cq.Color(0.12, 0.12, 0.13))
def top_cyl(u, v, d, h, col, name): pan.add(cq.Workplane("XY").center(u, v).circle(d / 2).extrude(h).translate((0, 0, T)), name=name, color=col)
SC = {"K": cq.Color(0.85, 0.1, 0.1), "Y": cq.Color(0.1, 0.7, 0.2), "M": cq.Color(0.1, 0.3, 0.9), "S": cq.Color(0.95, 0.8, 0.1)}
for k, (du, dv) in SIM_BTN.items(): top_cyl(SIM_C[0] + du * SIM_S, SIM_C[1] + dv * SIM_S, 18.4, 9, SC[k], f"simon_{k}")
top_cyl(*ARC_C, 44, 10.5, cq.Color(0.95, 0.95, 0.95), "arcade")
for i, (u, v) in enumerate(POTS): top_cyl(u, v, 27, 16, cq.Color(0.08, 0.08, 0.08), f"knob_{i+1}")
top_cyl(*SUB_C, 17.5, 8, cq.Color(0.85, 0.1, 0.1), "onay")
for c in CELLS:
    if c == "LCD": continue
    for (u, v, r) in status_leds(c): top_cyl(u, v, 7, 5, SC["K"] if r == "kırmızı" else SC["Y"], f"durum_{c}_{r}")
for (u, v, r) in STRIP: top_cyl(u, v, 7, 5, {"R": SC["K"], "G": SC["Y"], "B": SC["M"]}[r], f"serit_{r}")
cu, cv = LCD_C
pan.add(cq.Workplane("XY").center(cu, cv).rect(LCD_WIN[0], LCD_WIN[1]).extrude(0.6).translate((0, 0, T - 1.0)), name="lcd_ekran", color=cq.Color(0.12, 0.27, 0.78))
dp = m.dummies_panel()
for n, o in dp.items():
    col = cq.Color(0.25, 0.25, 0.25, 0.55) if n != "pak_kart_ve_kablolar" else cq.Color(0.9, 0.3, 0.6, 0.35)
    pan.add(o, name="kukla_" + n, color=col)
# 6 oyun kablosu (renkli yaylar)
ku, kv = KAB_C; WC = [(0.85, 0.1, 0.1), (0.1, 0.3, 0.9), (0.95, 0.8, 0.1), (0.95, 0.95, 0.95), (0.1, 0.3, 0.9), (0.05, 0.05, 0.05)]
for i in range(6):
    v = kv + (2.5 - i) * KAB_PITCH
    a, b = (ku + KAB_HOLE_U[0], v, T), (ku + KAB_HOLE_U[1], v, T)
    mid = ((a[0] + b[0]) / 2, v - 3, T + 28)
    path = cq.Workplane("XY").spline([a, (a[0] + 6, v - 1, T + 18), mid, (b[0] - 6, v - 1, T + 18), b], includeCurrent=False)
    tube = cq.Workplane("YZ").workplane(offset=a[0]).center(v, T).circle(0.9).sweep(path)
    pan.add(tube, name=f"oyun_kablosu_{i+1}", color=cq.Color(*WC[i]))
    pan.add(cq.Workplane("XY").box(30, 3.0, 3.0).translate(mid), name=f"oyun_kablosu_{i+1}_dupont", color=cq.Color(0.1, 0.1, 0.1))
assy.add(pan, name="panel_grubu")
assy.export(f"{OUT}/web/kutu.glb", tolerance=0.3, angularTolerance=0.35)
json.dump({"mdf": mdf_list, "baski": print_list,
           "menteşe": {"y": HINGE_Y, "z": HINGE_Z}, "panel": {"z0": ZB0, "th_deg": math.degrees(TH), "L": L},
           "olcu": {"W": W, "D": D, "on": ZB0 + T / math.cos(TH), "arka": ZB1 + T / math.cos(TH)}},
          open(f"{OUT}/web/meta.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(mdf_list); print(print_list)
