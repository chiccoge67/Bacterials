#!/bin/sh
# Compila BACTERIALS (versione C++). Uso:  ./compila.sh  e poi  ./bacterials
set -e
cd "$(dirname "$0")"

if [ "$(uname)" = "Darwin" ]; then
    if ! command -v brew >/dev/null; then
        echo "Serve Homebrew (https://brew.sh). Installalo e riprova."
        exit 1
    fi
    for p in cmake pkgconf sdl2 sdl2_ttf; do
        brew list "$p" >/dev/null 2>&1 || brew install "$p"
    done
elif ! command -v cmake >/dev/null || ! pkg-config --exists sdl2 SDL2_ttf zlib; then
    echo "Mancano gli strumenti. Su Ubuntu/Debian:"
    echo "  sudo apt install build-essential cmake pkg-config libsdl2-dev libsdl2-ttf-dev zlib1g-dev"
    exit 1
fi

cmake -S . -B build -DCMAKE_BUILD_TYPE=Release "$@"
cmake --build build -j 4
echo
echo "Fatto. Avvia con:  $(pwd)/bacterials"
