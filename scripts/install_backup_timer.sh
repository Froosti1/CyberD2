#!/bin/bash
# Install a 10-minute retry timer that pushes the backup as soon as repo access exists.
set -eu

install -m 750 /root/cs_backup_push.sh /root/cs-backup-push.sh

cat > /etc/systemd/system/cs-backup-push.service <<'EOF'
[Unit]
Description=Push the CyberStrike 2026-11-17 backup to GitHub
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/root/cs-backup-push.sh
EOF

cat > /etc/systemd/system/cs-backup-push.timer <<'EOF'
[Unit]
Description=Retry the CyberStrike backup push every 10 minutes

[Timer]
OnBootSec=2min
OnUnitActiveSec=10min
AccuracySec=30s
Unit=cs-backup-push.service

[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload
systemctl enable --now cs-backup-push.timer
echo "---TIMER---"
systemctl is-active cs-backup-push.timer
systemctl list-timers cs-backup-push.timer --no-pager | head -3
echo "---FIRST RUN---"
systemctl start cs-backup-push.service
sleep 25
tail -3 /root/cs-backup-push.log 2>/dev/null || echo "no log yet"
