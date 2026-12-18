"""
generate_module_spec.py — Component 5: Module Specification (modules + level-wise DFDs).
Run:     python generate_module_spec.py
Output:  report/Module_Specification.pdf
DFDs use Yourdon–DeMarco notation: circle = process, rectangle = external entity,
open-ended rectangle = data store, labelled arrow = data flow.
"""
import math, pathlib
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib.colors import HexColor, white, black
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
                                PageBreak, KeepTogether)
from reportlab.graphics.shapes import Drawing, Circle, Rect, Line, String, Polygon, PolyLine
from reportlab.pdfbase.pdfmetrics import stringWidth

ROOT = pathlib.Path(__file__).parent
OUT = ROOT / "report" / "Module_Specification.pdf"
OUT.parent.mkdir(exist_ok=True)

# ── palette (print-friendly) ──────────────────────────────────────────────────
INK = HexColor("#1b2430")
ACCENT = HexColor("#1f4e8c")
P_FILL = HexColor("#e6effa")
E_FILL = HexColor("#fdf1e1")
S_FILL = HexColor("#eaf6ec")
GRID = HexColor("#9aa7b5")
HEAD = HexColor("#dfe7f1")
ALT = HexColor("#f5f8fb")

# ── paragraph styles ─────────────────────────────────────────────────────────
def S(name, **kw):
    base = dict(fontName="Times-Roman", fontSize=11, leading=15, textColor=INK, alignment=TA_JUSTIFY)
    base.update(kw)
    return ParagraphStyle(name, **base)

TITLE = S("t", fontName="Times-Bold", fontSize=20, leading=26, alignment=TA_CENTER, textColor=ACCENT)
SUB = S("s", fontSize=12.5, leading=17, alignment=TA_CENTER)
H1 = S("h1", fontName="Times-Bold", fontSize=15, leading=20, spaceBefore=10, spaceAfter=6, textColor=ACCENT, keepWithNext=1)
H2 = S("h2", fontName="Times-Bold", fontSize=12.5, leading=16, spaceBefore=8, spaceAfter=4, textColor=ACCENT, keepWithNext=1)
BODY = S("b", spaceAfter=5)
BUL = S("bu", leftIndent=14, bulletIndent=4, spaceAfter=2)
CAP = S("c", fontName="Times-Italic", fontSize=10, leading=13, alignment=TA_CENTER, spaceBefore=3, spaceAfter=8)
CELL = S("cell", fontSize=9.5, leading=12, alignment=0)
CELLB = S("cellb", fontName="Times-Bold", fontSize=9.5, leading=12, alignment=0)

def P(t, st=BODY): return Paragraph(t, st)
def bullets(items): return [Paragraph(i, BUL, bulletText="•") for i in items]

def table(rows, widths, header=True, bold_first_col=False):
    data = []
    for r_i, row in enumerate(rows):
        cells = []
        for c_i, c in enumerate(row):
            st = CELLB if (header and r_i == 0) or (bold_first_col and c_i == 0) else CELL
            cells.append(Paragraph(c, st))
        data.append(cells)
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [("GRID", (0, 0), (-1, -1), 0.5, GRID), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), HEAD))
    for i in range(1 if header else 0, len(rows)):
        if i % 2 == 0:
            style.append(("BACKGROUND", (0, i), (-1, i), ALT))
    if bold_first_col:
        style.append(("BACKGROUND", (0, 0), (0, -1), HEAD))
    t.setStyle(TableStyle(style))
    return t

# ══════════════════════════════════════════════════════════════════════════════
#  DFD drawing primitives
# ══════════════════════════════════════════════════════════════════════════════
FONT, FONTB = "Helvetica", "Helvetica-Bold"

def _rect_anchor(x, y, w, h, px, py):
    cx, cy = x + w / 2, y + h / 2
    dx, dy = px - cx, py - cy
    if dx == 0 and dy == 0:
        return cx, cy
    tx = (w / 2) / abs(dx) if dx else 1e9
    ty = (h / 2) / abs(dy) if dy else 1e9
    t = min(tx, ty)
    return cx + dx * t, cy + dy * t

class Proc:
    def __init__(self, cx, cy, r, num, label, ghost=False):
        self.cx, self.cy, self.r, self.num, self.label, self.ghost = cx, cy, r, num, label, ghost
    def center(self): return self.cx, self.cy
    def anchor(self, px, py):
        dx, dy = px - self.cx, py - self.cy
        d = math.hypot(dx, dy) or 1
        return self.cx + self.r * dx / d, self.cy + self.r * dy / d
    def draw(self, d):
        c = Circle(self.cx, self.cy, self.r, fillColor=white if self.ghost else P_FILL,
                   strokeColor=ACCENT, strokeWidth=1.3)
        if self.ghost:
            c.strokeDashArray = [3, 2]
        d.add(c)
        lines = self.label.split("\n")
        fs = 7.2 if self.r >= 34 else 6.4
        top = self.cy + self.r * 0.52
        d.add(String(self.cx, top, self.num, fontName=FONTB, fontSize=fs + 0.6,
                     fillColor=ACCENT, textAnchor="middle"))
        half = math.sqrt(max(self.r ** 2 - (top - 3 - self.cy) ** 2, 0))
        d.add(Line(self.cx - half, top - 3.5, self.cx + half, top - 3.5, strokeColor=ACCENT, strokeWidth=0.7))
        total = len(lines) * (fs + 1.6)
        y0 = self.cy + total / 2 - fs - 3
        for i, ln in enumerate(lines):
            d.add(String(self.cx, y0 - i * (fs + 1.6), ln, fontName=FONT, fontSize=fs,
                         fillColor=INK, textAnchor="middle"))

class Ent:
    def __init__(self, x, y, w, h, label, dup=False):
        self.x, self.y, self.w, self.h, self.label, self.dup = x, y, w, h, label, dup
    def center(self): return self.x + self.w / 2, self.y + self.h / 2
    def anchor(self, px, py): return _rect_anchor(self.x, self.y, self.w, self.h, px, py)
    def draw(self, d):
        d.add(Rect(self.x + 2.5, self.y - 2.5, self.w, self.h, fillColor=HexColor("#c9b28f"), strokeColor=None))
        d.add(Rect(self.x, self.y, self.w, self.h, fillColor=E_FILL, strokeColor=INK, strokeWidth=1.2))
        if self.dup:   # duplicate-entity mark (diagonal stroke, bottom-right corner)
            d.add(Line(self.x + self.w - 9, self.y, self.x + self.w, self.y + 9, strokeColor=INK, strokeWidth=1))
        lines = self.label.split("\n")
        for i, ln in enumerate(lines):
            yy = self.y + self.h / 2 + (len(lines) - 1) * 4.6 - i * 9.2 - 3
            d.add(String(self.x + self.w / 2, yy, ln, fontName=FONTB, fontSize=7.6,
                         fillColor=INK, textAnchor="middle"))

class Store:
    def __init__(self, x, y, w, h, sid, label, dup=False):
        self.x, self.y, self.w, self.h, self.sid, self.label, self.dup = x, y, w, h, sid, label, dup
    def center(self): return self.x + self.w / 2, self.y + self.h / 2
    def anchor(self, px, py): return _rect_anchor(self.x, self.y, self.w, self.h, px, py)
    def draw(self, d):
        x, y, w, h = self.x, self.y, self.w, self.h
        d.add(Rect(x, y, w, h, fillColor=S_FILL, strokeColor=None))
        for a in ((x, y, x + w, y), (x, y + h, x + w, y + h), (x, y, x, y + h), (x + 24, y, x + 24, y + h)):
            d.add(Line(*a, strokeColor=INK, strokeWidth=1.1))
        if self.dup:   # duplicate-store mark (extra bar in the id compartment)
            d.add(Line(x + 6, y, x + 6, y + h, strokeColor=INK, strokeWidth=0.9))
        d.add(String(x + (15 if self.dup else 12), y + h / 2 - 3, self.sid, fontName=FONTB, fontSize=7.4,
                     fillColor=INK, textAnchor="middle"))
        lines = self.label.split("\n")
        for i, ln in enumerate(lines):
            yy = y + h / 2 + (len(lines) - 1) * 4.2 - i * 8.4 - 2.6
            d.add(String(x + 30, yy, ln, fontName=FONT, fontSize=7.2, fillColor=INK))

def _arrowhead(d, x1, y1, x2, y2, size=5.5):
    ang = math.atan2(y2 - y1, x2 - x1)
    a1, a2 = ang + math.radians(155), ang - math.radians(155)
    d.add(Polygon([x2, y2, x2 + size * math.cos(a1), y2 + size * math.sin(a1),
                   x2 + size * math.cos(a2), y2 + size * math.sin(a2)],
                  fillColor=INK, strokeColor=INK, strokeWidth=0.5))

def _label(d, x, y, text, anchor="middle"):
    lines = text.split("\n")
    fs, lh = 6.6, 7.8
    w = max(stringWidth(l, "Helvetica-Oblique", fs) for l in lines)
    h = len(lines) * lh
    bx = {"middle": x - w / 2, "start": x, "end": x - w}[anchor]
    d.add(Rect(bx - 1.5, y - h + lh - 2.2, w + 3, h + 0.6, fillColor=white, strokeColor=None))
    for i, l in enumerate(lines):
        d.add(String(x, y - i * lh, l, fontName="Helvetica-Oblique", fontSize=fs,
                     fillColor=HexColor("#3c4a5c"), textAnchor=anchor))

def flow(d, a, b, label=None, via=(), at=None, anchor="middle", start=None, end=None):
    """Data flow a -> b, optionally through waypoints `via`.
    `start`/`end`: explicit boundary points. `at`: (x, y) label position."""
    via = list(via)
    p0 = start or a.anchor(*(via[0] if via else b.center()))
    p1 = end or b.anchor(*(via[-1] if via else a.center()))
    pts = [p0] + via + [p1]
    flat = [c for p in pts for c in p]
    d.add(PolyLine(flat, strokeColor=INK, strokeWidth=0.95))
    _arrowhead(d, *pts[-2], *pts[-1])
    if label:
        if at is None:
            i = max(range(len(pts) - 1), key=lambda k: math.dist(pts[k], pts[k + 1]))
            at = ((pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2 + 3)
        _label(d, at[0], at[1], label, anchor)

def _exit(shape, p, u):
    """Boundary point reached from interior point p travelling along unit vector u."""
    if isinstance(shape, Proc):
        fx, fy = p[0] - shape.cx, p[1] - shape.cy
        b = fx * u[0] + fy * u[1]
        c = fx * fx + fy * fy - shape.r ** 2
        t = -b + math.sqrt(max(b * b - c, 0))
    else:
        ts = []
        for lo, hi, pc, uc in ((shape.x, shape.x + shape.w, p[0], u[0]), (shape.y, shape.y + shape.h, p[1], u[1])):
            if uc > 1e-9: ts.append((hi - pc) / uc)
            elif uc < -1e-9: ts.append((lo - pc) / uc)
        t = min(ts)
    return p[0] + t * u[0], p[1] + t * u[1]

def pair(d, a, b, lab_ab, lab_ba, ca=None, cb=None, off=4.5, at_ab=None, at_ba=None, gap=7):
    """Two parallel, opposite data flows (e.g. read + update of a data store).
    ca / cb: reference points inside a / b that the flows aim at (default: centres)."""
    ca, cb = ca or a.center(), cb or b.center()
    dx, dy = cb[0] - ca[0], cb[1] - ca[1]
    L = math.hypot(dx, dy); u = (dx / L, dy / L); n = (-u[1], u[0])
    first = 1   # put each arrow on the side where its label sits
    mc = ((ca[0] + cb[0]) / 2, (ca[1] + cb[1]) / 2)
    if at_ab is not None:
        first = 1 if (at_ab[0] - mc[0]) * n[0] + (at_ab[1] - mc[1]) * n[1] >= 0 else -1
    elif at_ba is not None:
        first = -1 if (at_ba[0] - mc[0]) * n[0] + (at_ba[1] - mc[1]) * n[1] >= 0 else 1
    for sign, src, dst, cs, cd, lab, at in ((first, a, b, ca, cb, lab_ab, at_ab), (-first, b, a, cb, ca, lab_ba, at_ba)):
        o = (n[0] * off * sign, n[1] * off * sign)
        ps, pd = (cs[0] + o[0], cs[1] + o[1]), (cd[0] + o[0], cd[1] + o[1])
        uu = u if (src is a) else (-u[0], -u[1])
        s, e = _exit(src, ps, uu), _exit(dst, pd, (-uu[0], -uu[1]))
        d.add(Line(s[0], s[1], e[0], e[1], strokeColor=INK, strokeWidth=0.95))
        _arrowhead(d, s[0], s[1], e[0], e[1])
        if lab:
            side = (n[0] * sign, n[1] * sign)
            m = ((s[0] + e[0]) / 2, (s[1] + e[1]) / 2)
            if at is None:
                at = (m[0] + side[0] * gap, m[1] + side[1] * gap + (2 if side[1] >= 0 else -5))
                anchor = "middle" if abs(side[0]) < 0.35 else ("start" if side[0] > 0 else "end")
            else:   # explicit position: anchor so the text extends away from the line
                if abs(e[0] - s[0]) < 1e-6:
                    lx = s[0]
                else:
                    lx = s[0] + (e[0] - s[0]) * ((at[1] - s[1]) / (e[1] - s[1])) if abs(e[1] - s[1]) > 1e-6 else m[0]
                anchor = "middle" if abs(e[1] - s[1]) < 1e-6 else ("end" if at[0] < lx else "start")
            _label(d, at[0], at[1], lab, anchor)

def draw_all(d, *objs):
    for o in objs:
        o.draw(d)

def frame(d):
    d.add(Rect(0.5, 0.5, d.width - 1, d.height - 1, fillColor=None, strokeColor=GRID, strokeWidth=0.6))

def fin(d, y0=0, y1=None, scale=1.0):
    """Crop a drawing to [y0, y1], optionally scale it, and add the frame."""
    from reportlab.graphics.shapes import Group
    y1 = d.height if y1 is None else y1
    g = Group(*d.contents)
    g.transform = (scale, 0, 0, scale, 0, -y0 * scale)
    out = Drawing(d.width * scale, (y1 - y0) * scale)
    out.add(g); frame(out)
    return out

# ── Level 0 ───────────────────────────────────────────────────────────────────
def dfd_level0():
    d = Drawing(480, 290)
    p0 = Proc(240, 145, 64, "0", "Adaptive Stock Stream\nSummarisation\nSystem")
    yahoo = Ent(18, 232, 122, 40, "Yahoo Finance\nAPI")
    oper = Ent(18, 18, 122, 40, "System Operator\n(Researcher)")
    anal = Ent(378, 125, 92, 40, "Analyst /\nDashboard User")
    draw_all(d, p0, yahoo, oper, anal)
    flow(d, yahoo, p0, "OHLCV price bars\n(historical + live)", at=(152, 232), anchor="start")
    pair(d, oper, p0, "run configuration\n(symbols, mode, speed,\nbudget, window)", "evaluation &\nbenchmark reports",
         at_ab=(112, 116), at_ba=(172, 74))
    pair(d, p0, anal, "dashboard views\n(summaries, drift\nalerts, metrics)", "view selections\n(stock, method,\nrefresh)",
         off=7, at_ab=(341, 186), at_ba=(341, 128))
    return fin(d)

# ── Level 1 ───────────────────────────────────────────────────────────────────
def dfd_level1():
    d = Drawing(480, 700)
    yahoo = Ent(15, 645, 120, 36, "Yahoo Finance API")
    oper = Ent(180, 598, 120, 34, "System Operator")
    p1 = Proc(75, 545, 40, "1.0", "Acquire &\nPreprocess\nData")
    d1 = Store(162, 532, 150, 26, "D1", "Clean Price Store\n(data/raw CSV)")
    p2 = Proc(405, 545, 40, "2.0", "Publish\nEvent Stream")
    d2 = Store(330, 437, 146, 26, "D2", "raw-ticks\n(Kafka topic)")
    p3 = Proc(405, 350, 40, "3.0", "Process Stream\n& Extract\nFeatures")
    d3 = Store(168, 337, 146, 26, "D3", "processed-ticks\n(Kafka topic)")
    p4 = Proc(75, 350, 40, "4.0", "Summarise\nStream under\nBudget")
    p5 = Proc(241, 238, 38, "5.0", "Detect\nConcept Drift")
    d4 = Store(132, 135, 200, 26, "D4", "Summary & Metrics Store\n(summary/drift topics, data/out)")
    anal = Ent(368, 196, 104, 36, "Analyst /\nDashboard User")
    p7 = Proc(420, 108, 37, "7.0", "Visualise\nResults")
    p6 = Proc(237, 45, 34, "6.0", "Evaluate &\nBenchmark")
    oper2 = Ent(15, 28, 112, 34, "System Operator", dup=True)
    draw_all(d, yahoo, oper, p1, d1, p2, d2, p3, d3, p4, p5, d4, anal, p7, p6, oper2)

    flow(d, yahoo, p1, "historical bars", start=(75, 645), end=(75, 585), at=(80, 620), anchor="start")
    flow(d, yahoo, p2, "live 1-min bars", start=(135, 668), via=[(405, 668)], end=(405, 585), at=(270, 671))
    flow(d, oper, p1, "symbols, period,\ninterval", start=(180, 606), end=p1.anchor(150, 600), at=(140, 596), anchor="end")
    flow(d, oper, p2, "mode, speed", start=(300, 606), end=p2.anchor(330, 600), at=(345, 602), anchor="start")
    flow(d, p1, d1, "clean bars", at=(138, 549))
    flow(d, d1, p2, "stored bars", at=(339, 549))
    flow(d, p2, d2, "raw tick events\n(key = symbol)", start=(405, 505), end=(405, 463), at=(410, 490), anchor="start")
    flow(d, d2, p3, "raw ticks", start=(405, 437), end=(405, 390), at=(410, 415), anchor="start")
    flow(d, p3, d3, "processed\nevents", at=(340, 365))
    flow(d, d3, p4, "processed\nevents", at=(141, 365))
    flow(d, d3, p5, "processed events", start=(241, 337), end=(241, 276), at=(246, 312), anchor="start")
    flow(d, p5, p4, "drift alert", start=p5.anchor(150, 300), end=p4.anchor(200, 260), at=(160, 292), anchor="start")
    flow(d, p4, d4, "summary records,\nwindow logs, metrics", start=p4.anchor(110, 250), end=(150, 161),
         at=(124, 232), anchor="start")
    flow(d, p5, d4, "drift events", start=(241, 200), end=(241, 161), at=(246, 179), anchor="start")
    flow(d, oper2, p4, "budget,\nwindow size", start=(52, 62), end=p4.anchor(52, 200), at=(50, 140), anchor="end")
    flow(d, d4, p7, "summaries,\ndrift, metrics", start=(332, 148), end=p7.anchor(330, 150), at=(355, 162))
    pair(d, p7, anal, "dashboard\nviews", "view\nselections", cb=(420, 214), off=10, at_ab=(404, 172), at_ba=(446, 172))
    pair(d, d4, p6, "processed events\n+ summaries", "evaluation\nresults", ca=(237, 148), off=10,
         at_ab=(218, 108), at_ba=(258, 108))
    flow(d, p6, oper2, "evaluation &\nbenchmark\nreports", start=(203, 45), end=(127, 45), at=(166, 68))
    return fin(d, y0=10, y1=694, scale=0.93)

# ── Level 2 : 3.0 Process Stream & Extract Features ──────────────────────────
def dfd_level2_p3():
    d = Drawing(480, 430)
    d2 = Store(15, 383, 150, 26, "D2", "raw-ticks\n(Kafka topic)")
    d6 = Store(200, 383, 160, 26, "D5", "Rejection Statistics\n(invalid / dup / late)")
    p31 = Proc(90, 300, 36, "3.1", "Consume &\nDeserialise")
    p32 = Proc(240, 300, 36, "3.2", "Validate\nEvent")
    p33 = Proc(395, 300, 36, "3.3", "Check\nDuplicates &\nOrdering")
    d5 = Store(150, 210, 160, 26, "D6", "Per-Symbol State\n(epoch, seq, windows)")
    p34 = Proc(395, 120, 36, "3.4", "Compute\nIncremental\nFeatures")
    p35 = Proc(240, 120, 36, "3.5", "Publish\nProcessed\nEvent")
    d3 = Store(15, 107, 150, 26, "D3", "processed-ticks\n(Kafka topic)")
    draw_all(d, d2, d6, p31, p32, p33, d5, p34, p35, d3)

    flow(d, d2, p31, "raw tick\nmessage", start=(90, 383), end=(90, 336), at=(85, 365), anchor="end")
    flow(d, p31, p32, "decoded\nevent", at=(165, 312))
    flow(d, p32, p33, "valid\nevent", at=(317, 312))
    flow(d, p31, d6, "malformed\nJSON", start=p31.anchor(160, 360), end=(205, 383), at=(166, 342), anchor="start")
    flow(d, p32, d6, "invalid\nevent", start=(240, 336), end=(240, 383), at=(245, 363), anchor="start")
    flow(d, p33, d6, "duplicate /\nout-of-order", start=p33.anchor(370, 380), end=(355, 383), at=(395, 364), anchor="start")
    pair(d, p33, d5, "new epoch", "last epoch", cb=(300, 223), at_ab=(352, 236), at_ba=(328, 268))
    pair(d, p34, d5, "updated state", "rolling windows", cb=(290, 223), at_ab=(346, 196), at_ba=(331, 170))
    pair(d, p35, d5, "next seq", "seq no.", cb=(232, 223), off=6, at_ab=(214, 194), at_ba=(255, 194))
    flow(d, p33, p34, "in-order\nevent", start=(395, 264), end=(395, 156), at=(400, 205), anchor="start")
    flow(d, p34, p35, "event +\nfeatures", at=(318, 132))
    flow(d, p35, d3, "processed\nevent", at=(185, 132))
    return fin(d, y0=88)

# ── Level 2 : 4.0 Summarise Stream under Budget ──────────────────────────────
def dfd_level2_p4():
    d = Drawing(480, 560)
    d3 = Store(15, 480, 150, 26, "D3", "processed-ticks\n(Kafka topic)")
    p5 = Proc(240, 492, 26, "5.0", "Detect\nDrift", ghost=True)
    oper = Ent(352, 478, 118, 34, "System Operator")
    p41 = Proc(90, 400, 36, "4.1", "Assign Window\n& Dispatch")
    p44 = Proc(240, 400, 36, "4.4", "Score\nImportance")
    p43 = Proc(400, 330, 36, "4.3", "Allocate\nWindow\nBudget")
    p42 = Proc(90, 262, 36, "4.2", "Baseline\nSummarisation")
    d6 = Store(330, 236, 142, 26, "D7", "Budget Table\n(weights, reserve)")
    p45 = Proc(240, 250, 36, "4.5", "Retain under\nBudget")
    d4a = Store(15, 168, 150, 26, "D4", "Summary & Metrics\nStore", dup=True)
    d7 = Store(165, 148, 150, 26, "D8", "Window Buffer\n(pins, min-heap)")
    p46 = Proc(240, 66, 36, "4.6", "Close Window\n& Emit")
    d4 = Store(322, 53, 150, 26, "D4", "Summary & Metrics\nStore")
    draw_all(d, d3, p5, oper, p41, p44, p43, p42, d6, p45, d4a, d7, p46, d4)

    flow(d, d3, p41, "processed\nevent", start=(90, 480), end=(90, 436), at=(95, 462), anchor="start")
    flow(d, oper, p41, "window size", start=(380, 512), via=[(380, 540), (180, 540), (180, 470)],
         end=p41.anchor(180, 470), at=(280, 543))
    flow(d, oper, p43, "budget / symbol,\nreserve %", start=(430, 478), end=p43.anchor(430, 400),
         at=(436, 420), anchor="start")
    flow(d, p5, p44, "drift alert\n(transition bonus)", start=(240, 466), end=(240, 436), at=(235, 456), anchor="end")
    flow(d, p5, p43, "drift alert\n(reserve request)", start=(266, 492), via=[(318, 492)],
         end=p43.anchor(318, 492), at=(344, 440), anchor="start")
    flow(d, p41, p44, "event +\nwindow id", at=(165, 412))
    flow(d, p41, p42, "event", start=(90, 364), end=(90, 298), at=(95, 333), anchor="start")
    flow(d, p42, d4a, "uniform, reservoir,\nOHLC records", start=(90, 226), end=(90, 194), at=(95, 214), anchor="start")
    flow(d, p44, d6, "volatility\nweight", start=p44.anchor(320, 330), end=(345, 262), at=(298, 300), anchor="end")
    pair(d, p43, d6, "allocation,\nreserve", "weights", cb=(400, 249), off=7, at_ab=(373, 283), at_ba=(413, 283))
    flow(d, d6, p45, "window\nbudget", start=(330, 249), end=p45.anchor(330, 249), at=(303, 262))
    flow(d, p44, p45, "scored event", start=(240, 364), end=(240, 286), at=(245, 330), anchor="start")
    pair(d, p45, d7, "pins, heap\nentries", "evicted /\ncurrent min", cb=(240, 161), off=7,
         at_ab=(228, 199), at_ba=(252, 199))
    flow(d, d7, p46, "retained\nevents", start=(240, 148), end=(240, 102), at=(245, 128), anchor="start")
    flow(d, p41, p46, "window id\nchanged", start=(54, 400), via=[(8, 400), (8, 66)], end=(204, 66), at=(120, 80))
    flow(d, p46, d4, "adaptive records,\nwindow log", start=(276, 66), end=(322, 66), at=(299, 92))
    return fin(d, y0=18, y1=556)

# ── Level 2 : 5.0 Detect Concept Drift ───────────────────────────────────────
def dfd_level2_p5():
    d = Drawing(480, 460)
    d3 = Store(15, 405, 150, 26, "D3", "processed-ticks\n(Kafka topic)")
    p51 = Proc(90, 300, 36, "5.1", "Normalise\nFeatures")
    d9 = Store(15, 190, 150, 26, "D9", "Reference Means\n(slow EWMA of |r|)")
    p52 = Proc(240, 385, 36, "5.2", "ADWIN Test\n(|return|\nregime)")
    p53 = Proc(240, 215, 36, "5.3", "Page-Hinkley\nTest (volume\nsurge)")
    d8 = Store(178, 287, 132, 26, "D10", "Detector State\n(window, sums)")
    p54 = Proc(400, 300, 36, "5.4", "Gate Alarm &\nRaise Drift\nEvent")
    p4 = Proc(420, 410, 26, "4.0", "Summarise\nStream", ghost=True)
    d4 = Store(325, 160, 148, 26, "D4", "Summary & Metrics\nStore")
    draw_all(d, d3, p51, d9, p52, p53, d8, p54, p4, d4)

    flow(d, d3, p51, "processed\nevent", start=(90, 405), end=(90, 336), at=(95, 382), anchor="start")
    pair(d, p51, d9, "updated\nreference", "reference\n|r|", cb=(90, 203), off=7, at_ab=(78, 248), at_ba=(102, 248))
    flow(d, p51, p52, "|r| / reference", start=p51.anchor(200, 380), end=p52.anchor(110, 330), at=(150, 362), anchor="end")
    flow(d, p51, p53, "volume / vol_ma", start=p51.anchor(200, 220), end=p53.anchor(110, 270), at=(127, 284), anchor="start")
    pair(d, p52, d8, "updated\nwindow", "window", cb=(244, 300), off=7, at_ab=(232, 334), at_ba=(256, 334))
    pair(d, d8, p53, "cum. sums", "updated\nsums", ca=(244, 300), off=7, at_ab=(232, 266), at_ba=(256, 270))
    flow(d, p52, p54, "ADWIN\nalarm", start=p52.anchor(400, 330), end=p54.anchor(320, 380), at=(330, 366))
    flow(d, p53, p54, "Page-Hinkley\nalarm", start=p53.anchor(400, 270), end=p54.anchor(320, 220), at=(330, 248))
    pair(d, p54, d8, "alarm index", "last alarm,\nevent count", cb=(300, 300), off=7, at_ab=(337, 282), at_ba=(337, 322))
    flow(d, p54, p4, "drift alert", start=p54.anchor(415, 400), end=p4.anchor(415, 300), at=(423, 357), anchor="start")
    flow(d, p54, d4, "drift event\n(detector, feature, value)", start=(400, 264), end=(400, 186),
         at=(405, 236), anchor="start")
    return fin(d, y0=145, y1=448)

# ── Legend ───────────────────────────────────────────────────────────────────
def legend():
    d = Drawing(480, 78); frame(d)
    Proc(40, 40, 24, "n.n", "Process").draw(d)
    d.add(String(70, 36, "Process", fontName=FONT, fontSize=8, fillColor=INK))
    Ent(115, 26, 70, 28, "Entity").draw(d)
    d.add(String(115, 12, "External entity", fontName=FONT, fontSize=8, fillColor=INK))
    Store(210, 27, 90, 24, "Dn", "Data store").draw(d)
    d.add(String(210, 12, "Data store", fontName=FONT, fontSize=8, fillColor=INK))
    d.add(Line(320, 40, 370, 40, strokeColor=INK, strokeWidth=0.95)); _arrowhead(d, 320, 40, 370, 40)
    _label(d, 345, 46, "data flow")
    d.add(String(320, 12, "Data flow", fontName=FONT, fontSize=8, fillColor=INK))
    Proc(425, 40, 22, "n.0", "Other", ghost=True).draw(d)
    d.add(String(400, 8, "Process from another branch", fontName=FONT, fontSize=6.6, fillColor=INK))
    return d

# ══════════════════════════════════════════════════════════════════════════════
#  Content
# ══════════════════════════════════════════════════════════════════════════════
MODULES = [
    dict(
        id="M1", name="Data Acquisition & Preprocessing",
        files="common/config.py, common/data.py, common/download.py",
        need="Raw market data from Yahoo Finance contains timezone-naive or mixed timestamps, duplicated "
             "bars, missing values and occasionally invalid prices (e.g. high &lt; low). Every later stage "
             "assumes a clean, chronologically ordered series with a consistent schema, so the system needs a "
             "single module that fetches, cleans and stores the data once. Doing this upstream keeps the "
             "streaming path simple and makes experiments reproducible, because the same stored CSVs can be "
             "replayed any number of times.",
        funcs=["<b>fetch()</b> – downloads OHLCV bars for a symbol (default period 5 d, interval 1 min) with up to "
               "3 retries on network / API errors.",
               "<b>preprocess()</b> – converts the index to UTC, removes duplicate timestamps, sorts "
               "chronologically, forward-fills short gaps (≤ 3 bars), drops rows that remain incomplete and "
               "removes rows with non-positive prices or high &lt; low.",
               "<b>download_all()</b> – processes all configured symbols (AAPL, MSFT, JPM, XOM, TSLA) and keeps both "
               "the original and cleaned CSV per symbol for auditability.",
               "<b>df_to_events() / load_events()</b> – converts stored bars into the standard JSON event schema "
               "(symbol, epoch, ts, open, high, low, close, volume).",
               "<b>config.py</b> – central, environment-overridable settings: Kafka bootstrap server, topic names, "
               "symbols, window length (3600 s), budget per symbol (12) and bar size (60 s)."],
        inp="Symbol list, period, interval (from operator); OHLCV bars from Yahoo Finance.",
        out="data/raw/&lt;SYM&gt;.csv (clean) and &lt;SYM&gt;_original.csv; event dictionaries for replay.",
        iface="Feeds M2 (replay and live modes) and M8 (offline evaluation / benchmark)."),
    dict(
        id="M2", name="Stream Ingestion (Producer & Topic Management)",
        files="producer/stock_producer.py, producer/historical_replay.py, scripts/create_topics.py, "
              "consumer/stock_consumer.py",
        need="The project studies summarisation of a <i>live</i> data stream, so stored bars have to be turned "
             "into a realistic, ordered, fault-tolerant event stream. Market data only arrives during trading "
             "hours, so a replay mechanism is also needed to reproduce a trading week at a controllable speed. "
             "Kafka decouples the data source from the processing stages and lets each stage scale and restart "
             "on its own.",
        funcs=["<b>create_topics.py</b> – creates the four topics (raw-ticks, processed-ticks, summary-ticks, "
               "drift-events) and grows partitions (1 → 5) without data loss.",
               "<b>replay()</b> – merges all symbols into one stream in global time order and paces it by a speed "
               "multiplier (600× = one market minute every 0.1 s; 0 = as fast as possible).",
               "<b>live_loop()</b> – polls Yahoo Finance every <i>interval</i> seconds and publishes only bars newer "
               "than the last one sent for each symbol.",
               "<b>make_producer() / publish()</b> – idempotent producer (acks = all, enable.idempotence, lz4 "
               "compression, batching), keyed by symbol so each stock's events stay ordered within one partition; "
               "delivery callbacks count sent / delivered / failed events.",
               "<b>stock_consumer.py</b> – generic console consumer for inspecting any topic."],
        inp="Clean bars from D1 (replay) or latest bars from Yahoo (live); mode and speed from the operator.",
        out="JSON tick events on the <b>raw-ticks</b> topic (key = symbol); delivery statistics.",
        iface="Reads from M1's store; feeds M3 through Kafka."),
    dict(
        id="M3", name="Stream Processing & Feature Extraction",
        files="processor/stream_processor.py, processor/features.py",
        need="A summariser can only judge how important an event is from its context (how large the move is "
             "relative to recent volatility, whether volume is unusual, and so on). Raw OHLCV ticks carry none "
             "of this information. The stream may also contain malformed, duplicated or late events that would "
             "corrupt the statistics. This module validates every event and adds features to it in O(1) time "
             "and memory per event, which the resource-constrained setting requires.",
        funcs=["<b>EventProcessor.validate()</b> – rejects events with missing fields, non-positive prices, "
               "high &lt; low or negative volume; detects duplicates (same epoch) and out-of-order events per symbol.",
               "<b>SymbolFeatures.update()</b> – incremental features: simple &amp; log return, rolling mean of "
               "close, rolling std of returns, EWMA volatility, volume moving average and z-score (computed "
               "before adding the current bar, so a spike is not diluted), Wilder RSI, short / long SMA.",
               "<b>_Roll</b> – fixed-size rolling window with running sum and sum of squares (O(1) mean / std).",
               "Assigns a per-symbol sequence number and processing timestamp, then republishes to "
               "<b>processed-ticks</b>; keeps ok / invalid / duplicate / out-of-order counters."],
        inp="Raw tick events from the raw-ticks topic.",
        out="Feature-enriched events on the <b>processed-ticks</b> topic; rejection statistics.",
        iface="Consumes from M2; feeds M4, M5, M6 (via M7)."),
    dict(
        id="M4", name="Baseline Summarisation",
        files="summariser/baselines.py",
        need="To show that the adaptive method actually preserves more information, it must be compared "
             "against standard summarisers that use exactly the same memory budget. Baselines also act as a "
             "sanity check: if the adaptive method cannot beat uniform sampling, the scoring is not working.",
        funcs=["<b>UniformSampler</b> – keeps every n-th event (n = 5, giving ≈ 12 events per 1-hour window).",
               "<b>ReservoirSampler</b> – Algorithm R: a fixed-size uniform random sample of 12 events per window.",
               "<b>OHLCAggregator</b> – time-bucket aggregation into one OHLCV bar per 5 minutes "
               "(12 bars / window); flush_partial() emits the incomplete last bar.",
               "All are streaming and per-symbol: process() returns finished records and flush() returns "
               "whatever is still buffered."],
        inp="Processed events (per symbol).",
        out="Summary records tagged method = uniform / reservoir / ohlc.",
        iface="Driven by M7; results evaluated by M8 and shown by M9."),
    dict(
        id="M5", name="Adaptive Summarisation & Budget Allocation",
        files="summariser/adaptive.py",
        need="This is the core contribution of the project. Under a fixed memory budget, equal-interval or random "
             "sampling wastes slots on quiet periods and misses short spikes and turning points. The module "
             "keeps the <i>most informative</i> events of each window and moves budget toward the stocks that "
             "are currently volatile, while still guaranteeing that the total memory used stays within the limit.",
        funcs=["<b>_score()</b> – importance = 0.35·|return|/σ<sub>prev</sub> + 0.10·relative volatility + "
               "0.25·volume anomaly + 0.30·local curvature, plus a +0.3 transition bonus for 10 events after a drift.",
               "<b>_Window.add()</b> – always <i>pins</i> the window open, close, max and min; the remaining slots are "
               "filled from a bounded min-heap that evicts the lowest-scoring event.",
               "<b>BudgetAllocator</b> – global budget = 12 × #stocks with 15 % held as a reserve; per window the rest is "
               "water-filled across stocks by relative volatility with a floor (½ equal share) and a cap (2× equal share).",
               "<b>on_drift()</b> – draws extra slots from the reserve (≤ half of it per stock) and boosts the stock's "
               "weight, decaying linearly over 3 windows.",
               "<b>_close()</b> – emits retained events in time order with their score and reason "
               "(window_open / close / max / min / importance) and logs budget utilisation."],
        inp="Processed events; drift alerts from M6; budget and window size from configuration.",
        out="Summary records tagged method = adaptive; per-window logs (budget, retained, utilisation, boosted).",
        iface="Driven by M7; receives drift signals from M6; evaluated by M8."),
    dict(
        id="M6", name="Concept Drift Detection",
        files="summariser/drift.py",
        need="Markets change regime (for example, calm to volatile, or a sudden surge in volume after news). A "
             "summariser tuned to the old regime keeps the wrong events. The system needs online detectors that "
             "flag such changes as they happen, so that M5 can temporarily raise retention around the transition "
             "and the analyst can be alerted.",
        funcs=["<b>DriftBank.update()</b> – one bank per stock; normalises |log return| by a slow EWMA reference "
               "and volume by its moving average, so detector thresholds do not depend on the stock.",
               "<b>ADWIN</b> (River library, δ = 0.002; built-in fallback) – adaptive windowing that detects a change "
               "in the mean of the normalised |return| (volatility regime shift).",
               "<b>PageHinkley</b> – cumulative-sum test that detects an upward shift in the volume ratio (volume surge).",
               "Gating: no alarms during the first 60 events (warm-up) and at least 30 events between alarms "
               "(cooldown); each alarm becomes a drift event (symbol, epoch, detector, feature, value)."],
        inp="Processed events (log_return, volume, vol_ma).",
        out="Drift events on <b>drift-events</b> / drift.jsonl; drift alerts to M5.",
        iface="Runs inside M7 next to M4 and M5; results shown in M9."),
    dict(
        id="M7", name="Summary Service (Orchestration & Output)",
        files="summariser/summary_service.py",
        need="M4, M5 and M6 are pure algorithmic components without any Kafka code, which keeps them testable. "
             "A service layer is needed to run all of them on the same event stream, give every method the "
             "same budget so the comparison is fair, publish the results and record the runtime metrics that the "
             "resource-constraint experiments depend on.",
        funcs=["<b>SummaryEngine</b> – derives equal budgets (uniform every n = ceil(window / bar / budget), OHLC bar = "
               "window / budget) and passes each processed event to every summariser and the drift bank.",
               "Consumes <b>processed-ticks</b> (consumer group summariser) and publishes to <b>summary-ticks</b> and "
               "<b>drift-events</b>.",
               "Appends processed.jsonl, summary.jsonl, drift.jsonl and windows.jsonl in data/out.",
               "Every 2 s writes metrics.json: raw / retained counts, compression per method, throughput, "
               "p50 / p99 latency, consumer lag, CPU %, RSS memory and budget utilisation.",
               "Graceful shutdown on SIGINT / SIGTERM: flushes partial windows so no retained event is lost."],
        inp="processed-ticks; window and budget arguments.",
        out="summary-ticks, drift-events topics; data/out/*.jsonl and metrics.json.",
        iface="Hosts M4, M5 and M6; its output files are read by M8 and M9."),
    dict(
        id="M8", name="Evaluation, Benchmarking & Monitoring",
        files="analytics/evaluation.py, analytics/benchmark.py, analytics/ingestion_check.py",
        need="Compression alone says nothing about quality. The project must show <i>how much information</i> each "
             "summary keeps and <i>at what cost</i>. This module measures reconstruction accuracy, event "
             "recall and downstream task quality, and also checks that ingestion is correct (no loss, no "
             "duplicates, correct ordering), so that the reported results can be trusted.",
        funcs=["<b>evaluate_symbol()</b> – retained %, compression ratio, byte savings; MAE / RMSE / MAPE of the "
               "piece-wise linear reconstruction; recall of extrema, price spikes and volume anomalies.",
               "<b>Anomaly F1</b> – compares anomalies detected on the summary with those detected on the raw stream "
               "(one-to-one interval matching).",
               "<b>Forecasting</b> – ridge AR(5) on log returns, trained on raw vs. summary-interpolated data, tested on "
               "the last 30 % of raw data (RMSE, direction accuracy, naive baseline).",
               "<b>benchmark.py</b> – throughput, latency p50 / p95 / p99, CPU utilisation and peak memory per method, "
               "plus scale sweeps over budget and number of stocks.",
               "<b>ingestion_check.py</b> – message counts, duplicates, ordering, key → partition consistency and consumer lag."],
        inp="data/out processed and summary records; Kafka topics (ingestion check).",
        out="evaluation.json, benchmark.json; console reports for the operator.",
        iface="Reads M7's outputs; results displayed in M9 and used in the report."),
    dict(
        id="M9", name="Visualisation Dashboard",
        files="dashboard/app.py",
        need="Analysts need to see what the summariser kept and why, when drift occurred, and whether the "
             "system is keeping up with the stream. Raw JSONL files are not usable for this, so an interactive "
             "view is needed both for monitoring and for presenting results.",
        funcs=["<b>Stock Monitor</b> tab – price series with the retained events of each method overlaid, drift markers, "
               "and per-window budget / utilisation.",
               "<b>System &amp; Evaluation</b> tab – live metrics (throughput, latency, lag, CPU, memory, compression) "
               "and evaluation / benchmark comparison tables and charts.",
               "Stock / method selection and optional auto-refresh for live viewing while the pipeline runs."],
        inp="data/out/*.jsonl, metrics.json, evaluation.json, benchmark.json; user selections.",
        out="Interactive Streamlit web views.",
        iface="Read-only consumer of M7 / M8 outputs."),
    dict(
        id="M10", name="Integration & Testing",
        files="common/pipeline.py, common/synthetic.py, run_demo.py, scripts/run_pipeline.sh, tests/test_all.py",
        need="Kafka and live market data are not always available (offline grading, CI, weekends), and "
             "algorithms must be verified on data with <i>known</i> anomalies. This module runs the complete "
             "pipeline in-process and on synthetic data, so correctness can be checked deterministically.",
        funcs=["<b>Pipeline</b> – Kafka-free composition of M3 → M4 / M5 / M6 for offline runs.",
               "<b>synthetic.generate()</b> – market data with volatility regimes, volume spikes and injected jumps "
               "(ground-truth labels).",
               "<b>run_demo.py</b> – synthetic or real data → features → 4 summarisers → drift → evaluation.",
               "<b>run_pipeline.sh</b> – end-to-end run on local Kafka; <b>tests/</b> – 18 unit / integration tests."],
        inp="Synthetic or stored data.",
        out="Test results; demo outputs in data/out.",
        iface="Exercises M1 and M3–M8 together."),
]

LEVEL1_PROCS = [
    ["1.0", "Acquire &amp; Preprocess Data", "M1", "Downloads OHLCV bars, cleans them and stores them as CSV (D1)."],
    ["2.0", "Publish Event Stream", "M2", "Replays D1 in time order or polls live bars; publishes keyed events to D2."],
    ["3.0", "Process Stream &amp; Extract Features", "M3", "Validates, de-duplicates, orders and enriches events; writes D3."],
    ["4.0", "Summarise Stream under Budget", "M4, M5, M7", "Runs the baseline and adaptive summarisers under equal budgets; writes D4."],
    ["5.0", "Detect Concept Drift", "M6", "ADWIN / Page-Hinkley per stock; sends alerts to 4.0 and drift events to D4."],
    ["6.0", "Evaluate &amp; Benchmark", "M8", "Computes information-preservation and performance metrics; reports to operator."],
    ["7.0", "Visualise Results", "M9", "Serves the dashboard views requested by the analyst."],
]

STORES = [
    ["D1", "Clean Price Store", "data/raw/*.csv", "timestamp, open, high, low, close, volume"],
    ["D2", "raw-ticks", "Kafka topic, 5 partitions, key = symbol", "symbol, epoch, ts, open, high, low, close, volume"],
    ["D3", "processed-ticks", "Kafka topic, 5 partitions", "raw fields + seq, simple / log return, roll_mean, roll_std, "
                                                             "ewma_vol, vol_ma, vol_z, rsi, sma_short, sma_long"],
    ["D4", "Summary &amp; Metrics Store", "summary-ticks, drift-events topics; data/out/*.jsonl, *.json",
     "summary record (+ method, wid, score, reason); drift event; window log; metrics"],
    ["D5", "Rejection Statistics", "in-memory counters", "ok, invalid, duplicate, out_of_order"],
    ["D6", "Per-Symbol State", "in-memory, per symbol", "last epoch, seq, rolling windows, EWMA variance, RSI averages"],
    ["D7", "Budget Table", "in-memory, last 4 windows", "weights, allocation per stock, reserve left, extra slots"],
    ["D8", "Window Buffer", "in-memory, per stock", "pinned open / close / max / min, bounded min-heap of scored events"],
    ["D9", "Reference Means", "in-memory, per stock", "slow EWMA of |log return|"],
    ["D10", "Detector State", "in-memory, per stock", "ADWIN window, Page-Hinkley sums, event count, last alarm index"],
]

def module_block(m):
    out = [P(f"{m['id']}. {m['name']}", H2),
           P(f"<b>Need for the module.</b> {m['need']}"),
           P("<b>Functions.</b>")]
    out += bullets(m["funcs"])
    out.append(Spacer(1, 4))
    out.append(KeepTogether([table([["Source files", m["files"]], ["Inputs", m["inp"]], ["Outputs", m["out"]],
                      ["Interfaces", m["iface"]]], [3.0 * cm, 13.9 * cm], header=False, bold_first_col=True)]))
    out.append(Spacer(1, 8))
    return out

def on_page(c, doc):
    c.saveState()
    c.setFont("Times-Italic", 9); c.setFillColor(HexColor("#5a6675"))
    c.drawString(2 * cm, 1.2 * cm, "Adaptive Stock Stream — Component 5: Module Specification")
    c.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
    c.setStrokeColor(GRID); c.setLineWidth(0.5)
    c.line(2 * cm, 1.55 * cm, A4[0] - 2 * cm, 1.55 * cm)
    c.restoreState()

def figure(drawing, caption):
    return KeepTogether([drawing, P(caption, CAP)])

def build():
    s = []
    s += [Spacer(1, 1.2 * cm), P("Component 5: Module Specification", TITLE), Spacer(1, 4),
          P("Adaptive Information-Preserving Summarisation for<br/>Resource-Constrained Data Streams "
            "(Kafka + Yahoo Finance)", SUB), Spacer(1, 16)]

    s.append(P("1. Introduction", H1))
    s.append(P("The system ingests one-minute stock market bars for five stocks (AAPL, MSFT, JPM, XOM, TSLA) "
               "as a Kafka stream and summarises it under a fixed memory budget of 12 events per stock per "
               "1-hour window (about 5× compression). It aims to keep the events that carry the most "
               "information: price spikes, turning points, volume anomalies and regime changes. The work is split "
               "into ten modules with clear inputs and outputs. The algorithmic modules (M3–M6) contain no "
               "Kafka code, so they can be tested on their own and reused offline. Section 2 explains why each "
               "module is needed and what it does in detail, and Section 3 shows how data flows between the "
               "modules through Level 0, Level 1 and Level 2 data flow diagrams."))
    s.append(Spacer(1, 4))
    s.append(table([["ID", "Module", "Primary responsibility", "Key files"]] +
                   [["M1", "Data Acquisition &amp; Preprocessing", "Fetch, clean and store market data", "common/data.py"],
                    ["M2", "Stream Ingestion", "Replay / live publishing to Kafka; topic setup", "producer/stock_producer.py"],
                    ["M3", "Stream Processing", "Validation and O(1) incremental features", "processor/stream_processor.py"],
                    ["M4", "Baseline Summarisation", "Uniform, reservoir, OHLC under equal budget", "summariser/baselines.py"],
                    ["M5", "Adaptive Summarisation", "Importance scoring, pinning, budget allocation", "summariser/adaptive.py"],
                    ["M6", "Concept Drift Detection", "ADWIN and Page-Hinkley per stock", "summariser/drift.py"],
                    ["M7", "Summary Service", "Orchestration, publishing, runtime metrics", "summariser/summary_service.py"],
                    ["M8", "Evaluation &amp; Benchmarking", "Information-preservation and performance metrics", "analytics/*.py"],
                    ["M9", "Visualisation Dashboard", "Interactive monitoring and comparison", "dashboard/app.py"],
                    ["M10", "Integration &amp; Testing", "Offline pipeline, synthetic data, tests", "common/pipeline.py, tests/"]],
                   [1.1 * cm, 4.3 * cm, 6.4 * cm, 5.1 * cm]))
    s.append(P("Table 1 – Module overview", CAP))

    s.append(PageBreak())
    s.append(P("2. Module Specifications", H1))
    s.append(P("For each module, the specification states why the module is needed, lists its functions with the "
               "classes and functions that implement them, and gives its inputs, outputs and interfaces with "
               "the other modules."))
    for m in MODULES:
        s += module_block(m)

    s.append(P("2.1 Module interaction summary", H2))
    s.append(table([["Producer module", "Channel", "Consumer module(s)", "Content"],
                    ["M1", "D1 data/raw CSV", "M2, M8, M10", "Clean OHLCV bars"],
                    ["M2", "raw-ticks topic", "M3, M8 (ingestion check)", "Raw tick events keyed by symbol"],
                    ["M3", "processed-ticks topic", "M7 (→ M4, M5, M6)", "Validated, feature-enriched events"],
                    ["M6", "function call", "M5", "Drift alert → reserve slots, weight boost, score bonus"],
                    ["M7", "summary-ticks, drift-events, data/out", "M8, M9", "Summaries, drift events, window logs, metrics"],
                    ["M8", "data/out/evaluation.json, benchmark.json", "M9, operator", "Evaluation and benchmark results"]],
                   [3.0 * cm, 5.0 * cm, 4.0 * cm, 4.9 * cm]))
    s.append(P("Table 2 – Inter-module communication", CAP))

    # ── DFDs ──
    s.append(P("3. Data Flow Diagrams", H1))
    s.append(P("The DFDs use Yourdon–DeMarco notation. Processes are numbered hierarchically (0 → 1.0 … 7.0 → "
               "3.1 … 3.5), every data flow is labelled with the data it carries, and data stores are numbered "
               "D1–D10. A diagonal mark on an external entity, or an extra bar on a data store, marks a "
               "duplicate symbol drawn twice to avoid crossing lines. A dashed circle in a Level 2 diagram is a "
               "process from another branch, shown only to place the flows that cross the boundary. Each child "
               "diagram is balanced with its parent: every flow entering or leaving a parent process appears "
               "on its decomposition."))
    s.append(figure(legend(), "Figure 1 – DFD notation used"))

    s.append(PageBreak())
    s.append(P("3.1 Level 0 DFD (Context Diagram)", H2))
    s.append(P("The context diagram treats the whole system as a single process (0) and shows its three external "
               "entities: Yahoo Finance API, which supplies price data; the System Operator, who configures runs and "
               "receives evaluation reports; and the Analyst, who uses the dashboard."))
    s.append(figure(dfd_level0(), "Figure 2 – Level 0 DFD (context diagram)"))
    s.append(table([["External entity", "Input to system", "Output from system"],
                    ["Yahoo Finance API", "OHLCV price bars (historical and live)", "—"],
                    ["System Operator", "Run configuration: symbols, period, interval, mode, speed, budget, window", "Evaluation &amp; benchmark reports"],
                    ["Analyst / Dashboard User", "View selections (stock, method, auto-refresh)", "Dashboard views: summaries, drift alerts, metrics"]],
                   [4.0 * cm, 6.9 * cm, 6.0 * cm]))
    s.append(P("Table 3 – Context-level data flows", CAP))

    s.append(PageBreak())
    s.append(P("3.2 Level 1 DFD", H2))
    s.append(figure(dfd_level1(), "Figure 3 – Level 1 DFD"))
    s.append(P("Level 1 breaks process 0 into the seven major processes of the pipeline. Data moves from top to "
               "bottom: acquisition (1.0) → publishing (2.0) → feature extraction (3.0) → summarisation (4.0), with "
               "drift detection (5.0) running alongside it → evaluation (6.0) and visualisation (7.0). The Kafka topics "
               "D2 and D3 are the persistent stores that decouple the stages."))
    s.append(table([["No.", "Process", "Module", "Description"]] + LEVEL1_PROCS,
                   [1.1 * cm, 4.6 * cm, 2.2 * cm, 9.0 * cm]))
    s.append(P("Table 4 – Level 1 processes", CAP))
    s.append(P("<b>Balancing with Level 0.</b> The external flows from Level 0 all appear on Level 1, split "
               "into their parts: <i>OHLCV price bars</i> → historical bars (1.0) + live bars (2.0); <i>run "
               "configuration</i> → symbols / period / interval (1.0) + mode / speed (2.0) + budget / window size "
               "(4.0); <i>evaluation &amp; benchmark reports</i> ← 6.0; <i>dashboard views / view selections</i> ↔ 7.0."))

    s.append(PageBreak())
    s.append(P("3.3 Level 2 DFD – Process 3.0: Process Stream &amp; Extract Features", H2))
    s.append(P("Each raw message is decoded (3.1) and checked against the schema and price rules (3.2), then "
               "checked for duplicates and ordering against the last epoch seen for that symbol (3.3). Accepted "
               "events update the per-symbol incremental state (3.4) and are published with a sequence number "
               "(3.5). Rejected events are only counted (D5), so a bad message never stops the stream."))
    s.append(figure(dfd_level2_p3(), "Figure 4 – Level 2 DFD for process 3.0"))
    s.append(table([["No.", "Process", "Function / logic"],
                    ["3.1", "Consume &amp; Deserialise", "Poll raw-ticks (group stream-processor); JSON-decode; malformed → D5."],
                    ["3.2", "Validate Event", "Required fields present; prices &gt; 0; high ≥ low; volume ≥ 0."],
                    ["3.3", "Check Duplicates &amp; Ordering", "Compare epoch with last epoch of the symbol (D6): equal → duplicate, smaller → out-of-order."],
                    ["3.4", "Compute Incremental Features", "Returns, rolling mean / std, EWMA vol, volume MA &amp; z-score, RSI, SMA in O(1)."],
                    ["3.5", "Publish Processed Event", "Attach seq + processed_at; produce to processed-ticks keyed by symbol (lz4)."]],
                   [1.1 * cm, 4.6 * cm, 11.2 * cm]))
    s.append(P("Table 5 – Level 2 processes of 3.0", CAP))

    s.append(PageBreak())
    s.append(P("3.4 Level 2 DFD – Process 4.0: Summarise Stream under Budget", H2))
    s.append(P("Each processed event is assigned to its 1-hour window and sent both to the baseline summarisers "
               "(4.2) and to the adaptive path. In the adaptive path, the event is scored (4.4) and kept or evicted "
               "under the window budget (4.5), using the allocation that 4.3 computes from the volatility weights "
               "and the drift reserve. When the window id changes, 4.6 closes the window and emits the retained "
               "events. Drift alerts from 5.0 raise the stock's budget (4.3) and add a transition bonus to "
               "the next scores (4.4)."))
    s.append(figure(dfd_level2_p4(), "Figure 5 – Level 2 DFD for process 4.0"))
    s.append(table([["No.", "Process", "Function / logic"],
                    ["4.1", "Assign Window &amp; Dispatch", "wid = epoch ÷ window_seconds; dispatch to each method; detect window change."],
                    ["4.2", "Baseline Summarisation", "Uniform (every 5th), reservoir (12 / window), OHLC (5-min bars) under the same budget."],
                    ["4.3", "Allocate Window Budget", "Water-filling over volatility weights, floor ½ and cap 2× equal share; 15 % reserve; drift grants ≤ ½ reserve."],
                    ["4.4", "Score Importance", "0.35 return/σ + 0.10 rel. volatility + 0.25 volume anomaly + 0.30 curvature (+0.3 after drift)."],
                    ["4.5", "Retain under Budget", "Pin open / close / max / min; bounded min-heap keeps the highest scores."],
                    ["4.6", "Close Window &amp; Emit", "Emit retained events in time order with score and reason; log budget utilisation."]],
                   [1.1 * cm, 4.6 * cm, 11.2 * cm]))
    s.append(P("Table 6 – Level 2 processes of 4.0", CAP))

    s.append(P("3.5 Level 2 DFD – Process 5.0: Detect Concept Drift", H2))
    s.append(P("Features are normalised against slow per-stock references (5.1) so that one set of detector "
               "parameters works for all stocks. ADWIN watches the volatility regime (5.2) and Page-Hinkley "
               "watches for volume surges (5.3). Process 5.4 applies the warm-up and cooldown rules and then raises "
               "a drift event, which is stored and also sent as an alert to process 4.0."))
    s.append(figure(dfd_level2_p5(), "Figure 6 – Level 2 DFD for process 5.0"))
    s.append(table([["No.", "Process", "Function / logic"],
                    ["5.1", "Normalise Features", "x = min(|r| / EWMA<sub>0.001</sub>(|r|), 10); v = min(volume / vol_ma, 10)."],
                    ["5.2", "ADWIN Test", "Adaptive window (δ = 0.002); alarm when the means of two sub-windows differ significantly."],
                    ["5.3", "Page-Hinkley Test", "Cumulative deviation test for an upward shift of the volume ratio."],
                    ["5.4", "Gate Alarm &amp; Raise Drift Event", "Ignore first 60 events; ≥ 30 events between alarms; emit (symbol, epoch, detector, feature, value)."]],
                   [1.1 * cm, 4.6 * cm, 11.2 * cm]))
    s.append(P("Table 7 – Level 2 processes of 5.0", CAP))

    s.append(P("3.6 Data Store Dictionary", H2))
    s.append(table([["Store", "Name", "Physical form", "Contents"]] + STORES,
                   [1.3 * cm, 3.6 * cm, 4.6 * cm, 7.4 * cm]))
    s.append(P("Table 8 – Data stores referenced in the DFDs", CAP))

    merged = []
    for item in s:
        if isinstance(item, Paragraph) and item.style is CAP and merged and isinstance(merged[-1], Table):
            merged[-1] = KeepTogether([merged[-1], item])
        else:
            merged.append(item)
    s, i = [], 0
    while i < len(merged):   # glue each heading to the block that follows it
        it = merged[i]
        if isinstance(it, Paragraph) and it.style in (H1, H2) and i + 1 < len(merged):
            s.append(KeepTogether([it, merged[i + 1]])); i += 2
        else:
            s.append(it); i += 1
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=2 * cm,
                            title="Component 5: Module Specification", author="Adaptive Stock Stream")
    doc.build(s, onFirstPage=on_page, onLaterPages=on_page)
    print("wrote", OUT)

if __name__ == "__main__":
    build()
