#!/usr/bin/env python3
"""Generate PWA icon PNGs from the SVG favicon.

Run once:  python generate_icons.py

Requires cairosvg:  pip install cairosvg
Or use any SVG-to-PNG tool / online converter and place the files as:
  public/icons/icon-192.png  (192×192)
  public/icons/icon-512.png  (512×512)
"""

import sys
from pathlib import Path

SIZES = [192, 512]
SVG_PATH = Path(__file__).parent / "public" / "icons" / "favicon.svg"
OUT_DIR = Path(__file__).parent / "public" / "icons"

try:
    import cairosvg
except ImportError:
    print(
        "cairosvg not installed. Install with:\n"
        "  pip install cairosvg\n\n"
        "Or manually create icon-192.png and icon-512.png in frontend/public/icons/"
    )
    sys.exit(1)

svg_data = SVG_PATH.read_bytes()

for size in SIZES:
    out = OUT_DIR / f"icon-{size}.png"
    cairosvg.svg2png(bytestring=svg_data, write_to=str(out), output_width=size, output_height=size)
    print(f"Generated {out} ({size}×{size})")

print("Done! PWA icons are ready.")
