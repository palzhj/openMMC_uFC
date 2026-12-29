#!/usr/bin/env python3
"""Collect AMC / RTM temperatures from the u4FCP-v2 modules via the NAT-MCH
telnet CLI (`show_sensorinfo <fru_id>`).  Set the MCH addresses in the
CRATE_MCHS environment variable (comma separated) - they are not kept in the
repository."""
import concurrent.futures
import csv
import re
import socket
import time
import os
from datetime import datetime

HOSTS = [h.strip() for h in os.environ.get("CRATE_MCHS", "").split(",") if h.strip()]
if not HOSTS:
    raise SystemExit("set CRATE_MCHS to the comma-separated MCH addresses")
FRU_IDS = list(range(5, 17))            # FRU 5..16 == AMC1..AMC12
TEMP_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s+C\s+(\S+)")


def query_host(host):
    rows, raw = [], []
    s = socket.create_connection((host, 23), timeout=10)
    s.settimeout(0.4)
    time.sleep(1.0)
    try:
        s.recv(65536)
    except Exception:
        pass
    def read_until_prompt(timeout=8.0):
        buf = b""
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                d = s.recv(65536)
                if not d:
                    break
                buf += d
                if b"nat> " in buf:
                    break
            except socket.timeout:
                continue
            except Exception:
                break
        return buf.decode("latin-1", "replace")
    for fru in FRU_IDS:
        cmd = "show_sensorinfo %d" % fru
        s.sendall(cmd.encode() + b"\r\n")
        out = read_until_prompt()
        raw.append("### %s :: %s\n%s\n" % (host, cmd, out))
        amc = rtm = None
        amc_state = rtm_state = ""
        title = ""
        for line in out.splitlines():
            if "Sensor Information for" in line:
                title = line.strip()
            if not line.rstrip().endswith(("TEMP UCD", "RTM TEMP UCD")):
                continue
            m = TEMP_RE.search(line)
            if line.rstrip().endswith("RTM TEMP UCD"):
                if m:
                    rtm, rtm_state = float(m.group(1)), m.group(2)
                elif " na " in line or " disabled " in line:
                    rtm_state = "na" if " na " in line else "disabled"
            elif line.rstrip().endswith("TEMP UCD"):
                if m:
                    amc, amc_state = float(m.group(1)), m.group(2)
        rows.append({
            "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
            "mch": host,
            "fru_id": fru,
            "slot": fru - 4,             # FRU 5 -> AMC1
            "title": title,
            "amc_temp_c": "" if amc is None else amc,
            "amc_state": amc_state,
            "rtm_temp_c": "" if rtm is None else rtm,
            "rtm_state": rtm_state,
        })
        time.sleep(0.15)
    s.close()
    return rows, "".join(raw)


def main():
    all_rows, logs = [], []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(query_host, h): h for h in HOSTS}
        for fut in concurrent.futures.as_completed(futs):
            host = futs[fut]
            try:
                rows, raw = fut.result()
            except Exception as exc:
                print("ERROR %s: %s" % (host, exc))
                continue
            all_rows.extend(rows)
            logs.append(raw)
            temps = [r for r in rows if r["amc_temp_c"]]
            rtms = [r for r in rows if r["rtm_temp_c"]]
            print("%s: %d AMC temps, %d RTM temps" % (host, len(temps), len(rtms)))
    all_rows.sort(key=lambda r: (r["mch"], r["fru_id"]))
    with open("temp_survey/temps.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)
    with open("temp_survey/raw_telnet.log", "w") as f:
        f.write("".join(logs))
    print("wrote temp_survey/temps.csv (%d rows)" % len(all_rows))


if __name__ == "__main__":
    main()
