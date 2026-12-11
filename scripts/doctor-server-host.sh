#!/usr/bin/env bash
#
# doctor-server-host.sh
# ---------------------------------------------------------------------------
# Smart Rice — Production Host "doctor" (READ-ONLY diagnostic)
#
# Surfaces common misconfigurations and prints remediation hints. Performs NO
# mutations. Safe to run any time.
# ---------------------------------------------------------------------------
set -uo pipefail

echo "=== Smart Rice Host Doctor ==="

echo "--- 1. Uptime / load ---"
uptime 2>/dev/null || echo "uptime unavailable"

echo "--- 2. Disk usage (top mounts) ---"
df -hP 2>/dev/null | sort -k5 -h | tail -n +1 | head -20 || echo "df unavailable"

echo "--- 3. Memory ---"
free -h 2>/dev/null || awk '/MemTotal|MemAvailable/ {print}' /proc/meminfo

echo "--- 4. Docker health ---"
if command -v docker >/dev/null 2>&1; then
  docker info --format 'ServerVersion={{.ServerVersion}} Driver={{.Driver}} Root={{.DockerRootDir}}' 2>&1 | head -5
  echo "  Containers running: $(docker ps -q 2>/dev/null | wc -l)"
else
  echo "  docker not installed (expected before deploy)"
fi

echo "--- 5. Listening ports ---"
if command -v ss >/dev/null 2>&1; then ss -ltnp 2>/dev/null | head -30; else echo "  ss unavailable"; fi

echo "--- 6. Internal services accidentally public? ---"
for p in 5432 6379 9000 9001 8080; do
  if command -v ss >/dev/null 2>&1; then
    if ss -ltn 2>/dev/null | awk '{print $4}' | grep -q ":${p}\$"; then
      echo "  [WARN] port $p is LISTENING — must NOT be public. Bind to internal/Docker network."
    fi
  fi
done
echo "  (check complete)"

echo "--- 7. Secret root exposure ---"
if [ -d /etc/smart-rice ]; then
  perms=$(stat -c '%a %U:%G' /etc/smart-rice 2>/dev/null)
  echo "  /etc/smart-rice perms=$perms (expected 700 root:root)"
  if [ "$(stat -c '%a' /etc/smart-rice 2>/dev/null)" != "700" ]; then
    echo "  [WARN] tighten with: chmod 700 /etc/smart-rice && chown root:root /etc/smart-rice"
  fi
else
  echo "  /etc/smart-rice absent (bootstrap will create it)"
fi

echo "--- 8. NTP ---"
timedatectl 2>/dev/null | grep -i "system clock\|ntp" || echo "  timedatectl unavailable"

echo "=== Doctor done (read-only). No changes made. ==="
