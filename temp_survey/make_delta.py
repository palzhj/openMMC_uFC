#!/usr/bin/env python3
"""RTM minus AMC temperature difference per board + its distribution (1 °C bins)."""
import csv, html, statistics, subprocess

rows = list(csv.DictReader(open("temp_survey/temps.csv")))
DELTA = []
for r in rows:
    if r["slot"] == "1":
        continue
    if (r["amc_temp_c"] and r["amc_state"] == "ok"
            and r["rtm_temp_c"] and r["rtm_state"] == "ok"):
        amc, rtm = float(r["amc_temp_c"]), float(r["rtm_temp_c"])
        DELTA.append({
            "mch": r["mch"], "fru_id": r["fru_id"], "slot": r["slot"],
            "amc_temp_c": amc, "rtm_temp_c": rtm,
            "delta_c": round(rtm - amc, 1),
        })
DELTA.sort(key=lambda x: (x["mch"], int(x["slot"])))

with open("temp_survey/deltas.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["mch", "fru_id", "slot", "amc_temp_c", "rtm_temp_c", "delta_c"])
    w.writeheader(); w.writerows(DELTA)

vals = [d["delta_c"] for d in DELTA]
XMIN, XMAX = -6, 20
bins = [(t, sum(1 for v in vals if t <= v < t + 1)) for t in range(XMIN, XMAX)]
with open("temp_survey/histogram_1c_delta.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["bin_low_c", "bin_high_c", "count"])
    for t, n in bins:
        w.writerow([t, t + 1, n])

mean, median = statistics.mean(vals), statistics.median(vals)
W, H = 1080, 500
ml, mr, mt, ph = 64, 24, 88, 320
pw = W - ml - mr
ymax = 10
p = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="DejaVu Sans, Noto Sans, Arial, sans-serif">',
     f'<rect width="{W}" height="{H}" fill="#fbfaf7"/>',
     f'<text x="{ml}" y="30" font-size="20" font-weight="600" fill="#1f2a2e">u4FCP-v2 RTM − AMC temperature difference</text>',
     f'<text x="{ml}" y="50" font-size="12" fill="#5d6a70">RTM TEMP UCD − TEMP UCD per board · n={len(vals)} · mean {mean:.1f} °C · median {median:.2f} °C · range {min(vals):g}–{max(vals):g} °C · 1 °C bins · dashed: mean (dark) / median (light)</text>',
     f'<text x="{ml}" y="74" font-size="11.5" fill="#5d6a70">Negative = RTM cooler than AMC; AMC1 excluded (no RTM), 2 AMC7 slots not detected.</text>']
for i in range(6):
    yv = ymax * i / 5
    y = mt + ph - ph * i / 5
    p.append(f'<line x1="{ml}" y1="{y:.1f}" x2="{ml+pw}" y2="{y:.1f}" stroke="#e3dfd5" stroke-width="1"/>')
    p.append(f'<text x="{ml-8}" y="{y+4:.1f}" font-size="11" text-anchor="end" fill="#6b767c">{yv:g}</text>')
slot = pw / (XMAX - XMIN)
bw = slot * 0.78
for t, n in bins:
    x = ml + (t - XMIN) * slot + (slot - bw) / 2
    h = ph * n / ymax
    y = mt + ph - h
    if n:
        p.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{h:.1f}" fill="#6d28d9" rx="1.5"/>')
        p.append(f'<text x="{x+bw/2:.1f}" y="{y-4:.1f}" font-size="10" text-anchor="middle" fill="#334148">{n}</text>')
for v, c in ((mean, "#334148"), (median, "#94a3b8")):
    x = ml + (v - XMIN) / (XMAX - XMIN) * pw
    p.append(f'<line x1="{x:.1f}" y1="{mt}" x2="{x:.1f}" y2="{mt+ph}" stroke="{c}" stroke-width="1.4" stroke-dasharray="5 4"/>')
for t in range(XMIN, XMAX):
    x = ml + (t - XMIN) * slot
    p.append(f'<line x1="{x:.1f}" y1="{mt+ph}" x2="{x:.1f}" y2="{mt+ph+4}" stroke="#b8b2a4"/>')
    p.append(f'<text x="{x:.1f}" y="{mt+ph+16}" font-size="9.5" fill="#5d6a70" text-anchor="end" transform="rotate(-55 {x:.1f} {mt+ph+16})">{t}</text>')
p.append(f'<text x="{ml+pw/2:.1f}" y="{mt+ph+58}" font-size="12" text-anchor="middle" fill="#5d6a70">RTM − AMC temperature difference (°C), 1 °C bins</text>')
p.append('</svg>')
open("temp_survey/temperature_delta_distribution_1C.svg", "w").write("\n".join(p))
subprocess.run(["python3", "-c", """
import gi
gi.require_version('GdkPixbuf','2.0')
from gi.repository import GdkPixbuf
p=GdkPixbuf.Pixbuf.new_from_file('temp_survey/temperature_delta_distribution_1C.svg')
p.savev('temp_survey/temperature_delta_distribution_1C.png','png',[],[])
print('rendered',p.get_width(),p.get_height())
"""], check=True)

print("n=%d min=%g max=%g mean=%.2f median=%.2f std=%.2f" % (
    len(vals), min(vals), max(vals), mean, median, statistics.stdev(vals)))
print("histogram:", [(t, n) for t, n in bins if n])
