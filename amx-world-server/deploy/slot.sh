#!/usr/bin/env bash
# Installed on the VPS at /opt/amx-world/bin/slot.sh (root-owned). The deploy user may only sudo this script.
#   slot.sh deploy <staging|production> <image>
#   slot.sh heal <staging|production>
set -euo pipefail

CMD="$1"; SLOT="$2"
case "$SLOT" in staging) PORT=7778 ;; production) PORT=7777 ;; *) echo "bad slot"; exit 2 ;; esac
DIR="/opt/amx-world/$SLOT"
mkdir -p "$DIR"
cp -n /opt/amx-world/bin/compose.yml "$DIR/compose.yml"

healthy() {
  for _ in $(seq 1 20); do
    state="$(docker inspect -f '{{.State.Health.Status}}' "$(docker compose -f "$DIR/compose.yml" ps -q amx-world)" 2>/dev/null || true)"
    [ "$state" = "healthy" ] && return 0
    sleep 6
  done
  return 1
}

up() { printf 'IMAGE=%s\nPORT=%s\n' "$1" "$PORT" > "$DIR/.env"; docker compose -f "$DIR/compose.yml" --env-file "$DIR/.env" up -d --pull always; }

if [ "$CMD" = "deploy" ]; then
  IMAGE="$3"
  [[ "$IMAGE" =~ ^ghcr\.io/[a-z0-9._-]+/amx-world-server:[a-f0-9]{12}$ ]] || { echo "image not allowed"; exit 2; }
  PREV="$(cat "$DIR/last_good" 2>/dev/null || true)"
  up "$IMAGE"
  if healthy; then
    echo "$IMAGE" > "$DIR/last_good"; echo "deployed $IMAGE"
  else
    echo "unhealthy, rolling back"
    [ -n "$PREV" ] && up "$PREV"
    exit 1
  fi
elif [ "$CMD" = "heal" ]; then
  if healthy; then echo "none"; exit 0; fi
  docker compose -f "$DIR/compose.yml" --env-file "$DIR/.env" restart
  if healthy; then echo "restarted"; exit 0; fi
  PREV="$(cat "$DIR/last_good" 2>/dev/null || true)"
  if [ -n "$PREV" ]; then up "$PREV"; healthy && { echo "rolled_back"; exit 0; }; fi
  echo "failed"
else
  echo "bad command"; exit 2
fi
