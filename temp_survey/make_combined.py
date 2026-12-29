#!/usr/bin/env python3
"""Merged AMC + RTM temperature distribution figure, 1 °C bins."""
import csv, html, statistics, subprocess

rows = list(csv.DictReader(open("temp_survey/temps.csv")))
AMC = [float(r["amc_temp_c"]) for r in rows if r["amc_temp_c"] and r["amc_state"] == "ok"]
RTM = [float(r["rtm_temp_c"]) for r in rows if r["slot"] != "1" and r["rtm_temp_c"] and r["rtm_state"] == "ok"]

XMIN, XMAX = 20, 46

def one_deg(vals):
    return [(t, sum(1 for v in vals if t <= v < t + 1)) for t in range(XMIN, XMAX)]

AMC_BINS, RTM_BINS = one_deg(AMC), one_deg(RTM)

for name, bins in (("amc", AMC_BINS), ("rtm", RTM_BINS)):
    with open(f"temp_survey/histogram_1c_{name}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["bin_low_c", "bin_high_c", "count"])
        for t, n in bins:
            w.writerow([t, t + 1, n])

W, H = 1080, 820
ml, mr = 64, 24
pw = W - ml - mr
top1, top2, ph = 100, 470, 250
ymax = 16

def panel(vals, bins, ytop, title, color, subtitle, axis_labels=False, axis_title=False):
    p = []
    p.append(f'<text x="{ml}" y="{ytop-12}" font-size="15" font-weight="600" fill="#1f2a2e">{html.escape(title)}</text>')
    p.append(f'<text x="{ml}" y="{ytop+2}" font-size="11.5" fill="#5d6a70">{html.escape(subtitle)}</text>')
    ptop = ytop + 14
    # grid + y ticks
    for i in range(5):
        yv = ymax * i / 4
        y = ptop + ph - ph * i / 4
        p.append(f'<line x1="{ml}" y1="{y:.1f}" x2="{ml+pw}" y2="{y:.1f}" stroke="#e3dfd5" stroke-width="1"/>')
        p.append(f'<text x="{ml-8}" y="{y+4:.1f}" font-size="11" text-anchor="end" fill="#6b767c">{yv:g}</text>')
    # bars
    slot = pw / (XMAX - XMIN)
    bw = slot * 0.78
    for t, n in bins:
        x = ml + (t - XMIN) * slot + (slot - bw) / 2
        h = ph * n / ymax
        y = ptop + ph - h
        if n:
            p.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{h:.1f}" fill="{color}" rx="1.5"/>')
            p.append(f'<text x="{x+bw/2:.1f}" y="{y-4:.1f}" font-size="9.5" text-anchor="middle" fill="#334148">{n}</text>')
    # mean / median
    for val, c in ((statistics.mean(vals), "#334148"), (statistics.median(vals), "#94a3b8")):
        x = ml + (val - XMIN) / (XMAX - XMIN) * pw
        p.append(f'<line x1="{x:.1f}" y1="{ptop}" x2="{x:.1f}" y2="{ptop+ph}" stroke="{c}" stroke-width="1.4" stroke-dasharray="5 4"/>')
    # x labels
    if axis_labels:
        for t in range(XMIN, XMAX):
            x = ml + (t - XMIN) * slot
            p.append(f'<line x1="{x:.1f}" y1="{ptop+ph}" x2="{x:.1f}" y2="{ptop+ph+4}" stroke="#b8b2a4"/>')
            p.append(f'<text x="{x:.1f}" y="{ptop+ph+16}" font-size="9.5" fill="#5d6a70" text-anchor="end" transform="rotate(-55 {x:.1f} {ptop+ph+16})">{t}</text>')
        if axis_title:
            p.append(f'<text x="{ml+pw/2:.1f}" y="{ptop+ph+58}" font-size="12" text-anchor="middle" fill="#5d6a70">Temperature (°C), 1 °C bins</text>')
    return "\n".join(p)

amc_st, rtm_st = statistics, statistics
def sub(vals):
    return "n=%d · mean %.1f °C · median %.1f °C · range %g–%g °C" % (
        len(vals), statistics.mean(vals), statistics.median(vals), min(vals), max(vals))

parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="DejaVu Sans, Noto Sans, Arial, sans-serif">',
         f'<rect width="{W}" height="{H}" fill="#fbfaf7"/>',
         f'<text x="{ml}" y="30" font-size="20" font-weight="600" fill="#1f2a2e">u4FCP-v2 temperature distribution — 1 °C bins</text>',
         f'<text x="{ml}" y="50" font-size="12" fill="#5d6a70">AMC TEMP UCD vs RTM TEMP UCD · 6 crates (crate1–crate6) · collected {rows[0]["timestamp"]} · dashed: mean (dark) / median (light)</text>',
         panel(AMC, AMC_BINS, top1, "AMC temperature — TEMP UCD", "#0f766e", sub(AMC), axis_labels=True),
         panel(RTM, RTM_BINS, top2, "RTM temperature — RTM TEMP UCD (AMC1 excluded)", "#b45309", sub(RTM), axis_labels=True, axis_title=True),
         '</svg>']
svg = "\n".join(parts)
open("temp_survey/temperature_distribution_1C.svg", "w").write(svg)

# SVG -> PNG with GdkPixbuf (cairo-free)
subprocess.run(["python3", "-c", """
import gi
gi.require_version('GdkPixbuf','2.0')
from gi.repository import GdkPixbuf
p=GdkPixbuf.Pixbuf.new_from_file('temp_survey/temperature_distribution_1C.svg')
p.savev('temp_survey/temperature_distribution_1C.png','png',[],[])
print('rendered',p.get_width(),p.get_height())
"""], check=True)
