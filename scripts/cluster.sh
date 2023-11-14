#!/usr/bin/env bash
# A private PostgreSQL cluster that lives in .pg/ and shares nothing with any
# other server on the machine: own data, own port, own socket directory.
#
#   scripts/cluster.sh start|stop|status|destroy
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)/.pg"
data="$root/data"

# Debian and Ubuntu keep initdb and pg_ctl out of PATH.
if ! command -v initdb >/dev/null && command -v pg_config >/dev/null; then
  PATH="$PATH:$(pg_config --bindir)"
fi

running() { pg_ctl status -D "$data" >/dev/null 2>&1; }

start() {
  if running; then
    echo "already running"
    return
  fi

  if [[ ! -f "$data/PG_VERSION" ]]; then
    mkdir -p "$root"
    chmod 700 "$root"
    # TCP is open to every local user, so ask for a password there.
    python3 -c 'import secrets; print(secrets.token_hex(16))' >"$root/password"
    initdb -D "$data" -U records --pwfile="$root/password" \
      --auth-local=peer --auth-host=scram-sha-256 \
      --encoding=UTF8 --locale=C.UTF-8 >"$root/initdb.log"
  fi

  # Port 0 asks the kernel for any free port.
  local port
  port="$(python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')"

  # A socket path may be at most 107 bytes, which a deep checkout would exceed,
  # so the socket directory is a short temporary one.
  mktemp -d -t student-records.XXXXXX >"$root/socket_dir"

  pg_ctl start -w -D "$data" -l "$root/server.log" \
    -o "-p $port -c listen_addresses=127.0.0.1 -c unix_socket_directories=$(cat "$root/socket_dir")" >/dev/null

  # The file holds the password, so only the owner may read it.
  (umask 077 && echo "postgresql://records:$(cat "$root/password")@127.0.0.1:$port/postgres" >"$root/url")
  echo "started on port $port"
}

stop() {
  if running; then
    pg_ctl stop -w -m fast -D "$data" >/dev/null
    echo "stopped"
  else
    echo "not running"
  fi
  rm -f "$root/url"
  if [[ -f "$root/socket_dir" ]]; then
    # rmdir, not rm -r: it can only ever remove an empty directory.
    rmdir "$(cat "$root/socket_dir")" 2>/dev/null || true
    rm -f "$root/socket_dir"
  fi
}

case "${1:-}" in
  start) start ;;
  stop) stop ;;
  status) running && echo "running on $(sed 's/.*@//' "$root/url")" || echo "not running" ;;
  destroy) stop; rm -rf "$root" ;;
  *) echo "usage: $0 start|stop|status|destroy" >&2; exit 2 ;;
esac
