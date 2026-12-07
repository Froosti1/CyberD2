#!/bin/sh
# Reset lab target state before a validation run.
/usr/sbin/userdel -r aipaf 2>/dev/null
rm -rf /home/aipaf
rm -rf /var/spool/cron/crontabs 2>/dev/null
rm -f /etc/cron.d/aipaf* 2>/dev/null
id aipaf 2>&1
echo "reset-done"
