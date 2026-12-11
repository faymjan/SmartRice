#!/bin/sh
set -eu

metadata_base=http://metadata.tencentyun.com/latest/meta-data
metadata() {
  curl --connect-timeout 2 --max-time 3 --fail --silent "$metadata_base/$1" 2>/dev/null || printf 'UNAVAILABLE'
}

public_ip=$(metadata public-ipv4)
private_ip=$(metadata local-ipv4)
instance_id=$(metadata instance-id)
region=$(metadata placement/region)
zone=$(metadata placement/zone)

. /etc/os-release
root_source=$(findmnt -n -o SOURCE /)
root_fs=$(findmnt -n -o FSTYPE /)
configured_ssh_ports=$(/usr/sbin/sshd -T 2>/dev/null | awk '$1 == "port" {print $2}' | sort -un | paste -sd, -)
current_ssh_port=$(printf '%s\n' "${SSH_CONNECTION:-}" | awk '{print $4}')
[ -n "$current_ssh_port" ] || current_ssh_port=${configured_ssh_ports:-UNKNOWN}
public_listeners=$(ss -H -lnt | awk '$4 ~ /(^|\[)(0\.0\.0\.0|::|\*)\]?(:|$)/ {print $4}' | sort -u | paste -sd, -)
[ -n "$public_listeners" ] || public_listeners=NONE
public_udp_listeners=$(ss -H -lnu | awk '$4 ~ /(^|\[)(0\.0\.0\.0|::|\*)\]?(:|$)/ {print $4}' | sort -u | paste -sd, -)
[ -n "$public_udp_listeners" ] || public_udp_listeners=NONE

if command -v ufw >/dev/null 2>&1; then
  ufw_status=$(ufw status 2>/dev/null | sed -n '1p')
else
  ufw_status=NOT_INSTALLED
fi

docker_version=$(docker --version 2>/dev/null || printf 'NOT_INSTALLED')
compose_version=$(docker compose version 2>/dev/null || printf 'NOT_INSTALLED')
sudo_available=NO
if [ "$(id -u)" -eq 0 ] || sudo -n true 2>/dev/null; then
  sudo_available=YES
fi

printf '%s\n' \
  "SERVER_INSTANCE_ID=$instance_id" \
  "SERVER_REGION=$region" \
  "SERVER_ZONE=$zone" \
  "SERVER_PUBLIC_IP=$public_ip" \
  "SERVER_PRIVATE_IP=$private_ip" \
  "OS=$PRETTY_NAME" \
  "KERNEL=$(uname -r)" \
  "CPU=$(nproc)" \
  "RAM_TOTAL=$(free -h | awk '/^Mem:/ {print $2}')" \
  "RAM_AVAILABLE=$(free -h | awk '/^Mem:/ {print $7}')" \
  "SWAP_TOTAL=$(free -h | awk '/^Swap:/ {print $2}')" \
  "DISK_TOTAL=$(df -hP / | awk 'NR == 2 {print $2}')" \
  "DISK_FREE=$(df -hP / | awk 'NR == 2 {print $4}')" \
  "FILESYSTEM=$root_source:$root_fs" \
  "INODE_FREE_PERCENT=$(df -Pi / | awk 'NR == 2 {gsub(/%/, "", $5); print 100-$5 "%"}')" \
  "TIMEZONE=$(timedatectl show -p Timezone --value 2>/dev/null || printf UNKNOWN)" \
  "NTP_SYNC=$(timedatectl show -p NTPSynchronized --value 2>/dev/null || printf UNKNOWN)" \
  "CURRENT_SSH_PORT=$current_ssh_port" \
  "CONFIGURED_SSH_PORTS=${configured_ssh_ports:-UNKNOWN}" \
  "CURRENT_LOGIN_USER=$(id -un)" \
  "CURRENT_SUDO_AVAILABLE=$sudo_available" \
  "CURRENT_UFW_STATUS=$ufw_status" \
  "CURRENT_DOCKER_VERSION=$docker_version" \
  "CURRENT_COMPOSE_VERSION=$compose_version" \
  "CURRENT_PUBLIC_LISTENERS=$public_listeners" \
  "CURRENT_PUBLIC_UDP_LISTENERS=$public_udp_listeners"

printf '%s\n' 'HOST_SERVICE_AUDIT_BEGIN'
for service in docker nginx caddy apache2 postgresql redis-server minio geoserver; do
  service_state=$(systemctl is-active "$service" 2>/dev/null || true)
  printf '%s=%s\n' "$service" "${service_state:-inactive}"
done
printf '%s\n' 'HOST_SERVICE_AUDIT_END'

printf '%s\n' 'HOST_BINARY_AUDIT_BEGIN'
for binary in docker nginx caddy apache2 psql redis-server minio geoserver; do
  if command -v "$binary" >/dev/null 2>&1; then
    printf '%s=%s\n' "$binary" "$(command -v "$binary")"
  else
    printf '%s=NOT_FOUND\n' "$binary"
  fi
done
printf '%s\n' 'HOST_BINARY_AUDIT_END'

printf '%s\n' 'RUNNING_SERVICE_INVENTORY_BEGIN'
systemctl list-units --type=service --state=running --no-legend --no-pager 2>/dev/null || true
printf '%s\n' 'RUNNING_SERVICE_INVENTORY_END'

printf '%s\n' 'SMART_RICE_DIRECTORY_AUDIT_BEGIN'
find /srv /opt /data -maxdepth 3 -iname '*smart*rice*' -print 2>/dev/null || true
printf '%s\n' 'SMART_RICE_DIRECTORY_AUDIT_END'

printf '%s\n' 'CONTAINER_AUDIT_BEGIN'
if command -v docker >/dev/null 2>&1; then
  docker ps -a --format '{{.ID}} {{.Image}} {{.Names}} {{.Ports}}'
else
  printf '%s\n' 'DOCKER_NOT_INSTALLED'
fi
printf '%s\n' 'CONTAINER_AUDIT_END'
