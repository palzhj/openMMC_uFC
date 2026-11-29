#!/bin/sh
# shutdown_amc.sh -- power OFF the AMC payloads of slots 12..2, one by one,
# through the NAT-MCH command line (telnet), then verify with `show_pm`.
#
#   usage: shutdown_amc.sh [mch-ip] [options]
#
#   mch-ip          IP address of the MCH (NAT-MCH)   (default 192.168.1.41)
#   --port N        telnet port                      (default 23)
#   --slot S        AMC slot(s) to shut down: N, comma list (6,8) or a
#                   range (12-2). Highest slot first. With no --slot the
#                   default is AMC 12,11,...,2 one by one.
#   --offset N      FRU id = slot + offset           (default 4)
#   --delay SEC     pause between shutdown cmds      (default 1)
#   --user USER     login username                   (default ADMIN)
#   --pass PASS     login password                   (default ADMIN)
#   --login         handle the MCH login prompt
#   --no-login      skip the login prompt            (default)
#   --no-verify     fire and forget, skip the show_pm check
#   --retries N     retries when a slot is still up  (default 3)
#   --retry-delay S pause before a retry             (default 2)
#   --verify-wait S wait before reading show_pm      (default 3)
#   --off-current A current at/below which a slot is off (default 0.1 A)
#   --dry-run       print the commands, do not connect
#
# FRU id mapping (NAT-MCH default): FRU 1..4 are the MCH/CU/PM, so the AMC in
# physical slot N is FRU id N+4 -- AMC12 -> 16, AMC6 -> 10 (matches this repo's
# own logs and the NAT-MCH `show_fru` table). Override with --offset.
#
# Verification: after `shutdown <fru>` the script reads `show_pm` and looks at
# the target AMC row. The payload-power (PP) column is "-" (or the Amps column
# is "-"/below --off-current) once the payload is off. Slots that are still up
# are retried --retries times; every slot is reported OK/FAIL at the end.
#
# The telnet session is driven with timed input (no `expect` needed) and the
# `show_pm` table is parsed with awk.

set -eu

usage() {
    awk 'NR==1 { next } /^# FRU id mapping/ { exit } { print }' "$0"
}

IP=192.168.1.41
IP_SET=0
PORT=23
FROM=12
TO=2
SLOTS_RAW=""
OFFSET=4
DELAY=1
USER=ADMIN
PASS=ADMIN
LOGIN=0
VERIFY=1
RETRIES=3
RDELAY=2
VWAIT=3
OFFCUR=0.1
DRY=0

while [ $# -gt 0 ]; do
    case "$1" in
        --port)         PORT=$2; shift 2 ;;
        --slot)         SLOTS_RAW="$SLOTS_RAW $2"; shift 2 ;;
        --offset)       OFFSET=$2; shift 2 ;;
        --delay)        DELAY=$2; shift 2 ;;
        --user)         USER=$2; shift 2 ;;
        --pass)         PASS=$2; shift 2 ;;
        --login)        LOGIN=1; shift ;;
        --no-login)     LOGIN=0; shift ;;
        --no-verify)    VERIFY=0; shift ;;
        --retries)      RETRIES=$2; shift 2 ;;
        --retry-delay)  RDELAY=$2; shift 2 ;;
        --verify-wait)  VWAIT=$2; shift 2 ;;
        --off-current)  OFFCUR=$2; shift 2 ;;
        --dry-run)      DRY=1; shift ;;
        -h|--help)      usage; exit 0 ;;
        -*)             echo "unknown option: $1" >&2; usage >&2; exit 1 ;;
        *)              [ "$IP_SET" = 0 ] || { echo "IP given twice: $1" >&2; exit 1; }
                        IP=$1; IP_SET=1; shift ;;
    esac
done

[ -n "$SLOTS_RAW" ] || [ "$FROM" -ge "$TO" ] || { echo "--from ($FROM) must be >= --to ($TO)" >&2; exit 1; }
[ "$DELAY" -ge 0 ] || { echo "--delay must be >= 0" >&2; exit 1; }
[ "$RETRIES" -ge 0 ] || { echo "--retries must be >= 0" >&2; exit 1; }

# Build the ordered slot list to act on (highest slot first).
#   --slot accepts N, a comma list (6,8), or an A-B / A..B range (12-2).
#   Without --slot the default range is FROM..TO = 12..2 (highest first).
is_num() { case "$1" in ''|*[!0-9]*) return 1 ;; esac; return 0; }

SLOT_LIST=""
if [ -n "$SLOTS_RAW" ]; then
    ADDSLOTS=""
    specs=$(printf '%s' "$SLOTS_RAW" | tr ',' ' ')
    for spec in $specs; do
        case "$spec" in
            *..*) lo=${spec%%..*}; hi=${spec##*..} ;;
            *-*)  lo=${spec%%-*};  hi=${spec##*-}  ;;
            *)    lo=$spec;        hi=$spec         ;;
        esac
        if ! is_num "$lo" || ! is_num "$hi"; then
            echo "bad --slot value: $spec" >&2
            exit 1
        fi
        if [ "$lo" -gt "$hi" ]; then t=$lo; lo=$hi; hi=$t; fi
        n=$lo
        while [ "$n" -le "$hi" ]; do
            case " $ADDSLOTS " in
                *" $n "*) ;;
                *) ADDSLOTS="$ADDSLOTS $n" ;;
            esac
            n=$((n + 1))
        done
    done
    top=0
    for s in $ADDSLOTS; do
        if [ "$s" -gt "$top" ]; then top=$s; fi
    done
    n=$top
    while [ "$n" -ge 0 ]; do
        case " $ADDSLOTS " in
            *" $n "*) SLOT_LIST="${SLOT_LIST}${SLOT_LIST:+ }$n" ;;
        esac
        n=$((n - 1))
    done
else
    n=$FROM
    while [ "$n" -ge "$TO" ]; do
        SLOT_LIST="${SLOT_LIST}${SLOT_LIST:+ }$n"
        n=$((n - 1))
    done
fi

FRUS=""
for s in $SLOT_LIST; do
    FRUS="${FRUS}${FRUS:+ }$((s + OFFSET))"
done

echo "== shutdown AMC slots: $SLOT_LIST  (FRU ids: $FRUS) via MCH $IP:$PORT" >&2

if [ "$DRY" = 1 ]; then
    for fru in $FRUS; do
        echo "shutdown $fru"
    done
    exit 0
fi

command -v telnet >/dev/null 2>&1 || { echo "telnet not found" >&2; exit 1; }

if [ "$VERIFY" = 0 ]; then
    echo "== --no-verify: sending commands only, no result check" >&2
    nrc=0
    {
        if [ "$LOGIN" = 1 ]; then
            sleep 2; printf '%s\r\n' "$USER"
            sleep 2; printf '%s\r\n' "$PASS"
            sleep 2
        fi
        for fru in $FRUS; do
            printf 'shutdown %s\r\n' "$fru"
            sleep "$DELAY"
        done
        printf 'quit\r\n'
    } 2>/dev/null | telnet "$IP" "$PORT" || nrc=$?
    if [ "$nrc" -ne 0 ]; then
        echo "== no-verify: telnet exited $nrc" >&2
    fi
    echo "== done (unverified)" >&2
    exit "$nrc"
fi

# ---- verified path: drive telnet with timed input, parse `show_pm` ----

# amc_off <show_pm-output-file> <slot> <offcur>  -> prints off|on|unknown
# Row layout: chan FRU FruId primPM secPM PS1 POn ENA MP PP [Amps]
amc_off() {
    awk -v amc="AMC$2" -v offcur="$3" '
        BEGIN { result = "unknown" }
        {
            n = split($0, a, /[ \t]+/)
            fi = 0
            for (i = 1; i <= n; i++) if (a[i] == amc) { fi = i; break }
            if (!fi) next
            cnt = n - fi
            if (cnt < 8) { result = "off"; exit }
            pp = a[fi + 8]
            if (pp == "-" || pp == "0" || pp == "N" || pp == "n") { result = "off"; exit }
            if (cnt >= 9) {
                amps = a[fi + 9]
                if (amps == "-") { result = "off"; exit }
                if (amps ~ /^[0-9]+(\.[0-9]+)?$/ && (amps + 0) <= offcur) {
                    result = "off"; exit
                }
            }
            result = "on"; exit
        }
        END { print result }
    ' "$1"
}

PENDING="$SLOT_LIST"
round=0
while [ -n "$PENDING" ] && [ "$round" -le "$RETRIES" ]; do
    if [ "$round" -gt 0 ]; then
        echo "== retry $round/$RETRIES for slots:$PENDING" >&2
        sleep "$RDELAY"
    fi

    out=$(mktemp "${TMPDIR:-/tmp}/amc_shutdown.XXXXXX")
    {
        sleep 1
        if [ "$LOGIN" = 1 ]; then
            printf '%s\r\n' "$USER"; sleep 2
            printf '%s\r\n' "$PASS"; sleep 2
        fi
        for slot in $PENDING; do
            printf 'shutdown %d\r\n' "$((slot + OFFSET))"
            sleep "$DELAY"
        done
        sleep "$VWAIT"
        printf 'show_pm\r\n'
        sleep 2
        printf 'quit\r\n'
    } 2>/dev/null | timeout 40 telnet "$IP" "$PORT" > "$out" 2>/dev/null || true

    if [ "$round" -eq 0 ] && ! grep -q 'AMC' "$out" 2>/dev/null; then
        echo "== no show_pm data from $IP:$PORT (connection or CLI problem?)" >&2
        rm -f "$out"
        break
    fi

    newpending=""
    for slot in $PENDING; do
        if [ "$(amc_off "$out" "$slot" "$OFFCUR")" = "off" ]; then
            echo "RESULT AMC$slot (FRU $((slot + OFFSET))): OK"
        else
            newpending="$newpending $slot"
        fi
    done
    PENDING=$(printf '%s' "$newpending" | sed 's/^ *//')
    rm -f "$out"
    round=$((round + 1))
done

fails=0
for slot in $PENDING; do
    echo "RESULT AMC$slot (FRU $((slot + OFFSET))): FAIL"
    fails=$((fails + 1))
done

total=$(printf '%s' "$SLOT_LIST" | wc -w | tr -d ' ')
ok=$((total - fails))
echo "SUMMARY: $ok/$total shut down OK, $fails failed"
if [ "$fails" -gt 0 ]; then
    echo "== done: some AMC slots FAILED" >&2
    exit 1
fi
echo "== done: all selected AMC slots shut down" >&2
exit 0
