#!/usr/bin/env python3
"""
Build script for DIALux IFC Bridge v3.0
Builds both the Tauri frontend and Python backend.
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
FRONTEND_DIR = Path(__file__).parent / "frontend" / "dialux-ifc-bridge"
SRC_DIR = Path(__file__).parent / "src"
DIST_DIR = Path(__file__).parent / "dist"
RELEASE_DIR = Path(__file__).parent / "release"

def run_cmd(cmd, cwd=None, check=True):
    """Run a command and return the result."""
    print(f"Running: {cmd}")
    result = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    if check and result.returncode != 0:
        print(f"Error: {result.stderr}")
        raise subprocess.CalledProcessError(result.returncode, cmd)
    return result

def clean():
    """Clean build directories."""
    print("Cleaning build directories...")
    for dir_path in [DIST_DIR, RELEASE_DIR]:
        if dir_path.exists():
            shutil.rmtree(dir_path)
    print("Clean complete.")

def build_frontend():
    """Build the Tauri frontend."""
    print("Building Tauri frontend...")
    
    # Install dependencies
    run_cmd("npm install", cwd=FRONTEND_DIR / "dialux-ifc-bridge")
    
    # Build frontend
    run_cmd("npm run build", cwd=FRONTEND_DIR / "dialux-ifc-bridge")
    
    # Build Tauri app
    run_cmd("cargo tauri build", cwd=FRONTEND_DIR / "dialux-ifc-bridge")

def build_python():
    """Build Python package."""
    print("Building Python package...")
    run_cmd("pip install -e .[build]", cwd=PROJECT_ROOT)
    run_cmd("pip install -r requirements-build.txt", cwd=PROJECT_ROOT)

def build_native():
    """Build native .NET host."""
    print("Building native .NET host...")
    native_dir = Path(__file__).parent / "native"
    if (native_dir / "DialuxIfcNativeHost.csproj").exists():
        run_cmd("dotnet publish -c Release -r win-x64 --self-contained true", cwd=native_dir)

def package():
    """Package the application."""
    print("Packaging application...")
    
    # Create release directory
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)
    
    # Copy Tauri build output
    tauri_dist = FRONTEND_DIR / "dialux-ifc-bridge" / "src-tauri" / "target" / "release" / "bundle"
    
    if sys.platform == "win32":
        # Windows - copy MSI and EXE
        for ext in [".msi", ".exe"]:
            for file in (FRONTEND_DIR / "dialux-ifc-bridge" / "src-tauri" / "target" / "release" / "bundle").rglob(f"*{ext}"):
                shutil.copy2(file, RELEASE_DIR / file.name)
    else:
        # Linux/macOS - copy AppImage or DMG
        for ext in [".AppImage", ".dmg", ".deb"]:
            for file in (FRONTEND_DIR / "dialux-ifc-bridge" / "src-tauri" / "target" / "release" / "bundle").rglob(f"*{ext}"):
                shutil.copy2(file, RELEASE_DIR / file.name)
    
    # Copy Python package
    # Build wheel
    subprocess.run([sys.executable, "-m", "pip", "wheel", ".", "-w", str(RELEASE_DIR)], 
                   cwd=PROJECT_ROOT, check=True)
    
    # Copy native binaries
    native_bin = Path(__file__).parent / "native" / "bin" / "Release" / "net8.0-windows" / "win-x64" / "publish"
    if native_bin.exists():
        native_dest = DIST_DIR / "native"
        native_dest.mkdir(parents=True, exist_ok=True)
        for file in native_bin.glob("*"):
            shutil.copy2(file, native_dest / file.name)

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Build DIALux IFC Bridge")
    parser.add_argument("--clean", action="store_true", help="Clean before building")
    parser.add_argument("--frontend-only", action="store_true", help="Build only frontend")
    parser.add_argument("--python-only", action="store_true", help="Build only Python package")
    parser.add_argument("--native-only", action="store_true", help="Build only native host")
    parser.add_argument("--package-only", action="store_true", help="Only package existing builds")
    args = parser.parse_args()
    
    if args.clean:
        clean()
    
    if not args.package_only:
        if args.frontend_only:
            build_frontend()
        elif args.python_only:
            build_python()
        elif args.native_only:
            build_native()
        else:
            build_python()
            build_frontend()
            build_native()
    
    package()
    print("Build complete!")

if __name__ == "__main__":
    main()