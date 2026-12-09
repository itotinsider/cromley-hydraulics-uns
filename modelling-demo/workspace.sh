#!/usr/bin/env bash
# Modelling demo: build an isolated workspace for the modelling agent and print how to start it.
#
#   modelling-demo/workspace.sh
#
# The workspace lives outside the repo (Claude Code would otherwise load the repo's CLAUDE.md,
# which names the scenarios). It holds only library/, inventory/topics.csv, the agent's CLAUDE.md
# and model/ (format, checker, PDF reader, and your model from an earlier run when there is one): never the hand-made
# example, the RCA answer key or the simulators.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
DEMO="$REPO/modelling-demo"
WS="${CCD_MODEL_WORKSPACE:-$HOME/ccd-model}/$(date +%Y%m%d-%H%M%S)"

mkdir -p "$WS/work" "$WS/model" "$WS/inventory" "$WS/.claude"
cp -R "$REPO/rca-demo/library" "$WS/library"
cp "$REPO/inventory/topics.csv" "$WS/inventory/topics.csv"
cp "$DEMO/bot/CLAUDE.md" "$WS/CLAUDE.md"
cp "$DEMO/model/MODEL-FORMAT.md" "$DEMO/model/check_model.py" "$DEMO/model/read_pdf.py" "$WS/model/"
if [ -f "$DEMO/model/model.json" ]; then cp "$DEMO/model/model.json" "$WS/model/model.json"; fi
# deny rules apply in a new (untrusted) folder; allow rules would not, so the chat asks
cat > "$WS/.claude/settings.json" <<EOF
{
  "permissions": {
    "deny": ["Read(/$REPO/**)", "Grep(/$REPO/**)", "Glob(/$REPO/**)", "WebFetch", "WebSearch"]
  }
}
EOF

cat <<EOF
Workspace: $WS

  cd "$WS" && claude

A first prompt:
  Read library/drwpa/records/asset-register.csv, the unit schematics and the P&IDs. List the
  equipment hierarchy of Unit 1 and what you think is missing.

Then the model:
  Draft the plant model for Unit 1.

Bring the result back for review (Git ignores the file: it is your own output):
  cp "$WS/model/model.json" "$DEMO/model/model.json"
  python3 "$DEMO/model/check_model.py" "$DEMO/model/model.json" --library "$REPO/rca-demo"
EOF
