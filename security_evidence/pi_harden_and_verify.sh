#!/usr/bin/env bash
# SPADE Risks 3 & 4 Evidence Helper - Raspberry Pi OS Hardening (UFW + SSH)
# Run on the Raspberry Pi:
#   chmod +x pi_harden_and_verify.sh && sudo ./pi_harden_and_verify.sh

set -euo pipefail

echo "=== [1/4] Ensuring UFW firewall is installed ==="
if ! command -v ufw >/dev/null 2>&1; then
    apt-get update && apt-get install -y ufw
fi

echo "=== [2/4] Configuring UFW (Allow SSH first to prevent lockout) ==="
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp comment 'Allow SSH management'
ufw allow 5353/udp comment 'Allow mDNS (.local discovery)'
ufw --force enable

echo "=== [3/4] Hardening SSH daemon config ==="
cat <<'EOF' > /etc/ssh/sshd_config.d/99-spade-hardening.conf
PermitRootLogin no
MaxAuthTries 3
X11Forwarding no
ClientAliveInterval 300
ClientAliveCountMax 2
EOF

sshd -t
systemctl reload ssh || systemctl reload sshd

echo ""
echo "================================================================"
echo "  SCREENSHOT EVIDENCE OUTPUT BELOW (UFW + SS + SSH HARDENING)"
echo "================================================================"
echo ""
echo "$ sudo ufw status verbose"
ufw status verbose
echo ""
echo "$ sudo ss -tulnp"
ss -tulnp
echo ""
echo "$ sudo sshd -T | grep -E 'permitrootlogin|maxauthtries|x11forwarding'"
sshd -T | grep -E '^(permitrootlogin|maxauthtries|x11forwarding) '
echo ""
echo "================================================================"
