#!/bin/sh
set -eu

windows() {
    printf '%s\n' 'Use the original project for the Windows desktop.' \
        'https://github.com/android6/claude-dictate' >&2
    exit 1
}

case "$(uname -s)" in
    Darwin)
        printf '%s\n' 'Use the Mac project on macOS 26 or later.' \
            'https://github.com/maximcdq/claude-dictate-mac' 'For earlier macOS releases, see INSTALL.md.' >&2
        exit 1
        ;;
    MINGW*|MSYS*|CYGWIN*|Windows_NT) windows ;;
    Linux)
        if [ -n "${WSL_DISTRO_NAME:-}${WSL_INTEROP:-}" ]; then windows; fi
        case "$(uname -r)" in *[Mm]icrosoft*|*WSL*) windows ;; esac
        ;;
    *)
        echo 'This installer targets Linux desktops. See INSTALL.md for other platforms.' >&2
        exit 1
        ;;
esac

print_deps() (
    ID= ID_LIKE=
    if [ -r /etc/os-release ]; then
        . /etc/os-release
    elif [ -r /usr/lib/os-release ]; then
        . /usr/lib/os-release
    fi
    for distro in $ID $ID_LIKE; do
        case "$distro" in
            debian|ubuntu)
                echo sudo apt install git build-essential pkg-config libx11-dev libxi-dev libxtst-dev \
                    libxres-dev libglib2.0-dev python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 \
                    tmux alsa-utils xterm
                ;;
            fedora)
                echo sudo dnf install git gcc make pkgconf-pkg-config libX11-devel libXi-devel libXtst-devel \
                    libXres-devel glib2-devel python3-gobject gobject-introspection gtk3 libayatana-appindicator-gtk3 \
                    tmux alsa-utils xterm
                ;;
            arch)
                echo sudo pacman -S --needed git gcc make pkgconf libx11 libxi libxtst libxres glib2 \
                    python-gobject gtk3 libayatana-appindicator tmux alsa-utils xterm
                ;;
            *) continue ;;
        esac
        return 0
    done
    echo 'See the distribution-independent dependency list in INSTALL.md.' >&2
    return 1
)

case "$#:${1:-}" in
    1:--print-deps) print_deps; exit ;;
    1:--help|1:-h) echo 'Usage: ./install.sh [--print-deps]'; exit 0 ;;
    0:) ;;
    *) echo 'Usage: ./install.sh [--print-deps]' >&2; exit 2 ;;
esac

cd "$(dirname "$0")"
if ! make build/desktop.so || ! /usr/bin/python3 -c 'from dictate.app import Gtk, Indicator' || ! command -v tmux >/dev/null; then
    echo 'Check the build and runtime dependencies for your distribution.' >&2
    print_deps >&2 || :
    exit 1
fi
exec ./claude-dictate --install
