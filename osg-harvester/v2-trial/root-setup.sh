# The root steps of the Harvester version 2 trial on osgsub01 (V2_TRIAL.md):
# the database schema with its own user, and the service unit. Run through
# bin/on_harvester.py osgsub01 --root, after configure.py. Starts nothing.
set -eu
cfg=/var/data/atlpan/harvester-v2/venv/etc/panda/panda_harvester.cfg
password=$(sed -n '/^\[db\]/,/^\[/s/^password = //p' "$cfg")
[ ${#password} -eq 40 ] || { echo "no trial password in $cfg"; exit 1; }
mysql <<SQL
CREATE DATABASE IF NOT EXISTS HARVESTER_V2;
CREATE USER IF NOT EXISTS 'harvester_v2'@'localhost' IDENTIFIED BY '$password';
GRANT ALL PRIVILEGES ON HARVESTER_V2.* TO 'harvester_v2'@'localhost';
SQL
mysql -N -e "SHOW DATABASES LIKE 'HARVESTER%'; SELECT user, host FROM mysql.user WHERE user LIKE 'harvester%'"

unit=/etc/systemd/system/panda_harvester-v2-trial.service
sed -e 's/^Description=.*/Description=PanDA Harvester version 2 trial/' \
    -e 's#^EnvironmentFile=.*#EnvironmentFile=/var/data/atlpan/harvester-v2/venv/etc/sysconfig/panda_harvester_env#' \
    /etc/systemd/system/panda_harvester-uwsgi.service > "$unit"
grep -q '^EnvironmentFile=/var/data/atlpan/harvester-v2/' "$unit"
systemctl daemon-reload
systemctl cat panda_harvester-v2-trial.service
