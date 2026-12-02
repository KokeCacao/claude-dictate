#!/bin/sh
set -eu
cd "$(dirname "$0")"
make build/desktop.so
/usr/bin/python3 -c 'from dictate.app import Gtk, Indicator'
exec ./claude-dictate --install
