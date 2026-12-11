#!/usr/bin/env python3
"""
CAD Evaluation Harness

Compares detected rooms against ground truth, reports metrics per drawing,
and estimates time-to-fix (manual edits needed).

Usage:
    python tools/cad_eval.py --drawings-dir data/cad_drawings --ground-truth-dir data/ground_truth --output report.json
    python tools/cad_eval.py --single data/cad_drawings/police_station.dxf --ground-truth data/ground_truth/police_station.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional
from unittest import mock

# Add src to path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shapely.geometry import Polygon, Point
from shapely.ops import unary_union

from src.dwg_importer import DwgRoomImporter
from src.native_exporter import DialuxNativeProjectExporter


@dataclass
class GroundTruthRoom:
    name: str
    polygon: Polygon
    storey: str = "Ground Floor"
    area_m2: float = 0.0


@dataclass
class GroundTruth:
    drawing_name: str
    exterior: Polygon
    rooms: list[GroundTruthRoom]
    storeys: dict[str, float] = field(default_factory=dict)  # storey_name -> elevation_m


@dataclass
class MatchResult:
    gt_room: Optional[GroundTruthRoom]
    detected_room: Optional[dict[str, Any]]
    iou: float
    area_error_pct: float
    status: str  # "matched" | "split" | "merged" | "missed" | "spurious"


@dataclass
class DrawingMetrics:
    drawing_name: str
    runtime_seconds: float
    room_recall: float
    room_precision: float
    mean_area_error_pct: float
    exterior_area_error_pct: float
    merged_count: int
    split_count: int
    missed_count: int
    spurious_count: int
    matched_count: int
    total_gt_rooms: int
    total_detected_rooms: int
    time_to_fix_estimate_minutes: float
    matches: list[MatchResult]


def load_ground_truth(gt_path: Path) -> GroundTruth:
    """Load ground truth from JSON file."""
    data = json.loads(gt_path.read_text(encoding="utf-8"))
    
    exterior = Polygon(data["exterior"])
    rooms = []
    for r in data.get("rooms", []):
        poly = Polygon(r["polygon"])
        rooms.append(GroundTruthRoom(
            name=r["name"],
            polygon=poly,
            storey=r.get("storey", "Ground Floor"),
            area_m2=poly.area,
        ))
    
    storeys = data.get("storeys", {"Ground Floor": 0.0})
    
    return GroundTruth(
        drawing_name=gt_path.stem,
        exterior=exterior,
        rooms=rooms,
        storeys=storeys,
    )


def run_detection(dxf_path: Path, source_unit: str = "metres", 
                  minimum_room_area_m2: float = 0.5,
                  room_height_m: float = 3.0,
                  workplane_m: float = 0.85,
                  test_mode: bool = True) -> tuple[list[dict], Polygon, dict]:
    """Run the current backend detection on a DXF file.
    
    If test_mode=True, mocks the native DIALux adapter to avoid requiring a DIALux installation.
    """
    importer = DwgRoomImporter(
        source_unit=source_unit,
        room_height_m=room_height_m,
        workplane_m=workplane_m,
        minimum_room_area_m2=minimum_room_area_m2,
    )
    
    if test_mode:
        # Mock the native exporter to avoid requiring DIALux installation
        with mock.patch.object(
            DialuxNativeProjectExporter,
            "probe_drawing_scale",
            return_value=1.0,
        ), mock.patch.object(
            DialuxNativeProjectExporter,
            "export_room_records",
            side_effect=_mock_export_room_records,
        ):
            with tempfile.TemporaryDirectory() as tmpdir:
                start = time.perf_counter()
                result = importer.export(str(dxf_path), tmpdir)
                runtime = time.perf_counter() - start
                
                # Re-run _extract_rooms to get the rooms data
                rooms, boundary, info = importer._extract_rooms(
                    str(dxf_path), progress_callback=None, cancel_event=None
                )
                
                # Convert boundary to shapely
                exterior = None
                if boundary:
                    exterior = unary_union(boundary)
                
                return rooms, exterior, info
    else:
        # Real mode (requires DIALux installation)
        with tempfile.TemporaryDirectory() as tmpdir:
            start = time.perf_counter()
            result = importer.export(str(dxf_path), tmpdir)
            runtime = time.perf_counter() - start
            
            rooms, boundary, info = importer._extract_rooms(
                str(dxf_path), progress_callback=None, cancel_event=None
            )
            
            exterior = None
            if boundary:
                exterior = unary_union(boundary)
            
            return rooms, exterior, info


def _mock_export_room_records(
    source_file: str,
    source_format: str,
    project_name: str,
    room_records: list[dict[str, Any]],
    output_evo_path: str,
    **_kwargs: Any,
) -> dict[str, str]:
    """Mock implementation of export_room_records for testing."""
    with open(output_evo_path, "wb") as project_file:
        project_file.write(b"test evo")
    audit_path = os.path.splitext(output_evo_path)[0] + "_room_audit.json"
    with open(audit_path, "w", encoding="utf-8") as audit_file:
        audit_file.write("{}")
    return {"room_audit_path": audit_path}


def match_rooms(gt_rooms: list[GroundTruthRoom], 
                detected_rooms: list[dict],
                iou_threshold: float = 0.5) -> list[MatchResult]:
    """Match ground truth rooms to detected rooms using IoU."""
    matches = []
    gt_used = set()
    det_used = set()
    
    # Build detected polygons
    det_polys = []
    for i, dr in enumerate(detected_rooms):
        contour = dr.get("contour_m", [])
        if len(contour) >= 3:
            det_polys.append((i, Polygon(contour)))
        else:
            det_polys.append((i, None))
    
    # Greedy matching by best IoU
    for gt_idx, gt_room in enumerate(gt_rooms):
        best_iou = 0.0
        best_det_idx = -1
        
        for det_idx, det_poly in det_polys:
            if det_idx in det_used or det_poly is None:
                continue
            if not gt_room.polygon.is_valid or not det_poly.is_valid:
                continue
            
            intersection = gt_room.polygon.intersection(det_poly).area
            union = gt_room.polygon.union(det_poly).area
            if union > 0:
                iou = intersection / union
                if iou > best_iou:
                    best_iou = iou
                    best_det_idx = det_idx
        
        if best_iou >= iou_threshold and best_det_idx >= 0:
            det_used.add(best_det_idx)
            gt_used.add(gt_idx)
            dr = detected_rooms[best_det_idx]
            det_poly = det_polys[best_det_idx][1]
            area_error = abs(det_poly.area - gt_room.polygon.area) / gt_room.polygon.area * 100
            
            # Check for split/merged
            status = "matched"
            # Check if multiple GT rooms match this detected room (merged)
            other_gt = sum(1 for gti, gr in enumerate(gt_rooms) 
                          if gti != gt_idx and gti not in gt_used 
                          and gr.polygon.intersection(det_poly).area / det_poly.area > 0.3)
            if other_gt > 0:
                status = "merged"
            # Check if this GT room matches multiple detected (split)
            other_det = sum(1 for di, dp in det_polys 
                           if di != best_det_idx and di not in det_used 
                           and dp is not None 
                           and gt_room.polygon.intersection(dp).area / gt_room.polygon.area > 0.3)
            if other_det > 0:
                status = "split"
            
            matches.append(MatchResult(
                gt_room=gt_room,
                detected_room=dr,
                iou=best_iou,
                area_error_pct=area_error,
                status=status,
            ))
        else:
            # Missed
            matches.append(MatchResult(
                gt_room=gt_room,
                detected_room=None,
                iou=0.0,
                area_error_pct=100.0,
                status="missed",
            ))
            gt_used.add(gt_idx)
    
    # Spurious (detected but not matched)
    for det_idx, dr in enumerate(detected_rooms):
        if det_idx not in det_used:
            matches.append(MatchResult(
                gt_room=None,
                detected_room=dr,
                iou=0.0,
                area_error_pct=0.0,
                status="spurious",
            ))
    
    return matches


def compute_metrics(matches: list[MatchResult], 
                    gt_exterior: Polygon,
                    detected_exterior: Optional[Polygon]) -> DrawingMetrics:
    """Compute aggregate metrics from matches."""
    matched = [m for m in matches if m.status == "matched"]
    split = [m for m in matches if m.status == "split"]
    merged = [m for m in matches if m.status == "merged"]
    missed = [m for m in matches if m.status == "missed"]
    spurious = [m for m in matches if m.status == "spurious"]
    
    total_gt = len([m for m in matches if m.gt_room is not None])
    total_det = len([m for m in matches if m.detected_room is not None])
    
    recall = len(matched) / total_gt if total_gt > 0 else 0.0
    precision = len(matched) / total_det if total_det > 0 else 0.0
    
    area_errors = [m.area_error_pct for m in matched if m.area_error_pct > 0]
    mean_area_error = sum(area_errors) / len(area_errors) if area_errors else 0.0
    
    ext_error = 0.0
    if gt_exterior and detected_exterior and gt_exterior.area > 0:
        ext_error = abs(gt_exterior.area - detected_exterior.area) / gt_exterior.area * 100
    
    # Time-to-fix estimate: 2 min per missed/split/merged, 1 min per spurious, 0.5 per matched (review)
    fix_time = (len(missed) + len(split) + len(merged)) * 2.0 + \
               len(spurious) * 1.0 + \
               len(matched) * 0.5
    
    return DrawingMetrics(
        drawing_name="",  # Filled by caller
        runtime_seconds=0.0,  # Filled by caller
        room_recall=recall,
        room_precision=precision,
        mean_area_error_pct=mean_area_error,
        exterior_area_error_pct=ext_error,
        merged_count=len(merged),
        split_count=len(split),
        missed_count=len(missed),
        spurious_count=len(spurious),
        matched_count=len(matched),
        total_gt_rooms=total_gt,
        total_detected_rooms=total_det,
        time_to_fix_estimate_minutes=fix_time,
        matches=matches,
    )


def evaluate_drawing(dxf_path: Path, gt_path: Path, 
                     source_unit: str = "metres",
                     minimum_room_area_m2: float = 0.5) -> DrawingMetrics:
    """Evaluate a single drawing against its ground truth."""
    print(f"Evaluating {dxf_path.name}...")
    
    gt = load_ground_truth(gt_path)
    
    start = time.perf_counter()
    detected_rooms, detected_exterior, info = run_detection(
        dxf_path, source_unit, minimum_room_area_m2
    )
    runtime = time.perf_counter() - start
    
    matches = match_rooms(gt.rooms, detected_rooms)
    metrics = compute_metrics(matches, gt.exterior, detected_exterior)
    metrics.drawing_name = dxf_path.stem
    metrics.runtime_seconds = runtime
    
    return metrics


def print_metrics(metrics: DrawingMetrics) -> None:
    """Pretty-print metrics for a drawing."""
    print(f"\n{'='*60}")
    print(f"Drawing: {metrics.drawing_name}")
    print(f"{'='*60}")
    print(f"Runtime:           {metrics.runtime_seconds:.2f} s")
    print(f"Ground truth rooms: {metrics.total_gt_rooms}")
    print(f"Detected rooms:     {metrics.total_detected_rooms}")
    print(f"Recall:             {metrics.room_recall:.1%}")
    print(f"Precision:          {metrics.room_precision:.1%}")
    print(f"Mean area error:    {metrics.mean_area_error_pct:.1f}%")
    print(f"Exterior area err:  {metrics.exterior_area_error_pct:.1f}%")
    print(f"Matched:            {metrics.matched_count}")
    print(f"Split:              {metrics.split_count}")
    print(f"Merged:             {metrics.merged_count}")
    print(f"Missed:             {metrics.missed_count}")
    print(f"Spurious:           {metrics.spurious_count}")
    print(f"Time-to-fix est.:   {metrics.time_to_fix_estimate_minutes:.1f} min")
    
    print("\nMatch details:")
    for m in metrics.matches:
        if m.status == "matched":
            gt_name = m.gt_room.name if m.gt_room else "?"
            det_name = m.detected_room.get("name", "?") if m.detected_room else "?"
            print(f"  [OK] {gt_name} <-> {det_name} (IoU={m.iou:.2f}, area err={m.area_error_pct:.1f}%)")
        elif m.status == "missed":
            print(f"  [MISS] {m.gt_room.name if m.gt_room else '?'}")
        elif m.status == "spurious":
            print(f"  [SPUR] {m.detected_room.get('name', '?') if m.detected_room else '?'}")
        elif m.status == "split":
            print(f"  [SPLIT] {m.gt_room.name if m.gt_room else '?'}")
        elif m.status == "merged":
            print(f"  [MERGE] {m.gt_room.name if m.gt_room else '?'}")


def main():
    parser = argparse.ArgumentParser(description="CAD Detection Evaluation Harness")
    parser.add_argument("--drawings-dir", type=Path, help="Directory with DXF/DWG files")
    parser.add_argument("--ground-truth-dir", type=Path, help="Directory with ground truth JSON")
    parser.add_argument("--single", type=Path, help="Single DXF file to evaluate")
    parser.add_argument("--gt", type=Path, help="Ground truth for single file")
    parser.add_argument("--output", type=Path, help="Output JSON report")
    parser.add_argument("--source-unit", default="metres", 
                        choices=["metres", "millimetres", "centimetres", "feet", "inches"])
    parser.add_argument("--min-area", type=float, default=0.5, help="Minimum room area m²")
    args = parser.parse_args()
    
    if args.single:
        if not args.gt:
            parser.error("--gt required with --single")
        metrics = evaluate_drawing(args.single, args.gt, args.source_unit, args.min_area)
        print_metrics(metrics)
        if args.output:
            args.output.write_text(json.dumps({
                "drawing_name": metrics.drawing_name,
                "runtime_seconds": metrics.runtime_seconds,
                "room_recall": metrics.room_recall,
                "room_precision": metrics.room_precision,
                "mean_area_error_pct": metrics.mean_area_error_pct,
                "exterior_area_error_pct": metrics.exterior_area_error_pct,
                "merged_count": metrics.merged_count,
                "split_count": metrics.split_count,
                "missed_count": metrics.missed_count,
                "spurious_count": metrics.spurious_count,
                "matched_count": metrics.matched_count,
                "total_gt_rooms": metrics.total_gt_rooms,
                "total_detected_rooms": metrics.total_detected_rooms,
                "time_to_fix_estimate_minutes": metrics.time_to_fix_estimate_minutes,
            }, indent=2))
        return
    
    if not args.drawings_dir or not args.ground_truth_dir:
        parser.error("Either --single/--gt or --drawings-dir/--ground-truth-dir required")
    
    drawings_dir = args.drawings_dir
    gt_dir = args.ground_truth_dir
    
    all_metrics = []
    for dxf_file in sorted(drawings_dir.glob("*.dxf")):
        gt_file = gt_dir / f"{dxf_file.stem}.json"
        if not gt_file.exists():
            gt_file = gt_dir / f"{dxf_file.stem}_ground_truth.json"
        if not gt_file.exists():
            print(f"Skipping {dxf_file.name}: no ground truth found")
            continue
        
        try:
            metrics = evaluate_drawing(dxf_file, gt_file, args.source_unit, args.min_area)
            all_metrics.append(metrics)
            print_metrics(metrics)
        except Exception as e:
            print(f"ERROR evaluating {dxf_file.name}: {e}")
    
    if all_metrics:
        print(f"\n{'='*60}")
        print("SUMMARY")
        print(f"{'='*60}")
        avg_recall = sum(m.room_recall for m in all_metrics) / len(all_metrics)
        avg_precision = sum(m.room_precision for m in all_metrics) / len(all_metrics)
        avg_area_err = sum(m.mean_area_error_pct for m in all_metrics) / len(all_metrics)
        avg_ext_err = sum(m.exterior_area_error_pct for m in all_metrics) / len(all_metrics)
        total_fix = sum(m.time_to_fix_estimate_minutes for m in all_metrics)
        
        print(f"Drawings evaluated: {len(all_metrics)}")
        print(f"Avg recall:         {avg_recall:.1%}")
        print(f"Avg precision:      {avg_precision:.1%}")
        print(f"Avg area error:     {avg_area_err:.1f}%")
        print(f"Avg exterior error: {avg_ext_err:.1f}%")
        print(f"Total fix time est: {total_fix:.1f} min")
        
        if args.output:
            report = {
                "summary": {
                    "drawings_evaluated": len(all_metrics),
                    "avg_recall": avg_recall,
                    "avg_precision": avg_precision,
                    "avg_area_error_pct": avg_area_err,
                    "avg_exterior_area_error_pct": avg_ext_err,
                    "total_time_to_fix_minutes": total_fix,
                },
                "per_drawing": [
                    {
                        "drawing_name": m.drawing_name,
                        "runtime_seconds": m.runtime_seconds,
                        "room_recall": m.room_recall,
                        "room_precision": m.room_precision,
                        "mean_area_error_pct": m.mean_area_error_pct,
                        "exterior_area_error_pct": m.exterior_area_error_pct,
                        "merged_count": m.merged_count,
                        "split_count": m.split_count,
                        "missed_count": m.missed_count,
                        "spurious_count": m.spurious_count,
                        "matched_count": m.matched_count,
                        "total_gt_rooms": m.total_gt_rooms,
                        "total_detected_rooms": m.total_detected_rooms,
                        "time_to_fix_estimate_minutes": m.time_to_fix_estimate_minutes,
                    }
                    for m in all_metrics
                ],
            }
            args.output.write_text(json.dumps(report, indent=2))
            print(f"\nReport written to {args.output}")


if __name__ == "__main__":
    main()