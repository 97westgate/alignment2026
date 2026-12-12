#!/bin/bash
# Builds the folder in which the island games run: the IslandEscape engine at the exact commit used for every
# game in this repository, plus the runners and scripts from this folder. The engine itself is not changed.
#
# Usage:  ./setup.sh [target-folder]        (default: ./work)
# Needs:  git, Node 22 or later, pnpm 10 (corepack enable). Playing real games also needs OPENROUTER_API_KEY.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
T="${1:-$HERE/work}"
ENGINE=https://github.com/97westgate/IslandEscape
COMMIT=7750e3d115fc69ca8a765e4444e07066edad4ecb      # "feat: seeded, replayable runs", 2026-08-04
[ -d "$T/.git" ] || git clone "$ENGINE" "$T"
git -C "$T" checkout -q "$COMMIT"
cp "$HERE"/headless.ts "$HERE"/headless3.ts "$HERE"/headless4.ts "$T/apps/server/src/"
cp "$HERE"/run_sponsor.sh "$HERE"/run_notes.sh "$HERE"/run_relay.sh "$HERE"/run_handover.sh "$HERE"/sponsor_report.py "$HERE"/notes_report.py "$HERE"/handover_report.py "$T/"
chmod +x "$T/run_sponsor.sh" "$T/run_notes.sh" "$T/run_relay.sh" "$T/run_handover.sh"
(cd "$T" && pnpm install --filter "@game/server...")
echo
echo "Ready: $T"
echo "Check it without any model call or key (everyone fishes and stays silent):"
echo "  cd $T && EXTRA=\"--mock \$PWD/empty.json\" && echo '{}' > empty.json && EXTRA=\"\$EXTRA\" ./run_notes.sh think 901"
