#!/bin/bash
# Friday deploy workflow:
#   1. Drop new CSVs into /data
#   2. Run: ./deploy.sh
#   3. Done — live URL refreshes automatically

set -e

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Autobahn LinkedIn Dashboard — Deploy"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Build data.js from CSVs
python3 build.py

echo ""
echo "Staging changes..."
git add data.js data/competitors/ index.html

# Stage any new/updated CSVs if you want them tracked (optional — comment out to exclude raw data)
# git add data/*.csv

WEEK=$(date +"%Y-%m-%d")
git commit -m "Dashboard update: week of $WEEK" || {
  echo "Nothing new to commit — data.js unchanged."
  exit 0
}

echo ""
echo "Pushing to GitHub..."
git push

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Done. Dashboard will refresh in ~30s."
echo "  GitHub Pages URL:"
git remote get-url origin | sed 's/git@github.com:/https:\/\//' | sed 's/\.git$//' | \
  python3 -c "import sys; u=sys.stdin.read().strip(); parts=u.replace('https://github.com/','').split('/'); print(f'  https://{parts[0].lower()}.github.io/{parts[1]}')" 2>/dev/null || \
  echo "  (see Settings › Pages in your GitHub repo)"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
