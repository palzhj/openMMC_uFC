# u4FCP-v2 temperature survey — 2026-12-29T19:51:22+08:00

AMC `TEMP UCD` / RTM `RTM TEMP UCD`, via NAT-MCH telnet `show_sensorinfo 5..16` on crate1–crate6.

| set | n | min | median | mean | max | std |
|---|---|---|---|---|---|---|
| AMC | 70 | 25 | 29.5 | 29.5 | 35 | 2.08 |
| RTM | 64 | 21 | 35.0 | 34.4 | 45 | 4.09 |
| All valid | 134 | 21 | 31.0 | 31.8 | 45 | 4.02 |

## AMC histogram (2 °C bins)

| bin (°C) | count |
|---|---|
| 24–26 | 2 |
| 26–28 | 15 |
| 28–30 | 19 |
| 30–32 | 26 |
| 32–34 | 6 |
| 34–36 | 2 |

## RTM histogram (2 °C bins)

| bin (°C) | count |
|---|---|
| 20–22 | 1 |
| 22–24 | 0 |
| 24–26 | 0 |
| 26–28 | 2 |
| 28–30 | 6 |
| 30–32 | 5 |
| 32–34 | 11 |
| 34–36 | 14 |
| 36–38 | 16 |
| 38–40 | 5 |
| 40–42 | 2 |
| 42–44 | 0 |
| 44–46 | 2 |

Notes:
- AMC1 RTM readings are skipped on all crates as requested (they report 0.0 C / >=unr, i.e. no RTM).
- 2 AMC slots did not answer `show_sensorinfo` (not detected), so their RTM is unavailable too: crate3 AMC7, crate4 AMC7.
