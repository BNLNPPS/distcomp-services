# The two faults of the Harvester version 2 trial on osgsub01 that need root
# (V2_TRIAL.md, Tests). Sent with the fault to run as its last line:
#   { cat faults-root.sh; echo 'pause 7200'; } | bin/on_harvester.py osgsub01 --root 'reason'
# Only the trial's service is named.
set -eu
trial=/var/data/atlpan/harvester-v2
unit=panda_harvester-v2-trial.service

say() { echo "$(date '+%m/%d %H:%M:%S ET') $*"; }

pause() {  # SECONDS; the host's systemd continues the processes
    systemctl kill -s STOP "$unit"; say "processes of $unit stopped for $1 s"
    systemd-run --quiet --on-active="$1" --unit=harvester-v2-trial-continue systemctl kill -s CONT "$unit"
    systemctl list-timers --no-pager harvester-v2-trial-continue.timer | sed -n 1,2p
}

restart_on_submit() {  # MINUTES to wait for the next submission
    # grep reads from a substitution, so that the restart does not wait for tail
    systemd-run --quiet --unit=harvester-v2-trial-restart /bin/bash -c "
        grep -m1 'submitting to submissionHost' \
            < <(timeout $(( $1 * 60 )) tail -n 0 -F $trial/log/panda-htcondor_submitter.log) &&
            systemctl restart $unit && date '+restarted %H:%M:%S.%3N'"
    say "$unit restarts at its next submission, within $1 minutes"
}

