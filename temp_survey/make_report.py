#!/usr/bin/env python3
"""Build the temperature distribution report (SVG + HTML + bin CSVs) from temps.csv."""
import csv, html, math, statistics
from datetime import datetime

ROWS = list(csv.DictReader(open("temp_survey/temps.csv")))

def valid_amc(r):
    return r["amc_temp_c"] != "" and r["amc_state"] == "ok"
def valid_rtm(r):
    return r["rtm_temp_c"] != "" and r["rtm_state"] == "ok"

AMC = [float(r["amc_temp_c"]) for r in ROWS if valid_amc(r)]
RTM = [float(r["rtm_temp_c"]) for r in ROWS if valid_rtm(r)]
STAMP = ROWS[0]["timestamp"] if ROWS else ""

def pct(vals, q):
    xs = sorted(vals)
    if not xs: return float("nan")
    k = (len(xs) - 1) * q
    f = math.floor(k); c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)

def stats(vals):
    return {
        "n": len(vals), "min": min(vals), "max": max(vals),
        "mean": statistics.mean(vals), "median": statistics.median(vals),
        "std": statistics.stdev(vals) if len(vals) > 1 else 0.0,
        "p10": pct(vals, .10), "p25": pct(vals, .25),
        "p75": pct(vals, .75), "p90": pct(vals, .90),
    }

def bins(vals, start, end, step=2.0):
    out = []
    lo = start
    while lo < end - 1e-9:
        out.append((lo, lo + step, sum(1 for v in vals if lo <= v < lo + step)))
        lo += step
    return out

AMC_BINS = bins(AMC, 24, 36)
RTM_BINS = bins(RTM, 20, 46)
BOTH_BINS = bins(AMC + RTM, 20, 46)

def write_bins(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["bin_low_c", "bin_high_c", "count"])
        for lo, hi, n in rows:
            w.writerow([f"{lo:g}", f"{hi:g}", n])
write_bins("temp_survey/histogram_amc.csv", AMC_BINS)
write_bins("temp_survey/histogram_rtm.csv", RTM_BINS)
write_bins("temp_survey/histogram_all.csv", BOTH_BINS)

for name, ok, col in (("amc_temps.csv", valid_amc, "amc_temp_c"),
                      ("rtm_temps.csv", valid_rtm, "rtm_temp_c")):
    with open("temp_survey/" + name, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mch", "fru_id", "slot", "temp_c"])
        for r in ROWS:
            if ok(r):
                w.writerow([r["mch"], r["fru_id"], r["slot"], r[col]])

def svg_chart(vals, st, rows, title, color, height=340):
    W, H = 960, height
    ml, mr, mt, mb = 64, 24, 54, 52
    pw, ph = W - ml - mr, H - mt - mb
    ymax_count = max(n for _, _, n in rows) or 1
    # nice y max
    ymax = 5
    while ymax < ymax_count * 1.15:
        ymax += 5
    parts = []
    parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="DejaVu Sans, Noto Sans, Arial, sans-serif">')
    parts.append(f'<rect width="{W}" height="{H}" fill="#fbfaf7"/>')
    parts.append(f'<text x="{ml}" y="24" font-size="16" font-weight="600" fill="#1f2a2e">{html.escape(title)}</text>')
    parts.append(f'<text x="{ml}" y="42" font-size="12" fill="#5d6a70">n={st["n"]} · mean {st["mean"]:.1f} °C · median {st["median"]:.1f} °C · range {st["min"]:g}–{st["max"]:g} °C · 2 °C bins</text>')
    # grid + y labels
    for i in range(6):
        yv = ymax * i / 5
        y = mt + ph - ph * i / 5
        parts.append(f'<line x1="{ml}" y1="{y:.1f}" x2="{ml+pw}" y2="{y:.1f}" stroke="#e3dfd5" stroke-width="1"/>')
        parts.append(f'<text x="{ml-8}" y="{y+4:.1f}" font-size="11" text-anchor="end" fill="#6b767c">{yv:g}</text>')
    # bars
    nb = len(rows)
    slot = pw / nb
    bw = slot * 0.72
    for i, (lo, hi, n) in enumerate(rows):
        x = ml + slot * i + (slot - bw) / 2
        h = ph * n / ymax
        y = mt + ph - h
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{h:.1f}" fill="{color}" rx="2"/>')
        parts.append(f'<text x="{x+bw/2:.1f}" y="{y-5:.1f}" font-size="11" text-anchor="middle" fill="#334148">{n}</text>')
        parts.append(f'<text x="{x+bw/2:.1f}" y="{mt+ph+16:.1f}" font-size="10.5" text-anchor="middle" fill="#5d6a70">{lo:g}–{hi:g}</text>')
    parts.append(f'<text x="{ml+pw/2:.1f}" y="{H-8}" font-size="12" text-anchor="middle" fill="#5d6a70">Temperature (°C)</text>')
    # mean / median lines
    for val, c, lab in ((st["mean"], "#334148", "mean"), (st["median"], "#94a3b8", "median")):
        if rows[0][0] <= val < rows[-1][1]:
            x = ml + (val - rows[0][0]) / (rows[-1][1] - rows[0][0]) * pw
            parts.append(f'<line x1="{x:.1f}" y1="{mt}" x2="{x:.1f}" y2="{mt+ph}" stroke="{c}" stroke-width="1.4" stroke-dasharray="5 4"/>')
    parts.append(f'<text x="{ml+pw}" y="{H-8}" font-size="10.5" text-anchor="end" fill="#5d6a70">dashed: mean (dark) / median (light)</text>')
    parts.append('</svg>')
    return "\n".join(parts)

amc_st, rtm_st = stats(AMC), stats(RTM)
all_st = stats(AMC + RTM)
amc_svg = svg_chart(AMC, amc_st, AMC_BINS, "AMC temperature — TEMP UCD", "#0f766e")
rtm_svg = svg_chart(RTM, rtm_st, RTM_BINS, "RTM temperature — RTM TEMP UCD", "#b45309")
up_svg = svg_chart(AMC, amc_st, AMC_BINS, "AMC temperature — TEMP UCD", "#0f766e")
open("temp_survey/histogram_amc.svg", "w").write(amc_svg)
open("temp_survey/histogram_rtm.svg", "w").write(rtm_svg)

def crate_rows():
    out = []
    for host in sorted({r["mch"] for r in ROWS}):
        cr = [r for r in ROWS if r["mch"] == host]
        a = [float(r["amc_temp_c"]) for r in cr if valid_amc(r)]
        t = [float(r["rtm_temp_c"]) for r in cr if valid_rtm(r)]
        out.append((host, len(a), a, len(t), t))
    return out

def table_crate():
    h = ['<table><thead><tr><th>Crate (MCH)</th><th colspan="2">AMC temp</th><th colspan="2">RTM temp</th></tr>'
         '<tr><th></th><th>n</th><th>mean / range (°C)</th><th>n</th><th>mean / range (°C)</th></tr></thead><tbody>']
    for host, na, a, nt, t in crate_rows():
        h.append(f'<tr><td class="mono">{host}</td><td>{na}</td><td>{statistics.mean(a):.1f} / {min(a):g}–{max(a):g}</td>'
                 f'<td>{nt}</td><td>{statistics.mean(t):.1f} / {min(t):g}–{max(t):g}</td></tr>')
    h.append('</tbody></table>')
    return "\n".join(h)

def table_stats():
    h = ['<table><thead><tr><th>Set</th><th>n</th><th>min</th><th>p10</th><th>p25</th><th>median</th><th>mean</th><th>p75</th><th>p90</th><th>max</th><th>std</th></tr></thead><tbody>']
    for name, st in (("AMC TEMP UCD", amc_st), ("RTM TEMP UCD", rtm_st), ("All valid", all_st)):
        h.append(f'<tr><td>{name}</td><td>{st["n"]}</td>' + "".join(
            f'<td>{st[k]:.1f}</td>' for k in ("min","p10","p25","median","mean","p75","p90","max")) +
            f'<td>{st["std"]:.2f}</td></tr>')
    h.append('</tbody></table>')
    return "\n".join(h)

def table_raw():
    h = ['<table class="raw"><thead><tr><th>MCH</th><th>FRU</th><th>Slot</th><th>AMC temp (°C)</th><th>AMC state</th><th>RTM temp (°C)</th><th>RTM state</th></tr></thead><tbody>']
    for r in ROWS:
        amc = r["amc_temp_c"] if valid_amc(r) else "—"
        rtm = r["rtm_temp_c"] if valid_rtm(r) else "—"
        acls = ' class="miss"' if not valid_amc(r) else ''
        rcls = ' class="miss"' if not valid_rtm(r) else ''
        h.append(f'<tr><td class="mono">{r["mch"]}</td><td>{r["fru_id"]}</td><td>AMC{r["slot"]}</td>'
                 f'<td{acls}>{amc}</td><td>{r["amc_state"] or "not detected"}</td>'
                 f'<td{rcls}>{rtm}</td><td>{r["rtm_state"] or "not detected"}</td></tr>')
    h.append('</tbody></table>')
    return "\n".join(h)

missing_amc = [(r["mch"], int(r["slot"])) for r in ROWS if not valid_amc(r)]
invalid_rtm = [(r["mch"], int(r["slot"]), r["rtm_temp_c"], r["rtm_state"]) for r in ROWS if int(r["slot"]) != 1 and r["rtm_temp_c"] != "" and not valid_rtm(r)]
amc1_rtm_skipped = [r for r in ROWS if int(r["slot"]) == 1]
notes = []
notes.append("AMC1 RTM readings are skipped on all crates as requested (they report 0.0 C / >=unr, i.e. no RTM).")
if missing_amc:
    notes.append("%d AMC slots did not answer <code>show_sensorinfo</code> (not detected), so their RTM is unavailable too: %s." % (
        len(missing_amc), ", ".join("%s AMC%d" % x for x in missing_amc)))
if invalid_rtm:
    zero_unr = [x for x in invalid_rtm if x[2] == "0.0" and x[3] == ">=unr"]
    if zero_unr:
        notes.append("%d slots report <code>RTM TEMP UCD = 0.0 C / &gt;=unr</code> (no RTM present): %s." % (
            len(zero_unr), ", ".join("%s AMC%d" % (x[0], x[1]) for x in zero_unr)))
    other = [x for x in invalid_rtm if x not in zero_unr]
    if other:
        notes.append("Other invalid RTM readings: %s." % ", ".join("%s AMC%d (%s %s)" % x for x in other))

doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>u4FCP-v2 temperature survey — 6 crates</title>
<style>
:root {{ --ink:#1f2a2e; --muted:#5d6a70; --line:#e3dfd5; --paper:#fbfaf7; --teal:#0f766e; --amber:#b45309; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:#f3f0e8; color:var(--ink); font:14px/1.55 "DejaVu Sans", "Noto Sans", Arial, sans-serif; }}
main {{ max-width:1080px; margin:0 auto; padding:32px 28px 48px; background:var(--paper); }}
h1 {{ font-size:26px; margin:0 0 4px; letter-spacing:-.01em; }}
h2 {{ font-size:17px; margin:34px 0 12px; border-bottom:1px solid var(--line); padding-bottom:6px; }}
.sub {{ color:var(--muted); margin:0 0 22px; }}
.cards {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin:18px 0 8px; }}
.card {{ border:1px solid var(--line); border-radius:8px; padding:12px 14px; background:#fff; }}
.card .k {{ color:var(--muted); font-size:12px; text-transform:uppercase; letter-spacing:.06em; }}
.card .v {{ font-size:24px; font-weight:600; margin-top:2px; }}
.card .d {{ color:var(--muted); font-size:12px; }}
figure {{ margin:0; border:1px solid var(--line); border-radius:8px; overflow:hidden; background:#fbfaf7; }}
figure + figure {{ margin-top:14px; }}
figcaption {{ padding:8px 12px; font-size:12px; color:var(--muted); border-top:1px solid var(--line); background:#fff; }}
svg {{ display:block; width:100%; height:auto; }}
table {{ border-collapse:collapse; width:100%; margin:10px 0; font-size:13px; background:#fff; }}
th,td {{ border:1px solid var(--line); padding:6px 9px; text-align:right; }}
th {{ background:#f0ece2; font-weight:600; }}
td:first-child,th:first-child {{ text-align:left; }}
td.mono {{ font-family:"DejaVu Sans Mono", monospace; font-size:12px; }}
.raw {{ font-size:12px; }}
.raw td {{ padding:4px 8px; }}
.raw td:first-child {{ font-family:"DejaVu Sans Mono", monospace; }}
.miss {{ color:#b91c1c; font-weight:600; }}
.note {{ border-left:3px solid var(--amber); background:#fff7ed; padding:10px 14px; margin:12px 0; border-radius:0 6px 6px 0; }}
ul {{ margin:8px 0 8px 18px; padding:0; }}
li {{ margin:3px 0; }}
code {{ font-family:"DejaVu Sans Mono", monospace; font-size:12.5px; background:#f0ece2; padding:1px 4px; border-radius:3px; }}
.links a {{ color:var(--teal); }}
@media print {{ body {{ background:#fff; }} main {{ max-width:none; padding:0; }} }}
</style></head>
<body><main>
<h1>u4FCP-v2 temperature survey</h1>
<p class="sub">Six crates (NAT-MCH <code>crate1–crate6</code>) · 12 AMC slots each · collected {STAMP} via telnet <code>show_sensorinfo 5…16</code> · AMC sensor <code>TEMP UCD</code>, RTM sensor <code>RTM TEMP UCD</code></p>

<div class="cards">
  <div class="card"><div class="k">AMC readings</div><div class="v">{amc_st['n']} / {len(ROWS)}</div><div class="d">mean {amc_st['mean']:.1f} °C · {amc_st['min']:g}–{amc_st['max']:g} °C</div></div>
  <div class="card"><div class="k">RTM readings</div><div class="v">{rtm_st['n']} / {len(ROWS)}</div><div class="d">mean {rtm_st['mean']:.1f} °C · {rtm_st['min']:g}–{rtm_st['max']:g} °C</div></div>
  <div class="card"><div class="k">All valid readings</div><div class="v">{all_st['n']}</div><div class="d">mean {all_st['mean']:.1f} °C · median {all_st['median']:.1f} °C</div></div>
</div>

<h2>Distribution — 2 °C bins</h2>
<figure>{amc_svg}<figcaption>AMC temperature (TEMP UCD), {amc_st['n']} valid readings.</figcaption></figure>
<figure>{rtm_svg}<figcaption>RTM temperature (RTM TEMP UCD), {rtm_st['n']} valid readings. Readings flagged <code>&gt;=unr</code> (no RTM) are excluded.</figcaption></figure>

<h2>Summary statistics (°C)</h2>
{table_stats()}

<h2>Per crate</h2>
{table_crate()}

<h2>Data quality</h2>
{''.join('<div class="note">%s</div>' % n for n in notes)}
<ul>
<li>Bins are 2 °C wide; the bars in the charts cover {AMC_BINS[0][0]:g}–{AMC_BINS[-1][1]:g} °C (AMC) and {RTM_BINS[0][0]:g}–{RTM_BINS[-1][1]:g} °C (RTM).</li>
<li>Only readings with state <code>ok</code> enter the statistics and plots; every raw row is kept in the table below.</li>
<li>Source data: <a href="temps.csv">temps.csv</a> · clean lists: <a href="amc_temps.csv">amc_temps.csv</a>, <a href="rtm_temps.csv">rtm_temps.csv</a> · AMC bins: <a href="histogram_amc.csv">histogram_amc.csv</a> · RTM bins: <a href="histogram_rtm.csv">histogram_rtm.csv</a> · all bins: <a href="histogram_all.csv">histogram_all.csv</a> · raw telnet log: <a href="raw_telnet.log">raw_telnet.log</a>.</li>
</ul>

<h2>All readings</h2>
{table_raw()}
</main></body></html>
"""
open("temp_survey/temperature_report.html", "w").write(doc)

# Markdown summary
md = [f"# u4FCP-v2 temperature survey — {STAMP}", "",
      "AMC `TEMP UCD` / RTM `RTM TEMP UCD`, via NAT-MCH telnet `show_sensorinfo 5..16` on crate1–crate6.", "",
      "| set | n | min | median | mean | max | std |", "|---|---|---|---|---|---|---|"]
for name, st in (("AMC", amc_st), ("RTM", rtm_st), ("All valid", all_st)):
    md.append(f"| {name} | {st['n']} | {st['min']:g} | {st['median']:.1f} | {st['mean']:.1f} | {st['max']:g} | {st['std']:.2f} |")
md += ["", "## AMC histogram (2 °C bins)", "", "| bin (°C) | count |", "|---|---|"]
md += [f"| {lo:g}–{hi:g} | {n} |" for lo, hi, n in AMC_BINS]
md += ["", "## RTM histogram (2 °C bins)", "", "| bin (°C) | count |", "|---|---|"]
md += [f"| {lo:g}–{hi:g} | {n} |" for lo, hi, n in RTM_BINS]
md += ["", "Notes:"]
md += ["- " + n.replace("<code>", "`").replace("</code>", "`") for n in notes]
open("temp_survey/summary.md", "w").write("\n".join(md) + "\n")
print("wrote report, svgs, bins, summary")
