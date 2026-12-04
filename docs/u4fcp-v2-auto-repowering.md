# Automatic re-powering for unknown reasons

Recurring, still-open issue: **AMC1's payload power (12VP0) drops and comes back
~8–9 s later on its own**, while the MMC (management controller) never resets.

## Signature

```
RTM 12 V off  →  (~8–9 s)  →  FMC rails on → clock → FPGA reconfig → RTM re-identify → healthy
```

- MMC uptime stays continuous (payload power-cycle, **not** a controller crash).
- After recovery: 35 sensors, RTM present, all `ok`.

## Timeline

| time | event | cause |
|---|---|---|
| 2025-11-30 ~13:17 | AMC1 payload re-powered | **confirmed** — hot-swap handle opened→closed (MCH: `Handle=0x02 opened` → `M4→M1` → `Handle=0x01 closed` → `M1→M4`) |
| 2025-12-01 ~15:10 | AMC1 payload re-powered **again** | **unknown** — MCH showed `AMC +12V go low` + link down; the handle event scrolled out of the ring buffer |

## Key clue (2025-12-01)

**"No IPMI access → no re-powering."** The re-powering only occurs while the
board is being accessed over IPMI. This points to the hot-swap handle *reporting*
path: the MCH only de-powers when it reads the "handle open" bit over IPMI, so a
transient false "open" in the hot-swap sensor (or a poll timeout) is what trips it.
Prime suspect: `hotswap_amc_sensor->readout_value` is a bitmask read-modified-written
by the hot-swap task and the IPMI task with no mutex.

No upstream report of this exact issue (closest: lnls-dig/openMMC#176, MMC misreporting
the handle state).

## Known vs. unknown

**Known:**
- Standard MicroTCA hot-swap sequence (quiesce → 12VP0 cut → re-activate), handled cleanly by the firmware.
- MCH log also shows other handle toggles (AMC5, AMC12 board insert/remove) and PM2
  voltage drops on channels 8/10/12/14 — physical crate activity and/or power-module instability.
- Not a firmware crash, and not an RTM/SDR bug.

**Unknown:**
- Exact trigger of the second event: physical handle toggle vs. power-module glitch vs. false handle detection.
- The UART monitor drops the trigger lines (`handle released` / `main power off` / `PP_good`),
  which is why the trigger is hard to see.

## Next step

Move the J-Link to AMC1 for lossless capture — RTT logging plus breakpoints on
`rtm_power_off()` / `hotswap_get_handle_status()` / `payload_check_pgood()` — to
catch the exact trigger of the next event.
