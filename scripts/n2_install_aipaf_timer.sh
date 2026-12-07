#!/bin/bash
set -eu
install -m 750 /root/n2_aipaf_push.sh /root/aipaf-push.sh

cat > /etc/systemd/system/aipaf-push.service <<'EOF'
[Unit]
Description=Push the CyberStrike snapshot to B1tBit/AIPAF
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/root/aipaf-push.sh
EOF

cat > /etc/systemd/system/aipaf-push.timer <<'EOF'
[Unit]
Description=Retry the AIPAF push every 10 minutes

[Timer]
OnBootSec=1min
OnUnitActiveSec=10min
AccuracySec=30s
Unit=aipaf-push.service

[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload
systemctl enable --now aipaf-push.timer
systemctl is-active aipaf-push.timer
systemctl start aipaf-push.service
sleep 25
echo "--- log"
tail -3 /root/aipaf-push.log 2>/dev/null || echo "no log yet"
echo "--- timer"
systemctl list-timers aipaf-push.timer --no-pager | head -3
