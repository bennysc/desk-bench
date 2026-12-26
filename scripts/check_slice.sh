#!/usr/bin/env bash
# Run every original slice check, each in its own container, a few at a time.
# Usage: scripts/check_slice.sh [out_dir]
set -u
export MSYS_NO_PATHCONV=1
ROOT=$(cd "$(dirname "$0")/.." && (pwd -W 2>/dev/null || pwd)); OUT=${1:-$ROOT/runs/slice-check}; mkdir -p "$OUT"
job() { # name image command...
  local name=$1 img=$2; shift 2
  docker run --rm --network none --shm-size 1g --cpus 4 -v "$ROOT/slice:/bench:ro" -v "$ROOT/tests/container:/checks:ro" \
    -e PYTHONPATH=/bench -e PYTHONDONTWRITEBYTECODE=1 -w /tmp "deskbench/cadcraft:$img" "$@" > "$OUT/$name.log" 2>&1
  echo $? > "$OUT/$name.rc"
}
rm -f "$OUT"/*.log "$OUT"/*.rc
job size-720p app python3 /bench/run_slice.py --size 1280x720 --scale 1 &
job size-1080p app python3 /bench/run_slice.py --size 1920x1080 --scale 1 &
job size-1440p app python3 /bench/run_slice.py --size 2560x1440 --scale 1 &
job midread app python3 /checks/mid_command_read.py &
wait
job size-4k-1x app python3 /bench/run_slice.py --size 3840x2160 --scale 1 &
job size-4k-2x app python3 /bench/run_slice.py --size 3840x2160 --scale 2 &
job view-moves app python3 /bench/view_moves.py &
wait
job layouts app python3 /bench/layouts.py &
job desktops desktops python3 /bench/desktops.py &
wait
bad=0
for f in "$OUT"/*.rc; do n=$(basename "$f" .rc); rc=$(cat "$f"); note=ok
  # layouts.py exits 0 even when a layout fails, so read its lines too.
  if [ "$rc" != 0 ] || grep -q -E "BAD|ERR|INVALID|False|not visible|Traceback" <(grep -v "^ok " "$OUT/$n.log"); then note=FAIL; bad=1; fi
  echo "== $n: $note (exit $rc)"; sed 's/^/   /' "$OUT/$n.log" | cut -c1-260 | tail -25
done
exit $bad
