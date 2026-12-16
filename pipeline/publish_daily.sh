#!/bin/bash
set -euo pipefail
cd /Users/lzent/discover-blog
export PATH="/Users/lzent/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"

/usr/bin/python3 /Users/lzent/discover-blog/pipeline/run_daily.py 2
/usr/bin/python3 /Users/lzent/discover-blog/pipeline/build_site.py

git add assets content dist
if ! git diff --cached --quiet; then
  git commit -m "Auto-publish Discover briefs ($(date +%Y-%m-%d_%H%M))"
  git push origin main
  git subtree push --prefix dist origin gh-pages
fi
