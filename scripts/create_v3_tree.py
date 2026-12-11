#!/usr/bin/env python3
"""
Create v3.0 clean tree from manifest.
Copies only approved files from archive to new folder, applying modifications.

Usage: python create_v3_tree.py --archive <archive_path> --target <target_path> --manifest <manifest_path>
"""

import json
import shutil
import hashlib
import argparse
from pathlib import Path
import sys


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_file(src: Path, dst: Path, expected_sha: str = None, modifications: list = None):
    """Copy file with optional modifications."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    
    if modifications:
        content = src.read_text(encoding="utf-8")
        for mod in modifications:
            if "Change" in mod and "to" in mod:
                parts = mod.split("'")
                if len(parts) >= 4:
                    old = parts[1]
                    new = parts[3]
                    content = content.replace(old, new)
        dst.write_text(content, encoding="utf-8")
    else:
        shutil.copy2(src, dst)
    
    if expected_sha:
        actual = sha256_file(dst)
        if actual != expected_sha:
            print(f"  WARN Hash mismatch: {dst}")
            print(f"    Expected: {expected_sha}")
            print(f"    Actual:   {actual}")
            return False
    return True


def copy_directory(src_dir: Path, dst_dir: Path, file_list: list):
    """Copy specific files from src_dir to dst_dir."""
    copied = 0
    for fname in file_list:
        src = src_dir / fname
        dst = dst_dir / fname
        if src.exists():
            if copy_file(src, dst):
                copied += 1
        else:
            print(f"  WARN Missing: {src}")
    return copied


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True, help="Archive (source) folder")
    parser.add_argument("--target", required=True, help="Target (destination) folder")
    parser.add_argument("--manifest", required=True, help="Manifest JSON file")
    args = parser.parse_args()
    
    ARCHIVE_ROOT = Path(args.archive)
    TARGET_ROOT = Path(args.target)
    MANIFEST_PATH = Path(args.manifest)
    
    print(f"Creating v3.0 clean tree")
    print(f"  Archive: {ARCHIVE_ROOT}")
    print(f"  Target:  {TARGET_ROOT}")
    print(f"  Manifest: {MANIFEST_PATH}")
    
    # Verify target is empty
    if any(TARGET_ROOT.iterdir()):
        print(f"ERROR: Target folder not empty: {list(TARGET_ROOT.iterdir())}")
        return 1
    
    # Load manifest
    with open(MANIFEST_PATH) as f:
        manifest = json.load(f)
    
    # Copy root-level files
    print("\n=== Copying root files ===")
    for item in manifest.get("files", []):
        src = ARCHIVE_ROOT / item["source"]
        dst = TARGET_ROOT / item["dest"]
        mods = item.get("modifications")
        sha = item.get("sha256")
        
        if src.exists():
            if copy_file(src, dst, sha, mods):
                print(f"  OK {item['dest']}")
            else:
                print(f"  FAIL {item['dest']} (hash mismatch)")
        else:
            print(f"  WARN Missing source: {src}")
    
    # Copy directories
    print("\n=== Copying directories ===")
    for dir_name, dir_info in manifest.get("directories", {}).items():
        src_dir = ARCHIVE_ROOT / dir_info["source"]
        dst_dir = TARGET_ROOT / dir_info["dest"]
        files = dir_info.get("files", [])
        
        print(f"\n  {dir_name} -> {dir_info['dest']}")
        if src_dir.exists():
            copied = copy_directory(src_dir, dst_dir, files)
            print(f"    Copied {copied}/{len(files)} files")
        else:
            print(f"    WARN Source dir not found: {src_dir}")
    
    # Create empty directories for generated outputs (git-ignored)
    print("\n=== Creating generated output directories (empty) ===")
    for d in ["build", "dist", "release", "native/bin", "native/obj"]:
        (TARGET_ROOT / d).mkdir(parents=True, exist_ok=True)
        print(f"  Created: {d}/")
    
    # Create tools directory (empty for now - dev tools added later)
    (TARGET_ROOT / "tools").mkdir(exist_ok=True)
    
    # Write manifest to new tree for traceability
    manifest_dst = TARGET_ROOT / "manifest.v3.0.json"
    shutil.copy2(MANIFEST_PATH, manifest_dst)
    print(f"\n  Manifest copied to: {manifest_dst}")
    
    # Write 01_inventory_and_manifest.md to new tree
    doc_src = ARCHIVE_ROOT / "docs/release/clean_tree/01_inventory_and_manifest.md"
    doc_dst = TARGET_ROOT / "docs/release/clean_tree/01_inventory_and_manifest.md"
    if doc_src.exists():
        doc_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(doc_src, doc_dst)
        print(f"  Documentation copied to: {doc_dst}")
    
    print("\nOK Clean tree created successfully")
    return 0


if __name__ == "__main__":
    sys.exit(main())