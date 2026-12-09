"""Draw DRWPA-DWG-PID-0200, the Copper Canyon Dam P&IDs, as one A3 PDF in library/drwpa/drawings/.

    python3 rca-demo/build/draw_pids.py

Nine sheets: legend, water conveyance, unit (water path, governor, generator), bearings, cooling
water, governor HPU, control and protection, and a two-sheet instrument index.

The owner's tags are the SCADA point names (common/namespace.py: point_names()), the topics and
ranges come from the same file. Alarm and trip limits are copied from scada/main.py (ALARMS,
UNIT_LIMITS), damsim/model.py and chplc/model.py: change them together. The CH instrument tags
(teal, Ux-TE-341B ...) exist only on this drawing; the CH PLC publishes by topic, not by tag.
"""

import math
import os
import sys

from reportlab.lib import colors
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(REPO, "common"))
import namespace as NS  # noqa: E402

DOC = "DRWPA-DWG-PID-0200"
REV, DATE = "D", "2026-09-18"
OUT = os.path.join(os.path.dirname(HERE), "library", "drwpa", "drawings",
                   f"{DOC}_Copper-Canyon-Dam_P-and-IDs_Rev{REV}.pdf")
SHEETS = 9

BROWN = colors.HexColor("#7a4a12")
SAND = colors.HexColor("#f6ece0")
TEAL = colors.HexColor("#0f6e6e")
INK = colors.HexColor("#1d1d1b")
GREY = colors.HexColor("#6b6b66")
RULE = colors.HexColor("#c9c7c0")
STEEL = colors.HexColor("#d9d7cf")
WATER = colors.HexColor("#2f6db3")
WET = colors.HexColor("#dfe9f5")
OIL = colors.HexColor("#b07a18")
OILFILL = colors.HexColor("#f5e8c8")
POWER = colors.HexColor("#8a1f1f")
WHITE = colors.white
PW, PH = 420.0, 297.0          # A3 landscape, all drawing coordinates in mm
R = 4.6                        # instrument bubble radius

CUST = {t["path"]: t for t in NS.customer_tags()}
POINT = NS.point_names()
CHTAG = {t["path"]: t for t in NS.ch_tags()}


def clean(s):
    """Helvetica (WinAnsi) has no >=, <=, minus or arrows."""
    for a, b in (("≥", ">="), ("≤", "<="), ("−", "-"), ("→", "->"), ("Δ", "d"), ("…", "...")):
        s = s.replace(a, b)
    return s


# ----------------------------------------------------------------------------- drawing helpers
def txt(c, x, y, s, size=2.2, col=INK, bold=False, anchor="l", italic=False):
    c.setFillColor(col)
    c.setFont("Helvetica-Bold" if bold else "Helvetica-Oblique" if italic else "Helvetica", size)
    {"l": c.drawString, "c": c.drawCentredString, "r": c.drawRightString}[anchor](x, y, clean(str(s)))


def lines(c, x, y, rows, size=2.2, col=INK, lead=None, anchor="l", bold=False):
    for i, s in enumerate(rows):
        txt(c, x, y - i * (lead or size * 1.35), s, size, col, bold, anchor)


def poly(c, pts, col=INK, lw=0.25, dash=None, fill=None, close=False):
    c.setStrokeColor(col)
    c.setLineWidth(lw)
    c.setDash(dash or [])
    p = c.beginPath()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    if close:
        p.close()
    if fill is not None:
        c.setFillColor(fill)
    c.drawPath(p, stroke=1, fill=0 if fill is None else 1)
    c.setDash([])


def head(c, x, y, ang, col, s=1.9):
    p = c.beginPath()
    p.moveTo(x, y)
    p.lineTo(x - s * math.cos(ang - 0.38), y - s * math.sin(ang - 0.38))
    p.lineTo(x - s * math.cos(ang + 0.38), y - s * math.sin(ang + 0.38))
    p.close()
    c.setFillColor(col)
    c.drawPath(p, stroke=0, fill=1)


def pipe(c, pts, col=WATER, lw=0.7, arrow=True, mid=True, dash=None):
    """A process line with flow arrows (at the end, and in the middle of long runs)."""
    poly(c, pts, col, lw, dash)
    for i in range(len(pts) - 1):
        (x1, y1), (x2, y2) = pts[i], pts[i + 1]
        a = math.atan2(y2 - y1, x2 - x1)
        d = math.hypot(x2 - x1, y2 - y1)
        if arrow and i == len(pts) - 2:
            head(c, x2, y2, a, col, 2.2)
        elif mid and d > 34:
            head(c, (x1 + x2) / 2 + math.cos(a), (y1 + y2) / 2 + math.sin(a), a, col, 2.2)


def sig(c, pts, col=INK, arrow=False):
    """Instrument signal (dashed)."""
    poly(c, pts, col, 0.22, [1.3, 0.8])
    if arrow:
        (x1, y1), (x2, y2) = pts[-2], pts[-1]
        head(c, x2, y2, math.atan2(y2 - y1, x2 - x1), col, 1.5)


def lead(c, pts, col=INK):
    """Connection of an instrument to the process (thin solid)."""
    poly(c, pts, col, 0.22)


def box(c, x, y, w, h, fill=None, col=INK, lw=0.3, dash=None, r=0):
    c.setStrokeColor(col)
    c.setLineWidth(lw)
    c.setDash(dash or [])
    if fill is not None:
        c.setFillColor(fill)
    if r:
        c.roundRect(x, y, w, h, r, stroke=1, fill=0 if fill is None else 1)
    else:
        c.rect(x, y, w, h, stroke=1, fill=0 if fill is None else 1)
    c.setDash([])


def bubble(c, x, y, top, num="", kind="field", col=INK):
    """ISA-5.1 bubble. field: circle; panel: circle in a square (SCADA shared display);
    plc: diamond in a square (controller logic); comp: hexagon (computed in the CH PLC)."""
    c.setStrokeColor(col)
    c.setLineWidth(0.28)
    c.setFillColor(WHITE)
    if kind in ("panel", "plc"):
        c.rect(x - R, y - R, 2 * R, 2 * R, stroke=1, fill=1)
    if kind == "plc":
        poly(c, [(x - R, y), (x, y + R), (x + R, y), (x, y - R)], col, 0.28, close=True)
    elif kind == "comp":
        h = R * 0.92
        poly(c, [(x - R, y), (x - R / 2, y + h), (x + R / 2, y + h), (x + R, y), (x + R / 2, y - h), (x - R / 2, y - h)],
             col, 0.28, fill=WHITE, close=True)
    else:
        c.circle(x, y, R, stroke=1, fill=1)
    if kind in ("panel", "comp"):
        c.setLineWidth(0.2)
        c.line(x - R, y, x + R, y)
    s = 2.25 if len(top) <= 3 else 1.95 if len(top) == 4 else 1.7
    txt(c, x, y + 0.75, top, s, col, True, "c")
    txt(c, x, y - 2.75, num, 1.95 if len(str(num)) <= 4 else 1.7, col, False, "c")


def interlock(c, x, y, n=1):
    poly(c, [(x - 3.4, y), (x, y + 3.4), (x + 3.4, y), (x, y - 3.4)], POWER, 0.3, fill=WHITE, close=True)
    txt(c, x, y - 0.8, f"I{n}", 2.1, POWER, True, "c")


def valve(c, x, y, act=None, vert=False, col=INK, check=False, s=2.8):
    """Bowtie valve at (x, y) on a horizontal (or vertical) line. act: hand, piston, motor."""
    c.saveState()
    c.translate(x, y)
    if vert:
        c.rotate(90)
    poly(c, [(-s, s * 0.62), (-s, -s * 0.62), (0, 0)], col, 0.28, fill=col if check else WHITE, close=True)
    poly(c, [(s, s * 0.62), (s, -s * 0.62), (0, 0)], col, 0.28, fill=WHITE, close=True)
    if act:
        c.setStrokeColor(col)
        c.setLineWidth(0.28)
        c.line(0, 0, 0, 4.5)
        if act == "hand":
            c.line(-2, 4.5, 2, 4.5)
        elif act == "piston":
            c.setFillColor(WHITE)
            c.rect(-2.2, 4.5, 4.4, 3, stroke=1, fill=1)
            c.line(-2.2, 6, 2.2, 6)
        elif act == "motor":
            c.setFillColor(WHITE)
            c.circle(0, 6.3, 1.9, stroke=1, fill=1)
            txt(c, 0, 5.6, "M", 1.9, col, True, "c")
    c.restoreState()


def butterfly(c, x, y, col=INK):
    c.setStrokeColor(col)
    c.setLineWidth(0.3)
    c.line(x - 2.2, y - 3, x - 2.2, y + 3)
    c.line(x + 2.2, y - 3, x + 2.2, y + 3)
    c.line(x - 2.2, y - 2.4, x + 2.2, y + 2.4)
    c.setFillColor(col)
    c.circle(x, y, 0.7, stroke=0, fill=1)
    c.line(x, y, x, y + 4.5)
    c.setFillColor(WHITE)
    c.rect(x - 2.2, y + 4.5, 4.4, 3, stroke=1, fill=1)
    c.line(x - 2.2, y + 6, x + 2.2, y + 6)


def pump(c, x, y, r=3.8, up=True, col=INK):
    c.setStrokeColor(col)
    c.setLineWidth(0.3)
    c.setFillColor(WHITE)
    c.circle(x, y, r, stroke=1, fill=1)
    k = r * 0.62
    pts = [(x - k, y - k * 0.7), (x + k, y - k * 0.7), (x, y + k)] if up else [(x - k * 0.7, y + k), (x - k * 0.7, y - k), (x + k, y)]
    poly(c, pts, col, 0.25, close=True)


def motor(c, x, y, col=INK):
    c.setStrokeColor(col)
    c.setLineWidth(0.3)
    c.setFillColor(WHITE)
    c.circle(x, y, 2.6, stroke=1, fill=1)
    txt(c, x, y - 0.8, "M", 2.2, col, True, "c")


def cooler(c, x, y, r=4.2, col=INK):
    """Heat exchanger: circle with a zigzag."""
    c.setStrokeColor(col)
    c.setLineWidth(0.3)
    c.setFillColor(WHITE)
    c.circle(x, y, r, stroke=1, fill=1)
    k = r * 0.55
    poly(c, [(x - r, y), (x - k, y), (x - k / 2, y + k), (x + k / 2, y - k), (x + k, y), (x + r, y)], col, 0.28)


def conn(c, x, y, w, l1, l2="", left=False, col=INK):
    """Off-sheet connector, 7 mm high, arrow-shaped. (x, y) is the middle of its left side."""
    h = 3.5
    if left:
        pts = [(x + w, y + h), (x + 3, y + h), (x, y), (x + 3, y - h), (x + w, y - h)]
    else:
        pts = [(x, y + h), (x + w - 3, y + h), (x + w, y), (x + w - 3, y - h), (x, y - h)]
    poly(c, pts, col, 0.3, fill=SAND, close=True)
    cx = x + w / 2 + (0.8 if left else -0.8)
    txt(c, cx, y + 0.5 if l2 else y - 0.7, l1, 1.9, INK, True, "c")
    if l2:
        txt(c, cx, y - 2.2, l2, 1.7, INK, False, "c")


def fit(s, size, w, bold=False):
    f = "Helvetica-Bold" if bold else "Helvetica"
    s = clean(str(s))
    while size > 1.5 and stringWidth(s, f, size) > w - 1.2:
        size -= 0.05
    return size


def cut(s, size, w, bold=False):
    """Shorten a text that does not fit its cell even at the smallest size."""
    f = "Helvetica-Bold" if bold else "Helvetica"
    s = clean(str(s))
    if stringWidth(s, f, size) <= w - 1.2:
        return s
    while s and stringWidth(s + "...", f, size) > w - 1.2:
        s = s[:-1]
    return s.rstrip(" ,;(") + "..."


def table(c, x, ytop, widths, rows, header, size=1.9, rh=3.7, accent=BROWN, colors_=None):
    """rows: lists of strings; colors_: optional text colour per row. Returns the bottom y."""
    w = sum(widths)
    c.setFillColor(accent)
    c.rect(x, ytop - rh, w, rh, stroke=0, fill=1)
    xx = x
    for h, cw in zip(header, widths):
        txt(c, xx + 0.8, ytop - rh + 1.1, h, fit(h, size, cw, True), WHITE, True)
        xx += cw
    y = ytop - rh
    for i, row in enumerate(rows):
        y -= rh
        if i % 2:
            c.setFillColor(colors.HexColor("#f4f3ee"))
            c.rect(x, y, w, rh, stroke=0, fill=1)
        xx = x
        col = colors_[i] if colors_ else INK
        for j, (cell, cw) in enumerate(zip(row, widths)):
            fs = fit(cell, size, cw, j == 0)
            txt(c, xx + 0.8, y + 1.1, cut(cell, fs, cw, j == 0), fs, col, j == 0)
            xx += cw
    c.setStrokeColor(RULE)
    c.setLineWidth(0.15)
    xx = x
    for cw in widths[:-1]:
        xx += cw
        c.line(xx, ytop - rh, xx, y)
    c.setStrokeColor(INK)
    c.setLineWidth(0.25)
    c.rect(x, y, w, ytop - y)
    return y


def frame(c, n, code, title):
    c.scale(mm, mm)
    c.setStrokeColor(INK)
    c.setLineWidth(0.5)
    c.rect(8, 8, PW - 16, PH - 16)
    x0, y0, bw, bh = PW - 8 - 150, 8, 150, 26
    c.setLineWidth(0.3)
    c.setFillColor(WHITE)
    c.rect(x0, y0, bw, bh, stroke=1, fill=1)
    c.line(x0, y0 + 17, x0 + bw, y0 + 17)
    c.line(x0, y0 + 8, x0 + bw, y0 + 8)
    c.line(x0 + 104, y0, x0 + 104, y0 + 17)
    txt(c, x0 + 2.5, y0 + 20, "DESERT RIVER WATER & POWER AUTHORITY", 3.3, BROWN, True)
    txt(c, x0 + bw - 2.5, y0 + 20, "Copper Canyon Dam", 2.6, GREY, anchor="r")
    txt(c, x0 + 2.5, y0 + 13.2, "PIPING AND INSTRUMENTATION DIAGRAM", 2.0, GREY)
    txt(c, x0 + 2.5, y0 + 9.6, title, fit(title, 2.9, 100, True), INK, True)
    txt(c, x0 + 106.5, y0 + 13.2, "Sheet", 2.0, GREY)
    txt(c, x0 + 106.5, y0 + 9.6, f"{code}   ({n} of {SHEETS})", 2.9, INK, True)
    txt(c, x0 + 2.5, y0 + 4.6, f"{DOC}    Rev {REV}    {DATE}", 2.6, INK, True)
    txt(c, x0 + 2.5, y0 + 1.6, "As built after the CH monitoring PLC retrofit (MOC-2026-007)", 1.9, GREY)
    txt(c, x0 + 106.5, y0 + 4.6, "Units 1-3 typical: x = 1, 2, 3", 2.0, INK)
    txt(c, x0 + 106.5, y0 + 1.6, "Not to scale", 1.9, GREY)
    txt(c, 12, 10, "Owner's drawing. Fictional, for training only.", 1.9, GREY, italic=True)
    txt(c, 14, 281, f"{code}   {title}", 4.4, BROWN, True)


def notes(c, rows, x=14, y=38, title="Notes"):
    txt(c, x, y, title, 2.5, BROWN, True)
    for i, s in enumerate(rows):
        txt(c, x, y - 4 - i * 3.5, s, 2.1)


# ----------------------------------------------------------------------------- instrument data
# sheet, device, alarm / trip text, per customer tag (plant paths; unit keys without the prefix)
PLANT = {
    "Reservoir/Level": ("PID-01", "Radar level transmitter LT-101", "HH 420.5 / H 419 / L 387 / LL 385 m"),
    "Reservoir/Inflow": ("PID-01", "Calculated: level change + release", ""),
    "Reservoir/Volume": ("PID-01", "Calculated from LI-101 (storage curve)", ""),
    "River/TailwaterLevel": ("PID-01", "Level transmitter LT-201", ""),
    "River/Flow": ("PID-01", "Calculated: units + spillway + bottom outlet", "L 10 m³/s (30 s)"),
    "Plant/TotalMW": ("PID-06", "Sum of U1..U3 JI-010", ""),
    "Plant/MWSetpoint": ("PID-06", "Grid operator setpoint incl. AGC", ""),
    "Plant/MWSetpointReachable": ("PID-06", "Plant controller status", "Alarm when false (60 s)"),
    "Plant/AGCEnabled": ("PID-06", "AGC on / off", ""),
    "Plant/GridFrequency": ("PID-06", "Frequency transducer, 150 kV busbar", "H 50.2 / L 49.8 Hz (5 s)"),
    "Plant/GrossHead": ("PID-01", "Calculated: LI-101 - LI-201", ""),
    "Intake/GatePosition": ("PID-01", "Position transmitter ZT-401", "Start permissive >= 99.5 %"),
    "Intake/TrashRackDP": ("PID-01", "Differential level LDT-402", "Raker 0.35 / H 0.5 / HH 0.8 m"),
    "Intake/RakerRunning": ("PID-01", "Raker drive running contact", ""),
    "Penstock/Pressure": ("PID-01", "Pressure transmitter PT-501", "H 12.5 bar"),
    "Penstock/Flow": ("PID-01", "Acoustic flowmeter FT-502", ""),
    "Spillway/Gate01/Position": ("PID-01", "Position transmitter ZT-611", ""),
    "Spillway/Gate01/Flow": ("PID-01", "Calculated: position, LI-101", ""),
    "Spillway/Gate01/Mode": ("PID-01", "AUTO / MAN selector", ""),
    "Spillway/Gate02/Position": ("PID-01", "Position transmitter ZT-621", ""),
    "Spillway/Gate02/Flow": ("PID-01", "Calculated: position, LI-101", ""),
    "Spillway/Gate02/Mode": ("PID-01", "AUTO / MAN selector", ""),
    "BottomOutlet/ValvePosition": ("PID-01", "Position transmitter ZT-701", ""),
    "BottomOutlet/Flow": ("PID-01", "Calculated: position, LI-101", ""),
    "BottomOutlet/Mode": ("PID-01", "AUTO / MAN selector", ""),
}
UNIT = {
    "State": ("PID-02", "Unit controller state", ""),
    "BreakerClosed": ("PID-02", "Generator breaker auxiliary contact", ""),
    "ControlMode": ("PID-02", "PLANT / LOCAL selector", ""),
    "MWSetpoint": ("PID-02", "From the plant controller, or local", ""),
    "MW": ("PID-02", "Power transducer JT-010", ""),
    "MVAr": ("PID-02", "Power transducer JT-010", ""),
    "GatePosition": ("PID-02", "Servomotor position transmitter ZT-020", ""),
    "GateSetpoint": ("PID-02", "Governor output to ZC-020", ""),
    "Speed": ("PID-02", "Toothed wheel + pickup ST-030", "Trip 145 % (435 rpm)"),
    "Flow": ("PID-02", "Calculated: gate position, net head", ""),
    "NetHead": ("PID-02", "Calculated: gross head - penstock loss", ""),
    "InletValveOpen": ("PID-02", "Limit switch, butterfly inlet valve", ""),
    "ActiveAlarms": ("PID-02", "Unit controller alarm word", "See PID-06"),
    "SequenceStep": ("PID-02", "Unit controller sequence", "See PID-06"),
    "StartPermissives": ("PID-02", "Unit controller permissives", "See PID-06"),
    "ThrustBearingTemp": ("PID-03", "Pt100 TE-311A (pad 1, element A)", "SCADA 75 / AH 80 / trip 90 °C"),
    "UpperGuideBearingTemp": ("PID-03", "Pt100 TE-321A (pad 1, element A)", "SCADA 75 / AH 80 / trip 90 °C"),
    "LowerGuideBearingTemp": ("PID-03", "Pt100 TE-331A (pad 1, element A)", "SCADA 75 / AH 80 / trip 90 °C"),
    "TurbineGuideBearingTemp": ("PID-03", "Pt100 TE-341A (pad 1, element A)", "SCADA 75 / AH 80 / trip 90 °C"),
    "GovernorOilPressure": ("PID-05", "Pressure transmitter PT-401A", "Start 55 / AL 52 / trip 48 bar"),
    "CoolingWaterFlow": ("PID-04", "Flowmeter FT-501 (CH drawing: FT-x01)", "AL 56 L/s"),
}

# CH monitoring PLC instruments: (tag, sheet, service, CH path, alarm). The tags exist on this drawing only.
CH = []


def _ch(tag, sheet, service, path, alarm=""):
    CH.append((tag, sheet, service, path, alarm))


_ch("PT-601", "PID-02", "Spiral case pressure", "Turbine/SpiralCasePressure")
_ch("PT-602", "PID-02", "Headcover pressure (behind the runner crown)", "Turbine/HeadcoverPressure")
_ch("PT-603", "PID-02", "Draft tube cone pressure, 1 s mean", "Turbine/DraftTubePressure")
_ch("PT-603", "PID-02", "Draft tube cone pressure, 100 S/s block", "Vibration/DraftTube/Pressure/Waveform")
_ch("KQ-605", "PID-02", "Headcover sump pump starts (counter)", "Turbine/HeadcoverSumpPumpStarts")
_ch("ZS-606", "PID-02", "Wicket gate shear pins (20), OK / BROKEN", "Turbine/ShearPinStatus", "BROKEN")
_ch("ZA-607", "PID-02", "Wicket gate breakaway (gate lags the ring)", "Turbine/WicketGateBreakawayAlarm")
_ch("ZT-421A", "PID-02", "Servomotor A position", "Governor/HPU/ServoPositionA")
_ch("ZT-421B", "PID-02", "Servomotor B position", "Governor/HPU/ServoPositionB")
_ch("TE-801..806", "PID-02", "Stator winding RTDs 1-6", "Generator/StatorTemp01..06", "H 120 °C")
_ch("ZT-807", "PID-02", "Minimum air gap, rotor to stator", "Generator/AirGapMin_mm", "L 10.5 mm")
for _n, _b, _pads, _oil in ((1, "Thrust", 6, "OilBathTemp"), (2, "UGB", 4, "OilTemp"), (3, "LGB", 4, "OilTemp"),
                            (4, "TGB", 4, "OilTemp")):
    _ch(f"TE-3{_n}1B", "PID-03", f"{_b} pad 1, element B", f"Bearings/{_b}/PadTemp01", "H 75 / HH 85 °C")
    _ch(f"TE-3{_n}2..3{_n}{_pads}", "PID-03", f"{_b} pads 2-{_pads}", f"Bearings/{_b}/PadTemp02..{_pads:02d}", "H 75 / HH 85 °C")
    _ch(f"TE-3{_n}7", "PID-03", f"{_b} oil bath temperature", f"Bearings/{_b}/{_oil}", "H 65 °C")
    _ch(f"LT-3{_n}8", "PID-03", f"{_b} oil level", f"Bearings/{_b}/OilLevel")
    if _b == "Thrust":
        _ch("PT-319", "PID-03", "High-pressure oil lift (jacking) pressure", "Bearings/Thrust/HPLiftPressure")
for _n, _b in ((2, "UGB"), (3, "LGB"), (4, "TGB")):
    _ch(f"VT-7{_n}1X/Y", "PID-03", f"{_b} shaft displacement X, Y: overall pp", f"Vibration/{_b}/ShaftX|Y/Overall_um_pp",
        "Alert 140 / danger 220 µm")
    _ch(f"VT-7{_n}1X/Y", "PID-03", f"{_b} shaft displacement X, Y: 1 kS/s block", f"Vibration/{_b}/ShaftX|Y/Waveform")
_ch("SE-750", "PID-03", "Keyphasor, one pulse per revolution", "in every Waveform: keyphasorIdx, speedRpm")
_ch("VT-760", "PID-03", "Headcover vibration velocity, RMS", "Vibration/Headcover/Vel_mm_s_rms", "H 4.5 mm/s")
_ch("VT-760", "PID-03", "Headcover accelerometer, 10 kS/s block", "Vibration/Headcover/Accel/Waveform")
_ch("TE-510", "PID-04", "Cooling water inlet temperature", "Cooling/WaterInletTemp")
_ch("FT-511", "PID-04", "Cooling water flow, TB circuit (8 L/s)", "Cooling/WaterFlow_TB", "L 5.6 L/s")
_ch("FT-512", "PID-04", "Cooling water flow, GB circuit (12 L/s)", "Cooling/WaterFlow_GB", "L 8.4 L/s")
_ch("FT-513", "PID-04", "Cooling water flow, air coolers (60 L/s)", "Cooling/WaterFlow_AirCoolers", "L 42 L/s")
_ch("TE-520", "PID-04", "Cooling water outlet temperature, oil coolers", "Cooling/OilCoolerOutletTemp")
_ch("FT-604", "PID-04", "Shaft seal water flow (35-45 L/min)", "Turbine/ShaftSealWaterFlow")
_ch("PT-401B", "PID-05", "Accumulator pressure (element B)", "Governor/HPU/AccumulatorPressure", "L 52 bar")
_ch("YS-411", "PID-05", "Pump 1 (lead) running", "Governor/HPU/Pump1Running")
_ch("YS-412", "PID-05", "Pump 2 (lag) running", "Governor/HPU/Pump2Running")
_ch("KQ-413", "PID-05", "Pump starts in the last hour, both pumps", "Governor/HPU/PumpStartsPerHour", "H 15 /h")
_ch("LT-431", "PID-05", "HPU sump oil level", "Governor/HPU/SumpLevel", "L 55 %")
_ch("TE-432", "PID-05", "HPU oil temperature", "Governor/HPU/OilTemp")
_ch("PDT-433", "PID-05", "Pressure filter differential pressure", "Governor/HPU/FilterDP", "H 2.5 bar")


def rng(t):
    if t["lo"] is None and t["hi"] is None:
        return t["type"]
    if t["hi"] is None:
        return "counter" if t["type"] == "int" else f">= {t['lo']:g} {t['unit']}".strip()
    return f"{t['lo']:g}..{t['hi']:g} {t['unit']}".strip()


def side_table(c, sheet, plant=True, unit=True):
    """The instruments of one sheet, in the right-hand column."""
    rows, cols = [], []
    if plant:
        for p, (s, dev, al) in PLANT.items():
            if s == sheet:
                rows.append([POINT[p], CUST[p]["desc"], p, al])
                cols.append(INK)
    if unit:
        for k, (s, dev, al) in UNIT.items():
            if s == sheet:
                p = f"Powerhouse/Unit1/{k}"
                rows.append([POINT[p].replace("U1-", "Ux-"), CUST[p]["desc"], ".../" + k, al])
                cols.append(INK)
        for tag, s, service, path, al in CH:
            if s == sheet:
                rows.append(["Ux-" + tag, service, path, al])
                cols.append(TEAL)
    x, w = 300, [20, 33, 30, 27]
    txt(c, x, 271.5, "Instruments on this sheet", 2.8, BROWN, True)
    y = table(c, x, 270, w, rows, ["Tag", "Service", "Topic", "Alarm / trip"], colors_=cols)
    y -= 4
    lines(c, x, y, [
        "Black: owner's instruments, read by the unit / plant controller and shown on",
        "the dam SCADA under this tag. Topic under v1.0/DRWPA/CopperCanyon/",
        "(... = Powerhouse/Unit<x>).",
    ], 1.9, INK)
    if unit and any(s == sheet for _, s, *_ in CH):
        lines(c, x, y - 9.5, [
            "Teal: CH monitoring PLC (retrofit 2026). Not on the SCADA. Topic under",
            "v1.0/CH/Fleet/DRWPA/CopperCanyon/<serial>/ ; alarms are the CH PLC's own.",
            "Serials: U1 CH-FR-1987-0042, U2 CH-FR-1987-0043, U3 CH-FR-1989-0051.",
        ], 1.9, TEAL)


# ----------------------------------------------------------------------------- sheet 1: legend
def sheet_legend(c):
    frame(c, 1, "PID-00", "Drawing index, symbols and tag numbering")
    # --- index
    txt(c, 14, 271.5, "Drawing index", 2.8, BROWN, True)
    table(c, 14, 270, [16, 74, 40], [
        ["PID-00", "Drawing index, symbols and tag numbering", "this sheet"],
        ["PID-01", "Reservoir, spillway, bottom outlet, intake, penstock, tailrace", "plant"],
        ["PID-02", "Unit x: water path, governor and generator", "typical, x = 1, 2, 3"],
        ["PID-03", "Unit x: bearings, oil pots, temperatures and shaft vibration", "typical"],
        ["PID-04", "Unit x: cooling water system", "typical"],
        ["PID-05", "Unit x: governor hydraulic power unit (HPU)", "typical"],
        ["PID-06", "Plant and unit control, protection (cause and effect), sequence", "plant + units"],
        ["PID-07", "Instrument index (owner's points, CH monitoring PLC instruments)", "2 sheets"],
    ], ["Sheet", "Title", "Scope"], size=2.1, rh=4.2)
    txt(c, 14, 226.5, "Revisions", 2.8, BROWN, True)
    table(c, 14, 225, [10, 22, 98], [
        ["A", "1987-06-12", "As built, Units 1 and 2"],
        ["B", "1989-11-20", "Unit 3 added"],
        ["C", "2014-07-18", "Rehabilitation: digital governors, unit controllers, plant controller, SCADA point names"],
        ["D", "2026-09-18", "CH monitoring PLC retrofit (MOC-2026-007): dual-element sensors, CH instruments in teal"],
    ], ["Rev", "Date", "Change"], size=2.1, rh=4.2)
    txt(c, 14, 198.5, "Related documents", 2.8, BROWN, True)
    table(c, 14, 197, [44, 86], [
        ["CH-DOC-OM-0101 Rev 4", "CH O&M manual: design data, limits, troubleshooting"],
        ["CH-DOC-DWG-0102 Rev 2", "CH unit schematics: arrangement, cooling water, RTD wiring (JB-x-01/02/04)"],
        ["asset-register.csv", "Functional locations (CCD-...), used here for equipment"],
        ["DRWPA-OP-03, DRWPA-OP-07", "Unit operation and rough zone; bearing temperature alarm response"],
    ], ["Document", "What it adds"], size=2.1, rh=4.2)

    # --- tag numbering
    txt(c, 14, 170.5, "Tag numbering", 2.8, BROWN, True)
    lines(c, 14, 166, [
        "Owner's instruments carry the SCADA point name: ISA-5.1 letters and a loop number.",
        "    CC-<letters>-<loop>   plant points        e.g. CC-LI-101  reservoir level",
        "    U<n>-<letters>-<loop> unit points, n = 1..3   e.g. U1-TI-304  Unit 1 TGB pad 1 temperature (element A)",
        "On the unit sheets the prefix is written Ux-. The bubbles show letters and loop number only.",
        "Each point is one topic of the customer tree: v1.0/DRWPA/CopperCanyon/<Area>/<Module>/<Tag>.",
        "",
        "CH monitoring PLC instruments (teal) are numbered on this drawing for reference only, in the same",
        "loop ranges. The CH PLC publishes them by topic: v1.0/CH/Fleet/DRWPA/CopperCanyon/<serial>/...",
        "Dual-element sensors have one tag with the suffix A (owner, hardwired to the unit controller)",
        "and B (CH monitoring PLC): TE-311A/B, TE-321A/B, TE-331A/B, TE-341A/B, PT-401A/B.",
    ], 2.2, lead=3.6)
    txt(c, 14, 126.5, "Loop number ranges", 2.8, BROWN, True)
    table(c, 14, 125, [28, 37, 28, 37], [
        ["CC-1xx", "Reservoir", "Ux-0xx", "Unit: state, power, gate, speed"],
        ["CC-2xx", "River, tailwater", "Ux-3xx", "Bearings"],
        ["CC-3xx", "Plant: power, grid", "Ux-4xx", "Governor HPU"],
        ["CC-4xx", "Intake", "Ux-5xx", "Cooling water"],
        ["CC-5xx", "Penstock", "Ux-6xx", "Turbine (CH)"],
        ["CC-6xx", "Spillway gates 01, 02", "Ux-7xx", "Vibration (CH)"],
        ["CC-7xx", "Bottom outlet", "Ux-8xx", "Generator (CH)"],
    ], ["Plant", "Area", "Unit", "System"], size=2.1, rh=4.2)
    txt(c, 14, 85.5, "Instrument letters used (ISA-5.1)", 2.8, BROWN, True)
    table(c, 14, 84, [10, 55, 10, 55], [
        ["F", "Flow", "S", "Speed, frequency"],
        ["H", "Hand (operator selector, command)", "T", "Temperature"],
        ["J", "Power (MW, MVAr)", "U", "Multivariable (alarm word)"],
        ["K", "Time, sequence, counter", "V", "Vibration"],
        ["L", "Level;  LD = level difference (head)", "Y", "Event, state, computed value"],
        ["P", "Pressure;  PD = differential pressure", "Z", "Position"],
        ["2nd", "E element, T transmitter, I indicator,", "2nd", "A alarm, H high, L low, HH / LL trip level,"],
        ["", "C controller, S switch, Y relay / compute", "", "Q totaliser / counter, O open"],
    ], ["", "First letter", "", "First letter"], size=2.1, rh=4.2)

    # --- symbols
    x = 158
    txt(c, x, 271.5, "Instrument symbols", 2.8, BROWN, True)
    y = 262
    for kind, col, top, num, t1, t2 in (
        ("field", INK, "TE", "341A", "Field instrument, owner's", "Sensor or transmitter on the equipment, wired to the unit or plant controller."),
        ("panel", INK, "TI", "304", "SCADA point (shared display)", "Shown in the control room under this point name; one customer-tree topic."),
        ("plc", INK, "TSHH", "304", "Controller function", "Logic in the unit controller, governor or plant controller (alarm, trip, control)."),
        ("field", TEAL, "TE", "341B", "Field instrument, CH monitoring PLC", "Wired to the CH PLC only. Published in the CH tree, not on the SCADA."),
        ("comp", TEAL, "KQ", "413", "Computed in the CH monitoring PLC", "Counter or rolling value worked out by the CH PLC."),
    ):
        bubble(c, x + 6, y, top, num, kind, col)
        txt(c, x + 14, y + 0.8, t1, 2.3, col, True)
        txt(c, x + 14, y - 2.6, t2, 2.0, GREY)
        y -= 12
    interlock(c, x + 6, y)
    txt(c, x + 14, y + 0.8, "Interlock I1: unit trip", 2.3, POWER, True)
    txt(c, x + 14, y - 2.6, "Opens the breaker, closes the wicket gates and the inlet valve. Causes on PID-06.", 2.0, GREY)
    y -= 12
    txt(c, x, y + 2, "Lines", 2.8, BROWN, True)
    y -= 4
    for draw, t in (
        (lambda yy: pipe(c, [(x, yy), (x + 22, yy)], WATER, 0.7, mid=False), "Water: penstock, turbine, cooling water"),
        (lambda yy: pipe(c, [(x, yy), (x + 22, yy)], OIL, 0.7, mid=False), "Oil: governor HPU, bearing lubrication"),
        (lambda yy: pipe(c, [(x, yy), (x + 22, yy)], POWER, 0.7, arrow=False, mid=False), "Electrical power"),
        (lambda yy: sig(c, [(x, yy), (x + 22, yy)]), "Instrument signal, owner (copper to the unit controller, or software link)"),
        (lambda yy: sig(c, [(x, yy), (x + 22, yy)], TEAL), "Instrument signal, CH monitoring PLC"),
        (lambda yy: lead(c, [(x, yy), (x + 22, yy)]), "Instrument connection to the process"),
        (lambda yy: poly(c, [(x, yy), (x + 22, yy)], GREY, 0.9), "Mechanical link (shaft, regulating ring)"),
    ):
        draw(y)
        txt(c, x + 26, y - 0.8, t, 2.1)
        y -= 6.5
    txt(c, x, y - 1, "Equipment", 2.8, BROWN, True)
    y -= 10
    items = [
        (lambda xx, yy: valve(c, xx, yy, "hand"), "Manual valve"),
        (lambda xx, yy: valve(c, xx, yy, "piston"), "Gate or valve, hydraulic actuator"),
        (lambda xx, yy: butterfly(c, xx, yy), "Butterfly valve, hydraulic"),
        (lambda xx, yy: valve(c, xx, yy, check=True), "Check valve"),
        (lambda xx, yy: pump(c, xx, yy), "Pump"),
        (lambda xx, yy: motor(c, xx, yy), "Electric motor"),
        (lambda xx, yy: cooler(c, xx, yy), "Cooler (heat exchanger)"),
        (lambda xx, yy: conn(c, xx - 8, yy, 16, "PID-02", "to / from"), "Connection to another sheet"),
    ]
    for i, (draw, t) in enumerate(items):
        xx = x + 6 + (i % 2) * 62
        yy = y - (i // 2) * 14
        c.setStrokeColor(INK)
        if i not in (4, 5, 6, 7):
            c.setLineWidth(0.5)
            c.line(xx - 6, yy, xx + 6, yy)
        draw(xx, yy)
        txt(c, xx + 11, yy - 0.8, t, 2.1)

    # --- how to read
    x = 300
    txt(c, x, 271.5, "How to read these drawings", 2.8, BROWN, True)
    lines(c, x, 266, [
        "1. Two sets of instruments sit on each unit. The owner's set (black) feeds the",
        "   unit controller, which protects the unit and reports to the dam SCADA. The",
        "   CH monitoring PLC's set (teal) is a 2026 retrofit that only monitors.",
        "",
        "2. The owner sees one pad per bearing (pad 1, element A), one cooling water",
        "   flow (total) and one governor oil pressure. Protection acts on these.",
        "   Every other pad, the circuit flows, the HPU details and all vibration",
        "   exist only in the CH PLC data.",
        "",
        "3. The CH monitoring PLC has no outputs to the process and never writes to",
        "   the owner's control system. It reads the operating point (MW, MVAr, gate,",
        "   net head, speed, unit state, tailwater, gate setpoint) from the customer",
        "   tree as context.",
        "",
        "4. Calculated points have no transmitter: their bubble says 'calc'. The",
        "   instrument index (PID-07) gives the source of every point.",
        "",
        "5. Alarm and trip settings are shown as of this revision. The owner's",
        "   settings are DRWPA's; the CH settings are those of CH-DOC-OM-0101.",
        "   SCADA = dam SCADA alarm; AH / AL = unit controller alarm; trip = I1.",
        "",
        "6. Sheets PID-02 to PID-05 are typical for the three units. Unit 3",
        "   (1989) is identical to Units 1 and 2 (1987) for these drawings.",
    ], 2.15, lead=3.7)
    txt(c, x, 160, "Units", 2.8, BROWN, True)
    table(c, x, 158.5, [16, 30, 34, 30], [
        ["Unit 1", "CCD-U1", "CH-FR-1987-0042", "U1-..."],
        ["Unit 2", "CCD-U2", "CH-FR-1987-0043", "U2-..."],
        ["Unit 3", "CCD-U3", "CH-FR-1989-0051", "U3-..."],
    ], ["Unit", "Functional location", "CH serial", "Tag prefix"], size=2.1, rh=4.2)
    txt(c, x, 134, "Design data", 2.8, BROWN, True)
    table(c, x, 132.5, [44, 66], [
        ["Turbines", "3 x CH-Francis FC-40/100, 40 MW, 100 m, 300 rpm"],
        ["Reservoir operating range", "385.0 to 420.0 m a.s.l. (dead storage 380.0)"],
        ["Spillway", "2 radial gates, crest 410.0 m, approx. 1,000 m³/s each at 420 m"],
        ["Bottom outlet", "Fixed-cone valve; minimum river flow 10 m³/s"],
        ["Penstock", "Steel, DN 5500, one, three branches"],
        ["Tailwater", "approx. 304.5 m a.s.l. at 135 m³/s"],
        ["Grid connection", "150 kV, 50 Hz"],
    ], ["Item", "Value"], size=2.1, rh=4.2)


# ----------------------------------------------------------------------------- sheet 2: PID-01
def sheet_water(c):
    frame(c, 2, "PID-01", "Reservoir, spillway, bottom outlet, intake, penstock and tailrace")
    # reservoir and dam
    box(c, 18, 84, 48, 172, WET, WATER, 0.4)
    c.setFillColor(WHITE)
    c.rect(18.2, 246, 47.6, 9.8, stroke=0, fill=1)
    poly(c, [(18, 246), (66, 246)], WATER, 0.4)
    poly(c, [(66, 84), (66, 256), (74, 256), (84, 84)], INK, 0.4, fill=STEEL, close=True)
    lines(c, 21, 196, ["COPPER CANYON", "RESERVOIR"], 2.6, WATER, bold=True)
    lines(c, 21, 187, ["Full supply 420.0 m", "Spillway crest 410.0 m", "Min. operating 385.0 m", "Dead storage 380.0 m",
                       "8 km² at 385 m,", "15 km² at 420 m"], 2.0, INK, lead=3.3)
    c.saveState()
    c.translate(77, 130)
    c.rotate(90)
    txt(c, 0, 0, "CONCRETE GRAVITY DAM", 2.2, INK, True)
    c.restoreState()
    pipe(c, [(10, 222), (18, 222)], WATER, 0.9)
    txt(c, 20, 221.2, "river inflow", 2.0, WATER)
    bubble(c, 30, 212, "FI", "102", "panel")
    txt(c, 36, 211.2, "calc", 1.9, GREY, italic=True)
    bubble(c, 28, 263, "LT", "101")
    lead(c, [(28, 258.4), (28, 246)])
    bubble(c, 41, 263, "LI", "101", "panel")
    sig(c, [(32.6, 263), (36.4, 263)])
    bubble(c, 54, 263, "LY", "103", "panel")
    sig(c, [(45.6, 263), (49.4, 263)])
    txt(c, 60, 264.5, "volume,", 1.9, GREY, italic=True)
    txt(c, 60, 261.5, "calc", 1.9, GREY, italic=True)

    # river trunk
    pipe(c, [(270, 240), (270, 52)], WATER, 1.3)
    txt(c, 273, 54, "DESERT RIVER, downstream (minimum 10 m³/s)", 2.3, WATER, True)

    # spillway
    for y, g, n in ((240, "01", 1), (208, "02", 2)):
        pipe(c, [(78 if n == 1 else 80, y), (270, y)], WATER, 1.0)
        valve(c, 104, y, "piston")
        txt(c, 110, y - 4.2, f"SPILLWAY GATE {g}  CCD-SPW-G{g}", 2.1, INK, True)
        txt(c, 110, y - 7.2, "radial gate, hydraulic hoist", 1.9, GREY)
        bubble(c, 150, y - 11, "ZT", f"6{n}1")
        lead(c, [(145.4, y - 11), (106, y - 11), (106, y - 1.7)])
        bubble(c, 163, y - 11, "ZI", f"6{n}1", "panel")
        sig(c, [(154.6, y - 11), (158.4, y - 11)])
        bubble(c, 180, y - 11, "FI", f"6{n}2", "panel")
        txt(c, 186, y - 11.8, "calc", 1.9, GREY, italic=True)
        bubble(c, 122, y + 12, "HS", f"6{n}3", "panel")
        sig(c, [(117.4, y + 12), (104, y + 12), (104, y + 7.5)], arrow=True)
        txt(c, 128, y + 14.6, "AUTO / MAN", 1.9, GREY)
    bubble(c, 154, 252, "LIC", "610", "plc")
    sig(c, [(149.4, 252), (126.6, 252)], arrow=True)
    sig(c, [(158.6, 252), (166, 252), (166, 220), (126.6, 220)], arrow=True)
    lines(c, 172, 257, ["Spillway level control, in AUTO:", "opens 419.0 -> 420.0 m (0 -> 100 %),",
                        "0.5 %/s. Measurement: LT-101."], 2.0, INK, lead=3.2)
    txt(c, 215, 242, "spill to the river", 2.0, WATER)

    # intake and penstock
    y = 164
    pipe(c, [(82, y), (232, y)], WATER, 1.3)
    c.setStrokeColor(INK)
    c.setLineWidth(0.3)
    c.setFillColor(WHITE)
    c.rect(90.5, y - 6, 3, 12, stroke=1, fill=1)
    for k in range(6):
        c.line(90.5, y - 6 + k * 2, 93.5, y - 4 + k * 2)
    txt(c, 96, y - 8.5, "TRASH RACK", 1.9, INK, True)
    bubble(c, 104, y + 22, "LDT", "402")
    lead(c, [(99.4, y + 22), (90, y + 22), (90, y + 6)])
    lead(c, [(104, y + 17.4), (104, y + 12), (94, y + 12), (94, y + 6)])
    bubble(c, 117, y + 22, "LDI", "402", "panel")
    sig(c, [(108.6, y + 22), (112.4, y + 22)])
    bubble(c, 117, y + 10, "LDSH", "402", "plc")
    sig(c, [(117, y + 17.4), (117, y + 14.6)])
    motor(c, 92, y - 13)
    txt(c, 96, y - 19.5, "RAKER  CCD-INT-RAK", 1.9, INK, True)
    sig(c, [(117, y + 5.4), (117, y - 13), (94.6, y - 13)], arrow=True)
    txt(c, 119, y - 10, "raker starts at 0.35 m,", 1.9, GREY)
    txt(c, 119, y - 13, "runs to 0.08 m or 5 min", 1.9, GREY)
    bubble(c, 92, y - 27, "YS", "403", "panel")
    sig(c, [(92, y - 15.6), (92, y - 22.4)])
    valve(c, 138, y, "piston")
    txt(c, 128, y - 4.6, "INTAKE GATE  CCD-INT", 2.1, INK, True)
    txt(c, 128, y - 7.6, "emergency gate, 100 % = open", 1.9, GREY)
    bubble(c, 138, y + 15, "HC", "401", "panel")
    sig(c, [(138, y + 10.4), (138, y + 7.5)], arrow=True)
    txt(c, 126, y + 25.5, "closing refused while a", 1.9, GREY)
    txt(c, 126, y + 22.8, "unit is not stopped", 1.9, GREY)
    bubble(c, 152, y + 11, "ZT", "401")
    lead(c, [(147.4, y + 11), (143, y + 11), (140, y + 1.6)])
    bubble(c, 165, y + 11, "ZI", "401", "panel")
    sig(c, [(156.6, y + 11), (160.4, y + 11)])
    txt(c, 172, y - 4.6, "PENSTOCK  CCD-PEN, steel DN 5500", 2.1, INK, True)
    bubble(c, 186, y + 11, "FT", "502")
    lead(c, [(186, y + 6.4), (186, y)])
    bubble(c, 199, y + 11, "FI", "502", "panel")
    sig(c, [(190.6, y + 11), (194.4, y + 11)])
    bubble(c, 214, y - 11, "PT", "501")
    lead(c, [(214, y - 6.4), (214, y)])
    bubble(c, 214, y - 24, "PI", "501", "panel")
    sig(c, [(214, y - 15.6), (214, y - 19.4)])
    txt(c, 220, y - 24.8, "H 12.5 bar", 1.9, GREY)
    poly(c, [(232, y + 14), (232, y - 14)], WATER, 1.3)
    txt(c, 224, y + 19.5, "MANIFOLD", 1.9, INK, True)
    for i, yy in enumerate((y + 14, y, y - 14)):
        pipe(c, [(232, yy), (244, yy)], WATER, 1.0)
        conn(c, 244, yy, 20, f"PID-02 Unit {i + 1}", "inlet valve")

    # tailrace
    conn(c, 232, 122, 22, "PID-02 Units 1-3", "draft tubes")
    pipe(c, [(254, 122), (270, 122)], WATER, 1.0)
    txt(c, 232, 127.5, "TAILRACE", 2.1, INK, True)
    conn(c, 232, 110, 22, "PID-04 Units 1-3", "cooling water")
    pipe(c, [(254, 110), (270, 110)], WATER, 0.7)
    bubble(c, 284, 92, "LT", "201")
    lead(c, [(279.4, 92), (270, 92)])
    bubble(c, 284, 79, "LI", "201", "panel")
    sig(c, [(284, 87.4), (284, 83.6)])
    bubble(c, 254, 79, "FI", "202", "panel")
    sig(c, [(258.6, 79), (270, 79)])
    txt(c, 248, 79.6, "calc", 1.9, GREY, italic=True, anchor="r")
    txt(c, 248, 76.6, "L 10 m³/s", 1.9, GREY, anchor="r")
    bubble(c, 254, 64, "LDI", "306", "panel")
    txt(c, 248, 63.2, "gross head, calc", 1.9, GREY, italic=True, anchor="r")

    # bottom outlet
    y = 98
    pipe(c, [(83, y), (270, y)], WATER, 0.9)
    valve(c, 100, y, "hand")
    txt(c, 93, y - 4.6, "guard valve", 1.9, GREY)
    valve(c, 132, y, "piston")
    txt(c, 138, y - 4.6, "BOTTOM OUTLET  CCD-BOT", 2.1, INK, True)
    txt(c, 138, y - 7.6, "fixed-cone valve, 0-70 m³/s", 1.9, GREY)
    bubble(c, 132, y + 16, "HS", "703", "panel")
    sig(c, [(132, y + 11.4), (132, y + 7.5)], arrow=True)
    bubble(c, 116, y + 16, "FIC", "702", "plc")
    sig(c, [(120.6, y + 16), (127.4, y + 16)], arrow=True)
    lines(c, 86, y + 28, ["Minimum river flow, in AUTO: opens when units + spillway", "< 10 m³/s (target 12), closes above 15 m³/s."],
          2.0, INK, lead=3.2)
    bubble(c, 176, y - 12, "ZT", "701")
    lead(c, [(171.4, y - 12), (134, y - 12), (134, y - 1.7)])
    bubble(c, 189, y - 12, "ZI", "701", "panel")
    sig(c, [(180.6, y - 12), (184.4, y - 12)])
    bubble(c, 206, y - 12, "FI", "702", "panel")
    txt(c, 212, y - 12.8, "calc", 1.9, GREY, italic=True)

    side_table(c, "PID-01", unit=False)
    notes(c, [
        "1. Plant points carry the prefix CC- (CC-LI-101). The plant controller and the SCADA read them; the unit controllers use LI-101 (start permissive: level >= 384 m) and ZI-401.",
        "2. Spillway and bottom outlet flows are calculated from gate position and reservoir level; there are no flowmeters in the spillway or the outlet.",
        "3. Penstock pressure PT-501 shows water hammer on load changes and trips (alarm above 12.5 bar). Static pressure approx. 8-11.5 bar, depending on the reservoir level.",
        "4. The spillway hoists and the intake raker are not instrumented beyond what is shown.",
    ])


# ----------------------------------------------------------------------------- sheet 3: PID-02
def sheet_unit(c):
    frame(c, 3, "PID-02", "Unit x: water path, governor and generator")
    y = 110
    # water path
    conn(c, 14, y, 20, "PID-01", "penstock branch")
    pipe(c, [(34, y), (93, y)], WATER, 1.2, mid=False)
    butterfly(c, 52, y)
    txt(c, 40, y - 6, "INLET VALVE  CCD-Ux-INV", 2.1, INK, True)
    txt(c, 40, y - 9, "butterfly DN 3200, hydraulic open,", 1.9, GREY)
    txt(c, 40, y - 11.8, "counterweight close", 1.9, GREY)
    interlock(c, 52, y + 13)
    sig(c, [(52, y + 9.6), (52, y + 7.5)], POWER, arrow=True)
    bubble(c, 67, y + 12, "ZSO", "050", "panel")
    sig(c, [(62.4, y + 12), (58, y + 12), (54.4, y + 3)])
    pipe(c, [(38, y), (38, y + 30.5)], WATER, 0.6, mid=False)
    conn(c, 26, y + 34, 24, "PID-04", "cooling water", col=INK)
    bubble(c, 22, y - 24, "FI", "040", "panel")
    bubble(c, 34, y - 24, "LDI", "041", "panel")
    txt(c, 17.5, y - 32, "unit flow and net head, calc", 1.9, GREY, italic=True)
    # turbine section
    c.setStrokeColor(INK)
    c.setLineWidth(0.35)
    c.setFillColor(WET)
    c.circle(100, y, 7, stroke=1, fill=1)
    c.circle(136, y, 7, stroke=1, fill=1)
    box(c, 107, y - 5, 3, 10, WHITE)
    box(c, 126, y - 5, 3, 10, WHITE)
    poly(c, [(111.5, y + 6), (124.5, y + 6), (123, y - 6), (113, y - 6)], INK, 0.35, fill=STEEL, close=True)
    box(c, 106, y + 6, 24, 6, STEEL)
    poly(c, [(113, y - 6), (123, y - 6), (127, y - 30), (109, y - 30)], INK, 0.35, fill=WET, close=True)
    pipe(c, [(118, y - 30), (118, y - 44), (204, y - 44)], WATER, 1.2)
    conn(c, 204, y - 44, 20, "PID-01", "tailrace")
    txt(c, 97, y + 8.6, "SPIRAL CASE", 1.8, INK, True, "c")
    txt(c, 129.5, y - 12.5, "20 WICKET GATES", 1.8, INK, True)
    txt(c, 118, y - 1, "RUNNER", 1.7, INK, True, "c")
    txt(c, 118, y - 3.4, "13 blades", 1.6, INK, anchor="c")
    txt(c, 118, y + 7.8, "HEADCOVER", 1.8, INK, True, "c")
    txt(c, 100, y - 38, "DRAFT TUBE", 1.9, INK, True, "r")
    txt(c, 100, y - 41, "CCD-Ux-TUR-DT", 1.8, GREY, anchor="r")
    # shaft line and bearings
    poly(c, [(118, y + 12), (118, y + 122)], GREY, 1.6)
    box(c, 110, y + 15, 16, 8, SAND)
    txt(c, 118, y + 18, "TGB", 2.0, INK, True, "c")
    box(c, 110, y + 58, 16, 8, SAND)
    txt(c, 118, y + 61, "LGB", 2.0, INK, True, "c")
    box(c, 96, y + 72, 44, 28, WHITE)
    lines(c, 99, y + 94, ["GENERATOR", "CCD-Ux-GEN"], 2.1, INK, bold=True)
    lines(c, 99, y + 86, ["40 MW, 300 rpm,", "10 pole pairs,", "not CH supply"], 1.9, GREY, lead=3)
    box(c, 108, y + 106, 20, 10, SAND)
    lines(c, 118, y + 111.5, ["THRUST", "+ UGB"], 2.0, INK, anchor="c", bold=True, lead=3.2)
    txt(c, 129, y + 67.5, "bearings, vibration: PID-03", 1.9, GREY, italic=True)
    box(c, 114, y + 45, 8, 4, STEEL)
    # CH turbine instruments
    bubble(c, 84, y - 20, "PT", "601", col=TEAL)
    lead(c, [(88.6, y - 20), (98, y - 20), (98, y - 6.8)], TEAL)
    bubble(c, 74, y + 28, "PT", "602", col=TEAL)
    lead(c, [(78.6, y + 28), (107.5, y + 28), (107.5, y + 12)], TEAL)
    bubble(c, 60, y + 40, "KQ", "605", "comp", TEAL)
    lead(c, [(64.6, y + 40), (109, y + 40), (109, y + 12)], TEAL)
    txt(c, 66, y + 42.5, "headcover sump pump starts", 1.8, TEAL)
    bubble(c, 142, y - 22, "PT", "603", col=TEAL)
    lead(c, [(137.4, y - 22), (125.7, y - 22)], TEAL)
    txt(c, 148, y - 20.5, "1 s mean and", 1.8, TEAL)
    txt(c, 148, y - 23.5, "100 S/s block", 1.8, TEAL)
    # servomotors
    box(c, 148, y + 13, 14, 6, WHITE)
    txt(c, 155, y + 15.3, "SERVO A, B", 1.8, INK, True, "c")
    poly(c, [(148, y + 16), (130, y + 16)], GREY, 0.9)
    bubble(c, 139, y + 30, "ZS", "606", col=TEAL)
    lead(c, [(139, y + 25.4), (139, y + 16)], TEAL)
    bubble(c, 151, y + 30, "ZA", "607", col=TEAL)
    sig(c, [(143.6, y + 30), (146.4, y + 30)], TEAL)
    txt(c, 157, y + 31, "shear pins, breakaway", 1.8, TEAL)
    bubble(c, 172, y + 4, "ZT", "421", col=TEAL)
    lead(c, [(167.4, y + 4), (160, y + 4), (160, y + 13)], TEAL)
    txt(c, 178, y + 3.2, "A and B", 1.8, TEAL)
    txt(c, 148, y + 9.5, "CCD-Ux-GOV-SRV", 1.7, GREY, anchor="r")
    bubble(c, 172, y + 16, "ZT", "020")
    lead(c, [(167.4, y + 16), (162, y + 16)])
    bubble(c, 185, y + 16, "ZI", "020", "panel")
    sig(c, [(176.6, y + 16), (180.4, y + 16)])
    conn(c, 196, y + 27, 22, "PID-05", "proportional valve", left=True)
    pipe(c, [(196, y + 27), (158, y + 27), (158, y + 19)], OIL, 0.6, mid=False)
    # speed
    bubble(c, 140, y + 47, "ST", "030")
    lead(c, [(135.4, y + 47), (122, y + 47)])
    bubble(c, 153, y + 47, "SI", "030", "panel")
    sig(c, [(144.6, y + 47), (148.4, y + 47)])
    bubble(c, 153, y + 60, "SSHH", "030", "plc")
    sig(c, [(153, y + 51.6), (153, y + 55.4)])
    interlock(c, 166, y + 60)
    sig(c, [(157.6, y + 60), (162.6, y + 60)], POWER, arrow=True)
    txt(c, 163, y + 65.5, "overspeed", 1.8, POWER)
    txt(c, 163, y + 53, "145 %", 1.8, POWER)
    # generator CH instruments
    bubble(c, 78, y + 92, "TE", "801", col=TEAL)
    lead(c, [(82.6, y + 92), (96, y + 92)], TEAL)
    txt(c, 72, y + 92.8, "stator", 1.8, TEAL, anchor="r")
    txt(c, 72, y + 90, "801..806", 1.8, TEAL, anchor="r")
    bubble(c, 78, y + 80, "ZT", "807", col=TEAL)
    lead(c, [(82.6, y + 80), (96, y + 80)], TEAL)
    txt(c, 72, y + 79.2, "air gap", 1.8, TEAL, anchor="r")
    # electrical
    poly(c, [(140, y + 90), (232, y + 90)], POWER, 0.8)
    box(c, 192, y + 87, 6, 6, WHITE, POWER, 0.4)
    txt(c, 195, y + 83.5, "GENERATOR BREAKER", 1.8, INK, True, "c")
    c.setStrokeColor(POWER)
    c.setLineWidth(0.4)
    c.setFillColor(WHITE)
    c.circle(235, y + 90, 3.4, stroke=1, fill=1)
    c.circle(239.5, y + 90, 3.4, stroke=1, fill=0)
    poly(c, [(242.9, y + 90), (250, y + 90)], POWER, 0.8)
    conn(c, 250, y + 90, 24, "150 kV busbar", "CCD-SWY")
    txt(c, 237, y + 83.5, "step-up transformer", 1.8, INK, anchor="c")
    bubble(c, 156, y + 102, "JT", "010")
    lead(c, [(156, y + 97.4), (156, y + 90)])
    bubble(c, 169, y + 102, "JI", "010", "panel")
    sig(c, [(160.6, y + 102), (164.4, y + 102)])
    txt(c, 165, y + 108, "MW", 1.8, GREY)
    bubble(c, 156, y + 78, "JI", "012", "panel")
    sig(c, [(156, y + 82.6), (156, y + 90)])
    txt(c, 162, y + 77.2, "MVAr", 1.8, GREY)
    bubble(c, 195, y + 104, "ZS", "002", "panel")
    sig(c, [(195, y + 99.4), (195, y + 93)])
    interlock(c, 208, y + 100)
    sig(c, [(204.9, y + 98), (198, y + 93)], POWER, arrow=True)
    # governor
    box(c, 190, y + 36, 102, 38, None, GREY, 0.3, [2, 1.2])
    txt(c, 192, y + 70.5, "DIGITAL GOVERNOR (owner, in the unit controller cabinet)", 2.0, GREY, True)
    bubble(c, 200, y + 58, "JY", "011", "panel")
    txt(c, 192, y + 51.3, "from the plant", 1.8, GREY)
    txt(c, 192, y + 48.7, "controller (PID-06),", 1.8, GREY)
    txt(c, 192, y + 46.1, "or LOCAL", 1.8, GREY)
    bubble(c, 220, y + 58, "JIC", "010", "plc")
    sig(c, [(204.6, y + 58), (215.4, y + 58)], arrow=True)
    bubble(c, 220, y + 43, "SIC", "030", "plc")
    sig(c, [(220, y + 47.6), (220, y + 53.4)])
    sig(c, [(157.6, y + 47), (181, y + 47), (181, y + 43), (215.4, y + 43)], arrow=True)
    sig(c, [(173.6, y + 102), (180, y + 102), (180, y + 66.5), (220, y + 66.5), (220, y + 62.6)], arrow=True)
    bubble(c, 244, y + 58, "ZY", "021", "panel")
    sig(c, [(224.6, y + 58), (239.4, y + 58)], arrow=True)
    bubble(c, 264, y + 58, "ZC", "020", "plc")
    sig(c, [(248.6, y + 58), (259.4, y + 58)], arrow=True)
    sig(c, [(189.6, y + 16), (264, y + 16), (264, y + 53.4)], arrow=True)
    interlock(c, 280, y + 66)
    sig(c, [(277, y + 64), (268.6, y + 60)], POWER, arrow=True)
    conn(c, 272, y + 44, 19, "PID-05", "prop. valve")
    sig(c, [(268.6, y + 58), (278, y + 58), (278, y + 47.5)], arrow=True)
    lines(c, 226, y + 49, ["JIC: MW control, gate feed-", "forward, 5 % droop on SI-305.", "SIC: speed control off line."], 1.8, GREY, lead=2.6)
    # unit controller box
    box(c, 190, y + 120, 102, 30, None, GREY, 0.3, [2, 1.2])
    txt(c, 192, y + 146.5, "UNIT CONTROLLER Ux (owner): sequence, permissives, protection. See PID-06.", 2.0, GREY, True)
    for i, (top, num, t) in enumerate((("YS", "001", "state"), ("HS", "003", "PLANT/LOCAL"), ("KS", "005", "sequence"),
                                       ("KS", "006", "permissives"), ("UA", "060", "alarm word"))):
        bubble(c, 202 + i * 20, y + 136, top, num, "panel")
        txt(c, 202 + i * 20, y + 127.5, t, 1.8, GREY, anchor="c")
    txt(c, 192, y + 122.2, "Commands (SCADA faceplate): Start, Stop, EmergencyStop, Reset, ControlMode, MWSetpoint", 1.8, GREY)

    side_table(c, "PID-02", plant=False)
    notes(c, [
        "1. I1 = unit trip (PID-06): the generator breaker opens at once, the governor closes the wicket gates (6 s full stroke), the inlet valve closes. Latched; reset at standstill.",
        "2. Wicket gate servo stroke: 15 s opening, 6 s closing. ZT-020 is the owner's feedback for the governor; ZT-421A/B are the CH PLC's own transmitters on each servomotor.",
        "3. Unit flow FI-040 and net head LDI-041 are calculated in the unit controller; there is no flowmeter on the unit branch (penstock total: CC-FI-502).",
        "4. The turbine pressures (PT-601..603), shear pin monitoring and generator stator / air gap sensors were added with the CH monitoring PLC and are not on the SCADA.",
    ])


# ----------------------------------------------------------------------------- sheet 4: PID-03
def sheet_bearings(c):
    frame(c, 4, "PID-03", "Unit x: bearings, oil pots, temperatures and shaft vibration")
    cols = (
        (48, 1, "THRUST BEARING", "6 tilting pads, oil pot 1,600 L", "CCD-Ux-BRG-THR   circuit GB", 6, "JB-x-01", "GB"),
        (117, 2, "UPPER GUIDE BEARING (UGB)", "4 pads instrumented, oil pot 350 L", "CCD-Ux-BRG-UGB   circuit GB", 4, "JB-x-01", "GB"),
        (186, 3, "LOWER GUIDE BEARING (LGB)", "4 pads instrumented, oil pot 400 L", "CCD-Ux-BRG-LGB   circuit GB", 4, "JB-x-02", "GB"),
        (255, 4, "TURBINE GUIDE BEARING (TGB)", "4 pads instrumented, oil bath 450 L", "CCD-Ux-BRG-TGB   circuit TB (own)", 4, "JB-x-04", "TB"),
    )
    for cx, n, name, l1, l2, pads, jb, circ in cols:
        txt(c, cx, 248, name, 2.5, INK, True, "c")
        txt(c, cx, 244.3, l1, 2.0, GREY, anchor="c")
        txt(c, cx, 241.2, l2, 2.0, GREY, anchor="c")
        if n > 1:
            poly(c, [(cx - 34.5, 76), (cx - 34.5, 252)], RULE, 0.2, [1, 1])
        # shaft, pot, pads, coil
        poly(c, [(cx, 84 if n > 1 else 114), (cx, 164)], GREY, 1.6)
        box(c, cx - 20, 120, 40, 40, None, INK, 0.4)
        c.setFillColor(OILFILL)
        c.rect(cx - 19.8, 120.2, 39.6, 33, stroke=0, fill=1)
        poly(c, [(cx - 20, 153.2), (cx + 20, 153.2)], OIL, 0.3)
        poly(c, [(cx, 114), (cx, 164)], GREY, 1.6)
        box(c, cx - 7, 140, 5, 12, STEEL)
        box(c, cx + 2, 140, 5, 12, STEEL)
        txt(c, cx - 8, 147, "pad 1", 1.7, INK, anchor="r")
        txt(c, cx + 8, 147, f"pads 2-{pads}", 1.7, INK)
        txt(c, cx - 18.5, 155.5, "ISO VG 68", 1.7, OIL)
        pipe(c, [(cx - 34, 128), (cx - 16, 128)], WATER, 0.6, arrow=False, mid=False)
        zz = [(cx - 16 + i * 4, 128 + (2.5 if i % 2 else -2.5)) for i in range(1, 8)]
        poly(c, [(cx - 16, 128)] + zz + [(cx + 16, 128)], WATER, 0.6)
        pipe(c, [(cx + 16, 128), (cx + 33, 128)], WATER, 0.6, mid=False)
        txt(c, cx - 33.5, 130, f"CW {circ}", 1.7, WATER)
        txt(c, cx - 33.5, 124.5, "PID-04", 1.7, WATER)
        txt(c, cx - 14, 133, "oil cooler", 1.7, WATER)
        # owner chain
        ox = cx - 24
        bubble(c, ox, 178, "TE", f"3{n}1A")
        lead(c, [(ox, 173.4), (ox, 168), (cx - 5.5, 168), (cx - 5.5, 152)])
        bubble(c, ox, 191, "TI", f"30{n}", "panel")
        sig(c, [(ox, 182.6), (ox, 186.4)])
        bubble(c, ox, 204, "TSHH", f"30{n}", "plc")
        sig(c, [(ox, 195.6), (ox, 199.4)])
        interlock(c, ox, 217)
        sig(c, [(ox, 208.6), (ox, 213.6)], POWER, arrow=True)
        lines(c, ox + 6, 219, ["AH 80 °C", "trip 90 °C, 5 s"], 1.8, POWER, lead=2.7)
        txt(c, ox - 5, 229, "element A: unit controller", 1.8, INK)
        # CH chain
        bubble(c, cx + 2, 178, "TE", f"3{n}1B", col=TEAL)
        lead(c, [(cx + 2, 173.4), (cx + 2, 170.5), (cx - 3.5, 170.5), (cx - 3.5, 152)], TEAL)
        bubble(c, cx + 15, 178, "TE", f"3{n}2-{pads}", col=TEAL)
        lead(c, [(cx + 15, 173.4), (cx + 15, 166), (cx + 4.5, 166), (cx + 4.5, 152)], TEAL)
        box(c, cx - 3, 190, 23, 6, WHITE, TEAL, 0.3)
        txt(c, cx + 8.5, 192.1, f"{jb}   M12", 1.9, TEAL, True, "c")
        sig(c, [(cx + 2, 182.6), (cx + 2, 190)], TEAL)
        sig(c, [(cx + 15, 182.6), (cx + 15, 190)], TEAL)
        box(c, cx - 3, 204, 23, 8, colors.HexColor("#e3f1f0"), TEAL, 0.3)
        lines(c, cx + 8.5, 208.6, ["CH MONITORING", "PLC"], 1.8, TEAL, lead=2.6, anchor="c", bold=True)
        sig(c, [(cx + 8.5, 196), (cx + 8.5, 204)], TEAL, arrow=True)
        lines(c, cx - 3, 217.5, ["H 75 / HH 85 °C,", "every pad"], 1.8, TEAL, lead=2.7)
        if n == 4:
            txt(c, cx + 10.5, 199, "wet area (headcover pit)", 1.7, WATER)
        # oil temperature and level
        bubble(c, cx - 11, 106, "TE", f"3{n}7", col=TEAL)
        lead(c, [(cx - 11, 110.6), (cx - 11, 120)], TEAL)
        bubble(c, cx + 9, 106, "LT", f"3{n}8", col=TEAL)
        lead(c, [(cx + 9, 110.6), (cx + 9, 120)], TEAL)
        txt(c, cx - 17, 107, "oil", 1.7, TEAL, anchor="r")
        txt(c, cx - 17, 104.5, "H 65 °C", 1.7, TEAL, anchor="r")
        if n == 1:
            pump(c, cx + 26, 110, 3.4)
            pipe(c, [(cx + 17, 120), (cx + 17, 110), (cx + 22.6, 110)], OIL, 0.5, arrow=False, mid=False)
            pipe(c, [(cx + 26, 113.4), (cx + 26, 140), (cx + 20, 140)], OIL, 0.5, mid=False)
            bubble(c, cx + 27, 150, "PT", "319", col=TEAL)
            lead(c, [(cx + 27, 145.4), (cx + 26, 140)], TEAL)
            lines(c, cx + 14, 103, ["HP oil lift pump:", "start-up and run-", "down < 30 % speed"], 1.7, GREY, lead=2.5)
            lines(c, cx - 28, 92, ["No proximity probes at the thrust bearing.", "Thrust and UGB share the upper bracket", "but have separate oil pots."],
                  1.8, GREY, lead=2.8)
        else:
            bubble(c, cx - 11, 91, "VT", f"7{n}1X", col=TEAL)
            lead(c, [(cx - 6.4, 91), (cx - 0.8, 91)], TEAL)
            bubble(c, cx + 11, 91, "VT", f"7{n}1Y", col=TEAL)
            lead(c, [(cx + 6.4, 91), (cx + 0.8, 91)], TEAL)
            txt(c, cx, 82, "proximity probes X, Y (90° apart), µm pp", 1.7, TEAL, anchor="c")
            txt(c, cx, 79.4, "alert 140 / danger 220 µm; 1 kS/s blocks", 1.7, TEAL, anchor="c")
        if n == 2:
            bubble(c, cx + 24, 100, "SE", "750", col=TEAL)
            lead(c, [(cx + 19.4, 100), (cx + 0.8, 98)], TEAL)
            txt(c, cx + 19, 93.5, "keyphasor", 1.7, TEAL)
        if n == 4:
            bubble(c, cx + 25, 106, "VT", "760", col=TEAL)
            lines(c, cx + 19, 99.5, ["headcover", "accelerometer,", "H 4.5 mm/s"], 1.7, TEAL, lead=2.5)
    table(c, 14, 73, [34, 42, 42, 42, 42, 74], [
        ["Normal at rated output", "pads 60-70 °C", "pads 55-66 °C", "pads 55-66 °C", "pads 60-68 °C", "oil baths 45-58 °C; pad-to-pad spread < 3 K, investigate > 5 K"],
        ["Owner sees (SCADA)", "Ux-TI-301 (pad 1)", "Ux-TI-302 (pad 1)", "Ux-TI-303 (pad 1)", "Ux-TI-304 (pad 1)", "one pad per bearing; unit protection acts on these only"],
        ["CH PLC sees", "pads 1-6, oil, level, HP lift", "pads 1-4, oil, level, X/Y", "pads 1-4, oil, level, X/Y", "pads 1-4, oil, level, X/Y", "every pad and oil pot, shaft vibration, headcover vibration"],
        ["Wiring to the CH PLC", "JB-x-01, upper bracket", "JB-x-01, upper bracket", "JB-x-02, lower bracket", "JB-x-04, headcover pit", "M12 connectors (CH-SB-2026-03); element A is wired direct"],
    ], ["", "Thrust", "UGB", "LGB", "TGB", "Remarks"], size=1.9, rh=3.7)

    side_table(c, "PID-03", plant=False)
    notes(c, [
        "1. Pad 1 of each bearing has a dual-element Pt100. Element A is wired direct (4-wire) to the unit controller: SCADA alarm 75 °C (5 s), unit controller alarm 80 °C, trip 90 °C after 5 s (I1).",
        "2. Element B of pad 1 and the single elements of pads 2..n go through the junction boxes to the CH monitoring PLC only. A fault in that wiring cannot trip the unit.",
        "3. Pads are numbered clockwise seen from above, pad 1 at the +X probe. Oil coolers are fed from the cooling water system (PID-04): TGB on circuit TB, the others on circuit GB.",
        "4. Loss of the hardwired signals (older than 5 s) raises HARDWIRED_IO_FAULT: protection is held, starts are refused, the SCADA shows the points as stale.",
    ])


# ----------------------------------------------------------------------------- sheet 5: PID-04
def sheet_cooling(c):
    frame(c, 5, "PID-04", "Unit x: cooling water system")
    y = 170
    conn(c, 14, y, 22, "PID-02", "penstock branch")
    pipe(c, [(36, y), (120, y)], WATER, 1.0, mid=False)
    valve(c, 45, y, "hand")
    txt(c, 40, y - 5, "isolating valve", 1.8, GREY)
    box(c, 56, y - 7, 22, 14, colors.HexColor("#e9eef5"), INK, 0.35)
    c.setStrokeColor(INK)
    c.setFillColor(WHITE)
    c.circle(62, y, 3.2, stroke=1, fill=1)
    c.circle(72, y, 3.2, stroke=1, fill=1)
    for cx in (62, 72):
        poly(c, [(cx - 2.2, y - 2.2), (cx + 2.2, y + 2.2)], INK, 0.2)
        poly(c, [(cx - 2.2, y + 2.2), (cx + 2.2, y - 2.2)], INK, 0.2)
    lines(c, 56, y - 10.5, ["UNIT STRAINER  CCD-Ux-CW-STR", "duplex basket, manual changeover;", "clean at dP > 0.3 bar"], 1.9, INK, lead=2.9)
    bubble(c, 67, y + 20, "PDI", "502")
    lead(c, [(63.5, y + 17), (53, y + 12), (53, y)])
    lead(c, [(70.5, y + 17), (81, y + 12), (81, y)])
    txt(c, 67, y + 27, "local gauge (CH drawing: PDI-x01)", 1.8, GREY, anchor="c")
    bubble(c, 94, y + 12, "FT", "501")
    lead(c, [(94, y + 7.4), (94, y)])
    bubble(c, 94, y + 25, "FI", "501", "panel")
    sig(c, [(94, y + 16.6), (94, y + 20.4)])
    bubble(c, 107, y + 25, "FAL", "501", "plc")
    sig(c, [(98.6, y + 25), (102.4, y + 25)])
    lines(c, 86, y + 37, ["total flow 80 L/s; AL 56 L/s", "start sequence: flow check 10 s"], 1.8, GREY, lead=2.7)
    bubble(c, 107, y - 12, "TE", "510", col=TEAL)
    lead(c, [(107, y - 7.4), (107, y)], TEAL)
    txt(c, 113, y - 13, "inlet", 1.8, TEAL)
    # headers
    poly(c, [(120, 236), (120, 116)], WATER, 1.0)
    poly(c, [(226, 236), (226, 156)], WATER, 1.0)
    txt(c, 118, 241, "SUPPLY HEADER", 1.9, INK, True, "r")
    txt(c, 228, 241, "RETURN HEADER", 1.9, INK, True)
    # TB
    by = 236
    pipe(c, [(120, by), (175.8, by)], WATER, 0.8, mid=False)
    valve(c, 127, by, "hand")
    bubble(c, 148, by - 11, "FT", "511", col=TEAL)
    lead(c, [(148, by - 6.4), (148, by)], TEAL)
    cooler(c, 180, by)
    pipe(c, [(184.2, by), (226, by)], WATER, 0.8, mid=False)
    txt(c, 132, by + 3, "TB circuit, 8 L/s", 2.0, WATER, True)
    lines(c, 172, by + 9.5, ["TGB OIL COOLER", "CCD-Ux-CW-TB"], 1.9, INK, lead=2.8, bold=True)
    txt(c, 190, by - 4.5, "to / from the TGB oil bath: PID-03", 1.8, GREY)
    # GB
    by = 196
    pipe(c, [(120, by), (162, by)], WATER, 0.8, arrow=False, mid=False)
    valve(c, 127, by, "hand")
    bubble(c, 148, by - 11, "FT", "512", col=TEAL)
    lead(c, [(148, by - 6.4), (148, by)], TEAL)
    poly(c, [(162, by + 11), (162, by - 11)], WATER, 0.8)
    poly(c, [(204, by + 11), (204, by - 11)], WATER, 0.8)
    for dy, nm in ((11, "THRUST"), (0, "UGB"), (-11, "LGB")):
        pipe(c, [(162, by + dy), (176.2, by + dy)], WATER, 0.7, mid=False)
        cooler(c, 180, by + dy, 3.8)
        pipe(c, [(183.8, by + dy), (204, by + dy)], WATER, 0.7, arrow=False, mid=False)
        txt(c, 186, by + dy + 1.2, nm, 1.8, INK, True)
    pipe(c, [(204, by), (226, by)], WATER, 0.8, mid=False)
    txt(c, 132, by + 3, "GB circuit, 12 L/s", 2.0, WATER, True)
    lines(c, 206, by + 13, ["OIL COOLERS", "CCD-Ux-CW-GB"], 1.9, INK, lead=2.8, bold=True)
    # air coolers
    by = 156
    pipe(c, [(120, by), (166, by)], WATER, 0.8, mid=False)
    valve(c, 127, by, "hand")
    bubble(c, 148, by - 11, "FT", "513", col=TEAL)
    lead(c, [(148, by - 6.4), (148, by)], TEAL)
    box(c, 166, by - 6, 36, 12, WHITE)
    lines(c, 184, by + 1.2, ["GENERATOR AIR COOLERS x 6", "CCD-Ux-CW-AC"], 1.9, INK, lead=2.8, anchor="c", bold=True)
    pipe(c, [(202, by), (226, by)], WATER, 0.8, mid=False)
    txt(c, 132, by + 3, "Air coolers, 60 L/s", 2.0, WATER, True)
    # seal water
    by = 116
    pipe(c, [(120, by), (166, by)], WATER, 0.6, mid=False)
    valve(c, 127, by, "hand")
    bubble(c, 148, by - 11, "FT", "604", col=TEAL)
    lead(c, [(148, by - 6.4), (148, by)], TEAL)
    box(c, 166, by - 6, 36, 12, WHITE)
    lines(c, 184, by + 1.2, ["SHAFT SEAL (carbon segments)", "CCD-Ux-TUR-SEAL"], 1.9, INK, lead=2.8, anchor="c", bold=True)
    pipe(c, [(202, by), (222, by)], WATER, 0.6, mid=False)
    conn(c, 222, by, 24, "PID-02", "headcover sump")
    txt(c, 132, by + 3, "Seal water, 35-45 L/min", 2.0, WATER, True)
    # return
    pipe(c, [(226, 176), (262, 176)], WATER, 1.0, mid=False)
    conn(c, 262, 176, 22, "PID-01", "tailrace")
    bubble(c, 244, 215, "TE", "520", col=TEAL)
    lead(c, [(239.4, 215), (226, 215)], TEAL)
    lines(c, 250, 216, ["oil cooler", "outlet"], 1.8, TEAL, lead=2.6)

    table(c, 14, 96, [30, 50, 26, 34, 38, 96], [
        ["TB", "TGB oil cooler", "8 L/s", "Ux-FT-511 (CH)", "CH PLC: L 5.6 L/s", "Own circuit: a TB problem warms the TGB only"],
        ["GB", "Thrust, UGB and LGB oil coolers", "12 L/s", "Ux-FT-512 (CH)", "CH PLC: L 8.4 L/s", "Shared: a GB problem warms three bearings together"],
        ["Air coolers", "Generator air coolers (6)", "60 L/s", "Ux-FT-513 (CH)", "CH PLC: L 42 L/s", "Stator temperatures follow"],
        ["Total", "All three circuits", "80 L/s", "Ux-FI-501 (owner)", "Unit controller: AL 56 L/s", "The only cooling water signal on the SCADA; alarm, no trip"],
        ["Seal water", "Shaft seal", "35-45 L/min", "Ux-FT-604 (CH)", "none", "Taken downstream of the strainer, not counted in the 80 L/s"],
    ], ["Circuit", "Serves", "Nominal flow", "Measured by", "Low-flow alarm", "Remarks"], size=1.9, rh=3.8)

    side_table(c, "PID-04", plant=False)
    notes(c, [
        "1. Cooling water is taken from the unit's penstock branch upstream of the inlet valve, so it is available before the unit starts. It returns to the tailrace.",
        "2. One strainer serves all circuits: a blocked strainer lowers every circuit flow together, and every bearing and the generator warm up at once.",
        "3. The owner measures total flow only (FT-501 -> Ux-FI-501). The circuit flowmeters and both temperatures belong to the CH monitoring PLC (retrofit 2026).",
        "4. Strainer cleaning: at PDI-502 above 0.3 bar, quarterly PM, and monthly March-June (MOC-2023-006).",
    ])


# ----------------------------------------------------------------------------- sheet 6: PID-05
def sheet_hpu(c):
    frame(c, 6, "PID-05", "Unit x: governor hydraulic power unit (HPU)")
    # sump
    box(c, 30, 56, 192, 34, None, INK, 0.4)
    c.setFillColor(OILFILL)
    c.rect(30.2, 56.2, 191.6, 26, stroke=0, fill=1)
    poly(c, [(30, 82.2), (222, 82.2)], OIL, 0.3)
    lines(c, 34, 72, ["SUMP  CCD-Ux-GOV-HPU", "2,500 L, hydraulic oil ISO VG 46 anti-wear"], 2.2, INK, lead=3.6, bold=True)
    bubble(c, 44, 102, "LT", "431", col=TEAL)
    lead(c, [(44, 97.4), (44, 90)], TEAL)
    bubble(c, 57, 102, "TE", "432", col=TEAL)
    lead(c, [(57, 97.4), (57, 90)], TEAL)
    txt(c, 38, 109, "level L 55 %, oil temperature", 1.8, TEAL)
    # pumps
    for i, x in enumerate((92, 132)):
        pipe(c, [(x, 78), (x, 108.2)], OIL, 0.7, arrow=False, mid=False)
        pump(c, x, 112)
        motor(c, x - 10, 112)
        poly(c, [(x - 7.4, 112), (x - 3.8, 112)], INK, 0.3)
        pipe(c, [(x, 115.8), (x, 142)], OIL, 0.7, arrow=False, mid=False)
        valve(c, x, 130, vert=True, check=True)
        txt(c, x - 13.5, 105.5, f"PUMP {i + 1}", 2.0, INK, True, "r")
        txt(c, x - 13.5, 102.7, ("lead" if i == 0 else "lag") + ", 4 L/s", 1.8, GREY, anchor="r")
        bubble(c, x - 18, 126, "YS", f"41{i + 1}", col=TEAL)
        lead(c, [(x - 15, 122.5), (x - 11.5, 114.2)], TEAL)
    bubble(c, 60, 126, "KQ", "413", "comp", TEAL)
    sig(c, [(64.6, 126), (69.4, 126)], TEAL)
    txt(c, 53, 133.5, "starts per hour", 1.8, TEAL)
    txt(c, 53, 119, "H 15 /h", 1.8, TEAL)
    # header, filter, relief
    pipe(c, [(92, 142), (160, 142)], OIL, 0.9, arrow=False, mid=False)
    box(c, 160, 137.5, 10, 9, WHITE)
    poly(c, [(160, 137.5), (170, 146.5)], INK, 0.25, [0.8, 0.6])
    txt(c, 165, 133.5, "PRESSURE FILTER", 1.8, INK, True, "c")
    pipe(c, [(170, 142), (258, 142)], OIL, 0.9, mid=False)
    bubble(c, 165, 160, "PDT", "433", col=TEAL)
    lead(c, [(162, 156.5), (157, 150), (157, 142)], TEAL)
    lead(c, [(168, 156.5), (173, 150), (173, 142)], TEAL)
    txt(c, 171, 160.5, "H 2.5 bar", 1.8, TEAL)
    pipe(c, [(196, 142), (196, 90)], OIL, 0.5, mid=False, dash=[2, 1])
    valve(c, 196, 118, vert=True)
    lines(c, 200, 119.5, ["PSV-402 relief", "valve, 64 bar"], 1.8, INK, lead=2.6)
    # accumulator
    pipe(c, [(236, 142), (236, 154)], OIL, 0.9, arrow=False, mid=False)
    box(c, 227, 154, 18, 52, WHITE, INK, 0.4, r=6)
    c.setFillColor(OILFILL)
    c.rect(227.3, 160, 17.4, 20, stroke=0, fill=1)
    poly(c, [(227, 180), (245, 180)], OIL, 0.3)
    txt(c, 236, 191, "air", 1.9, GREY, anchor="c")
    txt(c, 236, 168, "oil", 1.9, OIL, anchor="c")
    lines(c, 227, 213.5, ["ACCUMULATOR, air-oil", "working pressure 58-63 bar"], 1.9, INK, lead=2.8, bold=True)
    bubble(c, 212, 172, "PT", "401A")
    lead(c, [(216.6, 172), (227, 172)])
    bubble(c, 199, 172, "PI", "401", "panel")
    sig(c, [(207.4, 172), (203.6, 172)])
    bubble(c, 186, 172, "PSLL", "401", "plc")
    sig(c, [(194.4, 172), (190.6, 172)])
    interlock(c, 173, 172)
    sig(c, [(181.4, 172), (176.4, 172)], POWER, arrow=True)
    lines(c, 167, 185, ["element A: unit controller", "start permissive >= 55 bar", "AL 52 bar, trip 48 bar (5 s)"], 1.8, POWER, lead=2.7)
    bubble(c, 212, 196, "PT", "401B", col=TEAL)
    lead(c, [(216.6, 196), (227, 196)], TEAL)
    lines(c, 190, 198, ["element B: CH PLC", "L 52 bar"], 1.8, TEAL, lead=2.7)
    bubble(c, 260, 172, "PS", "410")
    lead(c, [(255.4, 172), (245, 172)])
    bubble(c, 104, 166, "PC", "410", "plc")
    sig(c, [(260, 176.6), (260, 224), (104, 224), (104, 170.6)], arrow=True)
    sig(c, [(104, 161.4), (104, 100), (82, 100), (82, 109.4)], arrow=True)
    sig(c, [(104, 100), (122, 100), (122, 109.4)], arrow=True)
    lines(c, 110, 181, ["HPU pump control (local panel):", "lead pump on 58 bar, off 63 bar", "lag pump on 54 bar, off 61 bar"], 1.9, INK, lead=2.9)
    # proportional valve and servo connections
    box(c, 258, 136, 16, 12, WHITE, INK, 0.4)
    c.setStrokeColor(INK)
    c.line(266, 136, 266, 148)
    txt(c, 262, 141, "P", 1.9, INK, True, "c")
    txt(c, 270, 141, "T", 1.9, INK, True, "c")
    lines(c, 259, 132.5, ["PROPORTIONAL VALVE", "(governor actuator)"], 1.8, INK, lead=2.6, bold=True, anchor="r")
    conn(c, 226, 122, 22, "PID-02", "ZC-020 output")
    sig(c, [(248, 122), (262, 122), (262, 136)], arrow=True)
    interlock(c, 284, 160)
    sig(c, [(281.6, 157.6), (273, 148)], POWER, arrow=True)
    txt(c, 276, 165.5, "trip: gates close", 1.8, POWER)
    pipe(c, [(274, 144), (279, 144)], OIL, 0.8, mid=False)
    conn(c, 279, 144, 15, "PID-02", "servos")
    conn(c, 276, 104, 18, "PID-02", "servo return", left=True)
    pipe(c, [(276, 104), (216, 104), (216, 90)], OIL, 0.5, mid=False, dash=[2, 1])
    pipe(c, [(270, 136), (270, 104)], OIL, 0.5, arrow=False, mid=False, dash=[2, 1])
    txt(c, 222, 106, "return to sump", 1.8, OIL)

    table(c, 30, 262, [44, 120], [
        ["Pumps", "2 x 4 L/s. Lead: on 58 bar, off 63 bar. Lag: on 54 bar, off 61 bar (PC-410, from PS-410)"],
        ["Normal duty", "5-8 pump starts per hour in steady operation; more with frequent gate movement"],
        ["Servomotors", "approx. 40 L per full stroke (4.6 bar from the accumulator); opening 15 s, closing 6 s"],
        ["Owner protection", "Ux-PI-401: start permissive >= 55 bar, SCADA alarm 54 bar, unit controller AL 52 bar, trip 48 bar"],
        ["CH PLC alarms", "pressure < 52 bar; > 15 starts/h; filter dP > 2.5 bar; sump < 55 %"],
    ], ["Item", "Value"], size=2.0, rh=4)

    side_table(c, "PID-05", plant=False)
    notes(c, [
        "1. The accumulator has a dual pressure transmitter: PT-401A to the unit controller (Ux-PI-401, protection), PT-401B to the CH monitoring PLC.",
        "2. Pump running signals, starts per hour, filter dP, sump level and oil temperature are monitored by the CH PLC only. The SCADA has the accumulator pressure and nothing else from the HPU.",
        "3. On a unit trip (I1) the governor drives the proportional valve to close the wicket gates; the accumulator holds enough oil for the closing stroke without the pumps.",
        "4. The inlet valve actuator is supplied from the same HPU (not shown). Servomotors and their position transmitters: PID-02.",
    ])


# ----------------------------------------------------------------------------- sheet 7: PID-06
def sheet_control(c):
    frame(c, 7, "PID-06", "Plant and unit control, protection (cause and effect), sequence")
    # --- plant control loop
    txt(c, 14, 271.5, "Joint control: plant MW setpoint to the unit governors", 2.8, BROWN, True)
    box(c, 14, 228, 32, 24, SAND)
    lines(c, 30, 243, ["GRID OPERATOR", "dispatch centre", "MW setpoint, AGC"], 2.0, INK, anchor="c", lead=3.4)
    bubble(c, 60, 246, "JY", "302", "panel")
    sig(c, [(46, 246), (55.4, 246)], arrow=True)
    bubble(c, 60, 233, "HS", "304", "panel")
    sig(c, [(46, 233), (55.4, 233)], arrow=True)
    txt(c, 60, 225.5, "AGC on / off", 1.8, GREY, anchor="c")
    bubble(c, 82, 246, "JIC", "300", "plc")
    sig(c, [(64.6, 246), (77.4, 246)], arrow=True)
    sig(c, [(64.6, 233), (70, 233), (70, 243), (77.4, 244.5)])
    bubble(c, 82, 259, "JI", "301", "panel")
    sig(c, [(82, 254.4), (82, 250.6)], arrow=True)
    bubble(c, 82, 232, "YA", "303", "panel")
    sig(c, [(82, 241.4), (82, 236.6)], arrow=True)
    txt(c, 82, 224.5, "setpoint reachable", 1.8, GREY, anchor="c")
    lines(c, 14, 221, ["PLANT CONTROLLER  CCD-CTL (JIC-300)", "splits the setpoint over the units in PLANT", "mode that are Generating; keeps every unit",
                       "out of the rough zone (k above, n-k below)."], 1.8, INK, lead=2.7)
    sig(c, [(86.6, 246), (100, 246)])
    poly(c, [(100, 262), (100, 226)], INK, 0.22, [1.3, 0.8])
    sig(c, [(264, 262), (264, 226)])
    sig(c, [(264, 262), (264, 268), (82, 268), (82, 263.6)], arrow=True)
    for i, yy in enumerate((262, 244, 226)):
        u = i + 1
        sig(c, [(100, yy), (109.4, yy)], arrow=True)
        bubble(c, 114, yy, "HS", "003", "panel")
        bubble(c, 128, yy, "JY", "011", "panel")
        sig(c, [(118.6, yy), (123.4, yy)])
        txt(c, 121, yy - 7.4, f"U{u}-", 1.9, INK, True, "c")
        sig(c, [(132.6, yy), (142, yy)], arrow=True)
        box(c, 142, yy - 5, 46, 10, WHITE)
        lines(c, 165, yy + 1.2, [f"UNIT {u} GOVERNOR  (PID-02)", "JIC-010, SIC-030, ZC-020"], 1.8, INK, anchor="c", lead=2.7)
        poly(c, [(188, yy), (198, yy)], OIL, 0.6)
        head(c, 198, yy, 0, OIL)
        box(c, 198, yy - 5, 36, 10, WHITE)
        lines(c, 216, yy + 1.2, [f"TURBINE-GENERATOR {u}", ("CH-FR-1987-0042", "CH-FR-1987-0043", "CH-FR-1989-0051")[i]], 1.8, INK, anchor="c", lead=2.7)
        poly(c, [(234, yy), (243.4, yy)], POWER, 0.6)
        bubble(c, 248, yy, "JI", "010", "panel")
        sig(c, [(252.6, yy), (264, yy)])
    bubble(c, 280, 244, "SI", "305", "panel")
    lines(c, 280, 236.5, ["grid frequency:", "5 % droop in", "each governor"], 1.8, GREY, anchor="c", lead=2.6)

    # --- cause and effect
    txt(c, 14, 207.5, "Unit protection: cause and effect (unit controller, interlock I1)", 2.8, BROWN, True)
    X = "X"
    table(c, 14, 206, [58, 42, 26, 15, 17, 17, 17, 14, 74], [
        ["Bearing temperature, any of 4 bearings", "Ux-TI-301..304 >= 90 °C", "5 s", X, X, X, X, "", "TRIP_BEARING_TEMP"],
        ["Governor oil pressure low-low", "Ux-PI-401 < 48 bar", "5 s", X, X, X, X, "", "TRIP_GOV_OIL_PRESSURE"],
        ["Overspeed", "Ux-SI-030 >= 145 %", "none", X, X, X, X, "", "TRIP_OVERSPEED"],
        ["Emergency stop command", "Cmd/EmergencyStop", "none", X, X, X, X, "", "TRIP_EMERGENCY_STOP"],
        ["Generator protection relay", "relay contact", "none", X, X, X, X, "", "TRIP_GENERATOR_PROTECTION"],
        ["Bearing temperature high", "Ux-TI-301..304 >= 80 °C", "none", "", "", "", "", X, "BEARING_TEMP_HIGH"],
        ["Governor oil pressure low", "Ux-PI-401 < 52 bar", "none", "", "", "", "", X, "GOV_OIL_PRESSURE_LOW"],
        ["Cooling water flow low", "Ux-FI-501 < 56 L/s, unit running", "none", "", "", "", "", X, "COOLING_WATER_FLOW_LOW"],
        ["Hardwired signals lost", "element A older than 5 s", "", "", "", "", "", X, "HARDWIRED_IO_FAULT: protection held, start refused"],
    ], ["Cause", "Input and setting", "Delay", "Open breaker", "Close gates", "Close inlet v.", "Latch", "Alarm", "Code in Ux-UA-060 (ActiveAlarms)"],
        size=1.9, rh=3.8)
    lines(c, 14, 163, [
        "Trips act while the unit is running. The cooling water alarm is not raised while Starting. A trip opens the generator breaker at once (load rejection: speed peaks at approx. 123 %), closes",
        "the wicket gates and then the inlet valve. It stays latched: Reset is accepted only at standstill, with the inlet valve closed and no cause active.",
        "The first code in Ux-UA-060 is the latched trip cause (first-out).",
    ], 2.0, lead=3.2)

    # --- automatic functions
    txt(c, 14, 151.5, "Automatic functions (plant)", 2.8, BROWN, True)
    table(c, 14, 150, [38, 34, 150, 58], [
        ["Spillway gates 01, 02", "CC-LIC-610", "In AUTO: open linearly from 419.0 m (0 %) to 420.0 m (100 %) on CC-LI-101, 0.5 %/s. A position command switches the gate to MAN.", "CC-HS-613, CC-HS-623"],
        ["Bottom outlet", "CC-FIC-702", "In AUTO: opens when units + spillway < 10 m³/s (target 12 m³/s), closes above 15 m³/s. A position command switches it to MAN.", "CC-HS-703"],
        ["Trash rack raker", "CC-LDSH-402", "Starts at trash rack differential >= 0.35 m; stops at 0.08 m or after 5 minutes.", "CC-YS-403"],
        ["Intake gate", "CC-HC-401", "Closing is refused while any unit is not stopped.", "CC-ZI-401"],
        ["AGC", "CC-HS-304", "The grid operator adds +/- 5 MW to the plant setpoint every 2-5 minutes, ramp 3 MW/min.", "CC-JY-302"],
    ], ["Function", "Controller", "Action", "Mode / status point"], size=1.9, rh=3.8)

    # --- sequence and permissives
    txt(c, 14, 122.5, "Unit sequence (Ux-KS-005, SequenceStep)", 2.8, BROWN, True)
    seq = [[f"S{i:02d}", k, d] for i, (k, d) in enumerate(NS.SEQUENCE_STEPS)]
    table(c, 14, 121, [10, 40, 96], seq, ["Step", "SequenceStep", "What the unit controller does"], size=1.9, rh=3.7)
    txt(c, 166, 122.5, "Start permissives (Ux-KS-006, StartPermissives)", 2.8, BROWN, True)
    y = table(c, 166, 121, [38, 60, 30], [[k, d, s] for (k, d), s in zip(NS.START_PERMISSIVES, (
        "Ux-YS-001", "CC-ZI-401", "CC-LI-101", "element A signals", "Ux-PI-401"))],
        ["Permissive", "Condition", "From"], size=1.9, rh=3.7)
    lines(c, 166, y - 5, [
        "Timing: start to breaker closed approx. 100 s, then ramp at 12 MW/min",
        "(down: 20 MW/min). Normal stop: unload at 40 MW/min, open the breaker,",
        "close the gates, coast down, brakes below 30 % speed, close the inlet valve.",
        "Synchronising: 8 s with the frequency difference below 1 %.",
        "",
        "Governor: gate servo 15 s opening, 6 s closing per full stroke.",
        "Rough zone: 35-70 % gate (strongest near 55 %); in MW it depends on net",
        "head (CH-DOC-OM-0101 section 3, DRWPA-OP-03).",
    ], 2.0, lead=3.2)

    # --- right column: SCADA alarms
    x = 300
    txt(c, x, 271.5, "Dam SCADA alarms (control room)", 2.8, BROWN, True)
    rows = [
        ["CC-LI-101", "Reservoir level very high", "> 420.5 m", "P1"],
        ["CC-LI-101", "Reservoir level high", "> 419.0 m", "P2"],
        ["CC-LI-101", "Reservoir level low", "< 387.0 m", "P2"],
        ["CC-LI-101", "Reservoir level below range", "< 385.0 m", "P1"],
        ["CC-FI-202", "River flow below minimum", "< 10 m³/s, 30 s", "P1"],
        ["CC-LDI-402", "Trash rack differential high", "> 0.5 m, 10 s", "P3"],
        ["CC-LDI-402", "Trash rack differential very high", "> 0.8 m, 10 s", "P2"],
        ["CC-SI-305", "Grid frequency high / low", "> 50.2 / < 49.8 Hz, 5 s", "P2"],
        ["CC-YA-303", "Plant setpoint not reachable", "false, 60 s", "P3"],
        ["CC-PI-501", "Penstock pressure high", "> 12.5 bar", "P2"],
        ["Ux-TI-301..304", "Bearing temperature high", "> 75 °C, 5 s", "P3"],
        ["Ux-PI-401", "Governor oil pressure low", "< 54 bar, 5 s", "P3"],
        ["Ux-UA-060", "Unit controller trip codes", "TRIP_...", "P1"],
        ["Ux-UA-060", "Unit controller alarm codes", "see cause and effect", "P2"],
    ]
    y = table(c, x, 270, [22, 42, 34, 12], rows, ["Point", "Alarm", "Setting", "Prio"])
    lines(c, x, y - 4, [
        "P1 red, P2 amber, P3 violet. An alarm stays listed until it has cleared",
        "and has been acknowledged. Values older than 5 s are shown as stale.",
        "",
        "The CH monitoring PLC's alarms (teal on PID-02 to PID-05) are not in this",
        "list: they are published in the CH tree (Events/Alarm, Events/ActiveAlarms)",
        "and are not shown in the control room.",
    ], 1.9, lead=3.1)
    txt(c, x, y - 28, "Plant points on this sheet", 2.8, BROWN, True)
    rows = [[POINT[p], CUST[p]["desc"], p, al] for p, (s, dev, al) in PLANT.items() if s == "PID-06"]
    table(c, x, y - 29.5, [21, 37, 34, 18], rows, ["Tag", "Service", "Topic", "Alarm"])
    notes(c, [
        "1. Unit protection acts on the owner's hardwired signals only (bearing pad 1 element A, governor oil PT-401A, speed). The CH monitoring PLC is not part of any protection.",
        "2. Commands are topics under .../Cmd/ (Start, Stop, EmergencyStop, Reset, ControlMode, MWSetpoint per unit; plant, intake, spillway, bottom outlet).",
        "3. Protection settings are DRWPA's; CH's recommendations are in CH-DOC-OM-0101 sections 4.5 and 7.",
    ], y=37)


# ----------------------------------------------------------------------------- sheets 8, 9: index
def sheet_index_owner(c):
    frame(c, 8, "PID-07", "Instrument index 1 of 2: owner's points (dam SCADA, customer tree)")
    rows = []
    for p, (s, dev, al) in PLANT.items():
        rows.append([POINT[p], s, CUST[p]["desc"], dev, p, rng(CUST[p]), al])
    w = [22, 13, 74, 62, 46, 30, 62]
    hdr = ["Tag", "Sheet", "Service", "Source", "Topic (v1.0/DRWPA/CopperCanyon/...)", "Range", "Alarm / trip"]
    txt(c, 14, 271.5, "Plant points (CC-)", 2.8, BROWN, True)
    y = table(c, 14, 270, w, rows, hdr, size=1.9, rh=3.55)
    rows = []
    for k, (s, dev, al) in UNIT.items():
        p = f"Powerhouse/Unit1/{k}"
        rows.append([POINT[p].replace("U1-", "Ux-"), s, CUST[p]["desc"], dev, f"Powerhouse/Unit<x>/{k}", rng(CUST[p]), al])
    txt(c, 14, y - 5.5, "Unit points (Ux- = U1-, U2-, U3-)", 2.8, BROWN, True)
    y = table(c, 14, y - 7, w, rows, hdr, size=1.9, rh=3.55)
    lines(c, 14, y - 4, [
        "Published every second, retained, payload {value, unit, timestamp}. Hardwired from the CH turbine (element A): Ux-TI-301..304, Ux-FI-501, Ux-PI-401.",
    ], 2.0)


def sheet_index_ch(c):
    frame(c, 9, "PID-07", "Instrument index 2 of 2: CH monitoring PLC instruments (CH tree)")
    hdr = ["Tag", "Sheet", "Service", "Topic (.../<serial>/...)", "Range", "CH PLC alarm"]
    w = [22, 11, 58, 54, 20, 27]
    rows = []
    for tag, s, service, path, al in CH:
        t = CHTAG.get(path) or CHTAG.get(path.replace("01..06", "01").replace("ShaftX|Y", "ShaftX").split("..")[0])
        r = rng(t) if t else ("block" if "Waveform" in path else "")
        rows.append(["Ux-" + tag, s, service, path, r, al])
    half = (len(rows) + 1) // 2
    txt(c, 14, 271.5, "CH monitoring PLC instruments (teal on the drawings)", 2.8, TEAL, True)
    table(c, 14, 270, w, rows[:half], hdr, size=1.85, rh=3.55, accent=TEAL)
    y = table(c, 212, 270, w, rows[half:], hdr, size=1.85, rh=3.55, accent=TEAL)
    txt(c, 212, y - 6, "Also in the CH tree, without an instrument", 2.8, TEAL, True)
    y = table(c, 212, y - 7.5, [50, 142], [
        ["Context/MW, MVAr, GatePosition_pct,", "Operating point copied from the customer tree (read only). UNCERTAIN when older than 5 s,"],
        ["NetHead_m, Speed_rpm, UnitState,", "BAD when never received. Governor/HPU/GateSetpoint is copied the same way from"],
        ["TailwaterLevel_m", "Ux-ZY-021."],
        ["Counters/Starts, RunHours,", "Counted by the CH PLC from the unit state: starts, generating hours, emergency stops,"],
        ["EmergencyStops, LoadRejections", "breaker openings under load."],
        ["_meta/Nameplate, _meta/Status", "Nameplate (retained) and ONLINE / OFFLINE (MQTT last will)."],
        ["Events/Alarm, Events/ActiveAlarms", "CH PLC alarm events and the list of active alarms."],
    ], ["Topic", "What it is"], size=1.85, rh=3.55, accent=TEAL)
    lines(c, 212, y - 5, [
        "Topic prefix: v1.0/CH/Fleet/DRWPA/CopperCanyon/<serial>/ with serial CH-FR-1987-0042 (Unit 1), CH-FR-1987-0043 (Unit 2),",
        "CH-FR-1989-0051 (Unit 3). Process values every second with quality and seq. Waveform blocks: shaft 1 kS/s x 4 s and",
        "draft tube 100 S/s x 10 s every 30 s; headcover accelerometer 10 kS/s x 0.5 s every 300 s; a full set on a vibration alarm.",
        "The quality field does not detect a sensor that reads wrong but plausible values (CH-DOC-OM-0101 section 9.2).",
        "CH PLC alarm deadband on clearing: 1 %. Cooling flow, vibration and air gap alarms only while the unit runs.",
    ], 1.95, lead=3.2)


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    c = canvas.Canvas(OUT, pagesize=landscape(A3))
    c.setTitle(f"{DOC} Copper Canyon Dam piping and instrumentation diagrams Rev {REV}")
    c.setAuthor("Desert River Water & Power Authority")
    c.setSubject("P&IDs: water conveyance, generating units, bearings, cooling water, governor HPU, control and protection")
    for s in (sheet_legend, sheet_water, sheet_unit, sheet_bearings, sheet_cooling, sheet_hpu, sheet_control,
              sheet_index_owner, sheet_index_ch):
        s(c)
        c.showPage()
    c.save()
    import importlib.util
    spec = importlib.util.spec_from_file_location("render_pdf", os.path.join(HERE, "render_pdf.py"))
    rp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rp)
    rp.stamp(OUT, DATE, "DRWPA Engineering, Copper Canyon Dam")
    print("drew", os.path.relpath(OUT, os.path.dirname(HERE)))


if __name__ == "__main__":
    main()
