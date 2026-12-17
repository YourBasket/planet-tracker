#!/usr/bin/env bash
# test_site.sh - build the web app and try it on your Pi before pushing to GitHub.
#   ./test_site.sh          then open http://localhost:8000 on the Pi
#                           (or http://<pi-address>:8000 from another device on your network)
set -e
cd "$(dirname "$0")"
python3 build_ui.py
echo
echo "Serving the web app at http://localhost:8000  (Ctrl+C to stop)"
python3 -m http.server 8000 --bind 0.0.0.0 --directory docs
