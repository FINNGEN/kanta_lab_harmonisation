#!/usr/bin/env bash
set -euo pipefail

#
# Writes index.html in the gh-pages folder: a link to the development dashboard and
# one to every master (release) dashboard, newest first.
# Usage: buildPagesIndex.sh <PAGES_DIR> <OWNER/REPO>
#

PAGES_DIR="$1"
REPO="$2"
cd "$PAGES_DIR"

info() { # info <file> <key>
  grep -m1 "^$2=" "$1" 2>/dev/null | cut -d= -f2- || true
}

{
  cat <<HTML
<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kanta lab harmonisation dashboards</title>
<style>
  body { font: 15px/1.5 system-ui, sans-serif; max-width: 42rem; margin: 2rem auto; padding: 0 1rem; }
  code { background: #eee; padding: 0 .25em; border-radius: 3px; }
  li { margin: .25rem 0; }
</style></head><body>
<h1>Kanta lab harmonisation dashboards</h1>
<p>Source: <a href="https://github.com/${REPO}">${REPO}</a></p>
<h2>Main</h2>
HTML
  if compgen -G "master/*/index.html" >/dev/null; then
    echo "<ul>"
    for d in $(ls -1d master/*/ | sort -V -r); do
      v="$(basename "$d")"
      echo "<li><a href=\"master/${v}/\">${v}</a> &mdash; commit <code>$(info "master/${v}/info.txt" commit | cut -c1-7)</code>, built $(info "master/${v}/info.txt" built_utc) UTC</li>"
    done
    echo "</ul>"
  else
    echo "<p>No release yet.</p>"
  fi
  echo "<h2>Development</h2>"
  if [[ -f development/index.html ]]; then
    echo "<ul><li><a href=\"development/\">development</a> &mdash; latest, commit <code>$(info development/info.txt commit | cut -c1-7)</code>, built $(info development/info.txt built_utc) UTC</li></ul>"
  else
    echo "<p>Not published yet.</p>"
  fi
  echo "</body></html>"
} > index.html
