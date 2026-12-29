# u4FCP-v2 temperature survey

One-shot survey of AMC (`TEMP UCD`) and RTM (`RTM TEMP UCD`) temperatures on
u4FCP-v2 modules in six crates (`crate1`–`crate6`), collected 2026-12-29
19:51 (UTC+08:00).

## Method

For every crate, connect with telnet to the NAT-MCH CLI and run
`show_sensorinfo <fru_id>` for FRU IDs 5–16 (FRU 5 = AMC1 … FRU 16 = AMC12).
`collect_temps.py` drives the telnet sessions (6 crates in parallel) and writes
`temps.csv` plus the raw console transcript `raw_telnet.log`.

`make_report.py` derives the histograms (2 °C bins), statistics and the
self-contained HTML report from `temps.csv`.

## Results

| set | n | min | median | mean | max | std |
|---|---|---|---|---|---|---|
| AMC `TEMP UCD` | 70 | 25.0 | 29.5 | 29.5 | 35.0 | 2.08 |
| RTM `RTM TEMP UCD` | 64 | 21.0 | 35.0 | 34.4 | 45.0 | 4.09 |

- AMC1 RTM readings are skipped: all six crates report `0.0 C / >=unr` (no RTM).
- AMC7 in crates `crate3` and `crate4` did not answer
  `show_sensorinfo` (FRU not detected), so neither AMC nor RTM data exists
  for those two slots.
- Only readings with state `ok` are used in the histograms/statistics.

## RTM − AMC difference

For every board with both readings (AMC1 and the two missing AMC7 slots excluded),
`delta = RTM TEMP UCD − TEMP UCD`.  n=64, mean +5.0 °C, median +5.25 °C,
range −5.5 … +19.0 °C, std 4.54 °C.

## Files

| file | contents |
|---|---|
| `temperature_report.html` | report with charts, statistics, per-crate summary and all readings |
| `temps.csv` | all 72 rows with AMC/RTM value and state |
| `amc_temps.csv`, `rtm_temps.csv` | valid readings only |
| `histogram_*.csv` | bin counts (AMC, RTM, all valid) |
| `temperature_distribution_1C.png/svg` | **merged AMC + RTM distribution figure, 1 °C bins** |
| `histogram_amc.svg/png`, `histogram_rtm.svg/png` | separate 2 °C histograms |
| `histogram_1c_amc.csv`, `histogram_1c_rtm.csv` | 1 °C bin counts |
| `deltas.csv` | per-board RTM − AMC temperature difference (64 boards) |
| `temperature_delta_distribution_1C.png/svg` | distribution of RTM − AMC, 1 °C bins |
| `histogram_1c_delta.csv` | 1 °C bin counts of RTM − AMC |
| `summary.md` | compact Markdown summary |
| `raw_telnet.log` | raw `show_sensorinfo` transcripts |

Regenerate with:

```sh
python3 temp_survey/collect_temps.py
python3 temp_survey/make_report.py
```
