#!/bin/sh
# Build a standalone package of the game (Linux/macOS: ':' separator,
# Windows: use ';' instead). Output: dist/pac-man/
set -e
python3 -m PyInstaller --noconfirm --onedir --name pac-man \
    --collect-all mlx \
    --add-data "graphics/images:graphics/images" \
    --add-data "graphics/font.json:graphics" \
    pac-man.py
cp config.json README_PACKAGE.txt dist/pac-man/
echo "Package ready in dist/pac-man/ (run: ./pac-man config.json)"
echo "Upload to itch.io (private/unlisted):"
echo "  butler push dist/pac-man <user>/<game>:linux"
