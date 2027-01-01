#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="$DIR/work-demo"
rm -rf "$WORK"

echo "==> 1. Generate BrowserMCP search scripts for Mumbai"
"$DIR/ghunt.sh" search-cmd --city mumbai --out "$WORK/scripts"

echo ""
echo "==> 2. Ingest & rank sample CUDA >=16GB GPU + desktop dump"
"$DIR/ghunt.sh" ingest "$DIR/examples/sample_search.json" --city mumbai+pune --min-vram 16 --out "$WORK"

echo ""
echo "==> 3. Generate description-inspection scripts"
"$DIR/ghunt.sh" inspect-cmd "$WORK/candidates.json" --limit 10 --out "$WORK/scripts"

echo ""
echo "==> 4. Analyze descriptions (flag scams & dead cards) and render Markdown report"
"$DIR/ghunt.sh" analyze "$WORK/candidates.json" \
  --descriptions "$DIR/examples/sample_descriptions.json" \
  --city mumbai --ref-year 2027 --out "$WORK"

echo ""
cat "$WORK/mumbai-cuda-gpu-deals.md"
