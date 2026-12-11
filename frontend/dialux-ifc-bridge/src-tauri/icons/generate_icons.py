#!/usr/bin/env python3
"""
Generate icon files from SVG source.
Requires: pip install cairosvg pillow
"""

import os
import sys
from pathlib import Path

try:
    import cairosvg
    from PIL import Image
except ImportError:
    print("Installing required packages...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "cairosvg", "pillow"])
    import cairosvg
    from PIL import Image

def generate_icons():
    svg_path = Path(__file__).parent / "icon.svg"
    icons_dir = Path(__file__).parent
    
    if not svg_path.exists():
        print(f"SVG not found at {svg_path}")
        return
    
    # Generate PNG sizes
    sizes = [16, 32, 48, 64, 128, 256, 512]
    
    for size in sizes:
        png_path = icons_dir / f"{size}x{size}.png"
        print(f"Generating {png_path}")
        cairosvg.svg2png(
            url=str(svg_path),
            write_to=str(png_path),
            output_width=size,
            output_height=size,
        )
    
    # Generate @2x versions
    for size in [16, 32, 48, 64, 128, 256]:
        png_path = icons_dir / f"{size}x{size}@2x.png"
        cairosvg.svg2png(
            url=str(svg_path),
            write_to=str(png_path),
            output_width=size * 2,
            output_height=size * 2,
        )
    
    # Generate ICO
    ico_path = icons_dir / "icon.ico"
    img = Image.open(icons_dir / "256x256.png")
    img.save(ico_path, format='ICO', sizes=[(16,16), (32,32), (48,48), (64,64), (128,128), (256,256)])
    
    # Generate ICNS for macOS (simplified - just copy PNG)
    iconset_dir = icons_dir / "icon.iconset"
    iconset_dir.mkdir(exist_ok=True)
    
    for size in [16, 32, 64, 128, 256, 512]:
        for scale in [1, 2]:
            if size * scale <= 1024:
                size_name = f"icon_{size}x{size}"
                if scale == 2:
                    size_name += "@2x"
                size_name += ".png"
                
                dest = iconset_dir / size_name
                cairosvg.svg2png(
                    url=str(Path(__file__).parent / "icon.svg"),
                    write_to=str(dest),
                    output_width=size * scale,
                    output_height=size * scale,
                )
    
    print("Icons generated successfully!")

if __name__ == "__main__":
    from pathlib import Path
    generate_icons()