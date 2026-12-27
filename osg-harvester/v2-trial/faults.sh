# The faults of the Harvester version 2 trial on osgsub01 (V2_TRIAL.md, Tests).
# Sent with the fault to run as its last line:
#   { cat faults.sh; echo 'kill_waiting 3'; } | bin/on_harvester.py osgsub01
# They run as atlpan; pause and restart are in faults-root.sh.
# Only the trial's relay and pilots are named.
set -eu
trial=/var/data/atlpan/harvester-v2
mine='harvesterID == "BNL_osg_harvester_v2_trial"'

say() { echo "$(date '+%m/%d %H:%M:%S ET') $*"; }

waiting() {  # the ids of the first N waiting pilots
    condor_q -constraint "$mine && JobStatus == 1 && NumJobStarts == 0" -af:j QDate | sort -k2n | awk -v n="$1" 'NR <= n {print $1}'
}

kill_waiting() {
    ids=$(waiting "$1"); [ -n "$ids" ] || { say "no waiting pilot"; return 1; }
    condor_rm $ids; say "removed" $ids
}

hold_waiting() {
    ids=$(waiting "$1"); [ -n "$ids" ] || { say "no waiting pilot"; return 1; }
    condor_hold -reason "Harvester v2 trial" $ids; say "held" $ids
}

start_relay() {
    setsid nohup "$trial/venv/bin/python" "$trial/schedd_relay.py" run "$trial/relay" \
        > "$trial/relay/relay.log" 2>&1 < /dev/null &
    sleep 2; cat "$trial/relay/relay.log"
}

freeze_relay() {  # SECONDS without an answer from the schedd
    pid=$(cat "$trial/relay/relay.pid")
    grep -q schedd_relay "/proc/$pid/cmdline" || { say "no relay with pid $pid"; return 1; }
    kill -STOP "$pid"; say "relay $pid stopped for $1 s" | tee -a "$trial/relay/faults.log"
    setsid nohup sh -c "sleep $1; kill -CONT $pid; echo \"\$(date '+%m/%d %H:%M:%S ET') relay $pid continued\" >> $trial/relay/faults.log" \
        > /dev/null 2>&1 < /dev/null &
}

