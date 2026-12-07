#!/usr/bin/env bash

set -euo pipefail

destination="${1:?Usage: download-firefox-gui-addons.sh DESTINATION}"
mkdir -p "$destination"
xpi="$destination/sidebery.xpi"
toggle="$destination/userchrome-toggle-extended.xpi"

curl --fail --location --retry 3 --max-time 60 \
  https://addons.mozilla.org/firefox/downloads/file/5326602/sidebery-5.7.0.xpi \
  -o "$xpi"
curl --fail --location --retry 3 --max-time 60 \
  https://addons.mozilla.org/firefox/downloads/file/4341014/userchrome_toggle_extended-2.0.1.xpi \
  -o "$toggle"

printf '%s  %s\n' \
  a06f234d80eb7fde584b148ae084f8aea84f1655d46cbba34271c13f10f44fa5 "$xpi" \
  3f5be2684284c0b79aaad0f70872a87f21a9a1329a5eaf8e60090e6f0e6a741d "$toggle" \
  | shasum -a 256 -c
