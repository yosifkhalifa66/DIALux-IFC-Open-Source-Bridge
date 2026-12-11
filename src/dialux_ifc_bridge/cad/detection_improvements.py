"""Detection improvements for Phase C3 - wall pairing, gap closing, hatch boundaries, etc."""

from __future__ import annotations

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Tuple, Optional, Set, Dict, Any
from collections import defaultdict

from shapely.geometry import LineString, Polygon, Point, MultiLineString
from shapely.ops import unary_union, polygonize, split
from shapely.affinity import translate

import ezdxf
from ezdxf.path import make_path


@dataclass
class DetectionConfig:
    """Configuration for detection improvements."""
    # Gap closing
    gap_close_enabled: bool = True
    gap_close_tolerance_m: float = 0.05  # 50mm

    # Wall pairing
    wall_pair_enabled: bool = True
    wall_pair_tolerance_m: float = 0.3  # 300mm max wall thickness

    # Hatch boundaries
    use_hatch_boundaries: bool = False

    # Room labels
    extract_room_labels: bool = False

    # Geometry
    snap_grid_m: float = 0.001
    min_room_area_m2: float = 0.5
    min_room_width_m: float = 0.5


class WallPairer:
    """Pair parallel wall lines into thick polygons."""

    def __init__(self, config: DetectionConfig):
        self.config = config

    def pair_walls(self, segments: List[LineString]) -> List[Polygon]:
        """Pair parallel wall segments into thick wall polygons."""
        if not self.config.wall_pair_enabled:
            return []

        paired_polygons = []
        used = set()

        for i, seg1 in enumerate(segments):
            if i in used:
                continue

            # Find parallel segments within tolerance
            parallel_segments = [seg1]
            for j, seg2 in enumerate(segments):
                if i == j or j in used:
                    continue
                if self._are_parallel(seg1, seg2) and self._distance_between(seg1, seg2) < self.config.wall_pair_tolerance_m:
                    parallel_segments.append(seg2)
                    used.add(j)

            if len(parallel_segments) >= 2:
                # Create thick wall polygon from parallel segments
                wall_poly = self._create_wall_polygon(parallel_segments)
                if wall_poly and wall_poly.area > 0.01:
                    paired_polygons.append(wall_poly)
                    used.update(range(len(parallel_segments)))

        return paired_polygons

    def _are_parallel(self, seg1: LineString, seg2: LineString, angle_tol: float = 5.0) -> bool:
        """Check if two segments are parallel within angle tolerance (degrees)."""
        angle1 = self._segment_angle(seg1)
        angle2 = self._segment_angle(seg2)
        diff = abs(angle1 - angle2) % 180
        return min(diff, 180 - diff) < angle_tol

    def _segment_angle(self, seg: LineString) -> float:
        coords = list(seg.coords)
        if len(coords) < 2:
            return 0.0
        dx = coords[-1][0] - coords[0][0]
        dy = coords[-1][1] - coords[0][1]
        return math.degrees(math.atan2(dy, dx))

    def _distance_between(self, seg1: LineString, seg2: LineString) -> float:
        """Calculate minimum distance between two segments."""
        return seg1.distance(seg2)

    def _create_wall_polygon(self, segments: List[LineString]) -> Optional[Polygon]:
        """Create a thick wall polygon from parallel segments."""
        try:
            # Buffer each segment to create thick walls
            buffered = []
            for seg in segments:
                buffered.append(seg.buffer(self.config.wall_pair_tolerance_m / 2, cap_style=2))

            # Union all buffers
            union = unary_union(buffered)
            if union.geom_type == "Polygon":
                return union
            elif union.geom_type == "MultiPolygon":
                return max(union.geoms, key=lambda p: p.area)
        except Exception:
            pass
        return None


class GapCloser:
    """Close small gaps between line endpoints."""

    def __init__(self, config: DetectionConfig):
        self.config = config

    def close_gaps(self, segments: List[LineString]) -> List[LineString]:
        """Close small gaps by extending endpoints to meet."""
        if not self.config.gap_close_enabled:
            return segments

        # Build endpoint index
        from collections import defaultdict
        endpoints = defaultdict(list)

        for i, seg in enumerate(segments):
            coords = list(seg.coords)
            if len(coords) >= 2:
                endpoints[self._round_point(coords[0])].append((i, 0))
                endpoints[self._round_point(coords[-1])].append((i, -1))

        # Find endpoints within tolerance and connect them
        closed_segments = list(segments)

        for point, occurrences in endpoints.items():
            if len(occurrences) >= 2:
                # Multiple segments meet here - already connected
                continue

            # Find nearby endpoints
            x, y = point
            for dx in [-self.config.gap_close_tolerance_m, 0, self.config.gap_close_tolerance_m]:
                for dy in [-self.config.gap_close_tolerance_m, 0, self.config.gap_close_tolerance_m]:
                    nearby = (x + dx, y + dy)
                    if nearby in endpoints and nearby != point:
                        # Connect these endpoints
                        self._connect_endpoints(closed_segments, occurrences[0], endpoints[nearby][0])

        return closed_segments

    def _round_point(self, point: Tuple[float, float]) -> Tuple[float, float]:
        """Round point to grid."""
        grid = self.config.snap_grid_m
        return (
            round(point[0] / grid) * grid,
            round(point[1] / grid) * grid,
        )

    def _connect_endpoints(self, segments: List[LineString], occ1: Tuple[int, int], occ2: Tuple[int, int]) -> None:
        """Extend two segments to meet at their midpoint."""
        idx1, end1 = occ1
        idx2, end2 = occ2

        if idx1 >= len(segments) or idx2 >= len(segments):
            return

        seg1 = segments[idx1]
        seg2 = segments[idx2]

        coords1 = list(seg1.coords)
        coords2 = list(seg2.coords)

        pt1 = coords1[0] if end1 == 0 else coords1[-1]
        pt2 = coords2[0] if end2 == 0 else coords2[-1]

        # Midpoint
        mid_x = (pt1[0] + pt2[0]) / 2
        mid_y = (pt1[1] + pt2[1]) / 2

        # Extend both segments to midpoint
        if end1 == 0:
            coords1[0] = (mid_x, mid_y)
        else:
            coords1[-1] = (mid_x, mid_y)

        if end2 == 0:
            coords2[0] = (mid_x, mid_y)
        else:
            coords2[-1] = (mid_x, mid_y)

        segments[idx1] = LineString(coords1)
        segments[idx2] = LineString(coords2)


class HatchBoundaryExtractor:
    """Extract room boundaries from hatch entities."""

    def __init__(self, config: DetectionConfig):
        self.config = config

    def extract_boundaries(self, document: ezdxf.document.Drawing) -> List[Polygon]:
        """Extract room boundaries from hatch entities."""
        if not self.config.use_hatch_boundaries:
            return []

        boundaries = []

        for hatch in document.modelspace().query("HATCH"):
            # Get hatch boundary paths
            try:
                for path in hatch.paths:
                    if path.path_type_flags == 1:  # External boundary
                        coords = []
                        for edge in path.edges:
                            if hasattr(edge, 'start') and hasattr(edge, 'end'):
                                coords.append((float(edge.start[0]), float(edge.start[1])))
                                coords.append((float(edge.end[0]), float(edge.end[1])))
                            elif hasattr(edge, 'center'):
                                # Circular edge - approximate with points
                                center = edge.center
                                radius = edge.radius
                                for i in range(16):
                                    angle = i * 2 * math.pi / 16
                                    coords.append((
                                        center[0] + radius * math.cos(angle),
                                        center[1] + radius * math.sin(angle)
                                    ))

                        if len(coords) >= 3:
                            # Remove duplicate consecutive points
                            unique_coords = []
                            for c in coords:
                                if not unique_coords or unique_coords[-1] != c:
                                    unique_coords.append(c)
                            if unique_coords[0] != unique_coords[-1]:
                                unique_coords.append(unique_coords[0])

                            poly = Polygon(unique_coords)
                            if poly.is_valid and poly.area >= self.config.min_room_area_m2:
                                boundaries.append(poly)
            except Exception:
                continue

        return boundaries


class RoomLabelExtractor:
    """Extract room names/numbers from text and block attributes."""

    def __init__(self, config: DetectionConfig):
        self.config = config

    def extract_labels(self, document: ezdxf.document.Drawing, rooms: List[Dict]) -> Dict[str, str]:
        """Extract room labels and assign to nearest rooms."""
        if not self.config.extract_room_labels:
            return {}

        labels = {}

        # Extract TEXT and MTEXT
        for text_entity in document.modelspace().query("TEXT MTEXT"):
            try:
                pos = text_entity.dxf.insert
                text = text_entity.plain_text() if hasattr(text_entity, 'plain_text') else text_entity.dxf.text
                text = text.strip()

                if text and len(text) < 50:  # Reasonable room name length
                    # Find nearest room
                    pt = Point(pos.x, pos.y)
                    nearest_room = None
                    min_dist = float('inf')

                    for room in self.rooms:
                        from shapely.geometry import Polygon
                        poly = Polygon(room["contour"])
                        dist = poly.distance(pt)
                        if dist < min_dist:
                            min_dist = dist
                            nearest_room = room

                    if nearest_room and min_dist < 5.0:  # Within 5m
                        labels[nearest_room["name"]] = text
            except Exception:
                continue

        # Extract block attributes
        for block_ref in document.modelspace().query("INSERT"):
            try:
                for attrib in block_ref.attribs:
                    text = attrib.dxf.text.strip()
                    if text and len(text) < 50:
                        pos = attrib.dxf.insert
                        pt = Point(pos.x, pos.y)

                        nearest_room = None
                        min_dist = float('inf')
                        for room in self.rooms:
                            from shapely.geometry import Polygon
                            poly = Polygon(room["contour"])
                            dist = poly.distance(pt)
                            if dist < min_dist:
                                min_dist = dist
                                nearest_room = room

                        if nearest_room and min_dist < 5.0:
                            labels[nearest_room["name"]] = text
            except Exception:
                continue

        return labels

    @property
    def rooms(self) -> List[Dict]:
        # This would be set externally
        return getattr(self, '_rooms', [])

    @rooms.setter
    def rooms(self, value: List[Dict]) -> None:
        self._rooms = value


class ImprovedDetector:
    """Main detector combining all improvements."""

    def __init__(self, config: DetectionConfig):
        self.config = config
        self.wall_pairer = WallPairer(config)
        self.gap_closer = GapCloser(config)
        self.hatch_extractor = HatchBoundaryExtractor(config)
        self.label_extractor = RoomLabelExtractor(config)

    def detect_rooms(self, document: ezdxf.document.Drawing,
                     geometry_scale: float = 1.0) -> List[Dict[str, Any]]:
        """Run improved room detection on a DXF document."""

        # 1. Extract line segments
        segments = self._extract_segments(document)

        # 2. Close gaps
        segments = self.gap_closer.close_gaps(segments)

        # 3. Pair walls
        wall_polygons = self.wall_pairer.pair_walls(segments)

        # 4. Extract hatch boundaries
        hatch_boundaries = self.hatch_extractor.extract_boundaries(document)

        # 5. Combine all linework
        all_segments = list(segments)
        for poly in wall_polygons:
            coords = list(poly.exterior.coords)
            for i in range(len(coords) - 1):
                all_segments.append(LineString([coords[i], coords[i+1]]))

        for poly in hatch_boundaries:
            coords = list(poly.exterior.coords)
            for i in range(len(coords) - 1):
                all_segments.append(LineString([coords[i], coords[i+1]]))

        # 6. Snap to grid
        snapped = [LineString([(round(p[0]/self.config.snap_grid_m)*self.config.snap_grid_m,
                                 round(p[1]/self.config.snap_grid_m)*self.config.snap_grid_m)
                                for p in seg.coords])
                   for seg in all_segments]

        # 7. Node and polygonize
        noded = unary_union(snapped)
        polygons = list(polygonize(noded))

        # 8. Filter candidates
        candidates = []
        for poly in polygons:
            if self._is_room_candidate(poly):
                candidates.append(poly)

        # 9. Find exterior
        all_geometry = unary_union([p for p in polygons])
        exterior = self._find_exterior(all_geometry)

        # 10. Build room records
        rooms = []
        for i, poly in enumerate(candidates):
            contour = list(poly.exterior.coords)[:-1]
            rooms.append({
                "name": f"Room {i+1:03d}",
                "contour": contour,
                "area": poly.area,
                "height": 3.0,
                "confidence": "estimated",
                "status": "estimated",
            })

        return rooms

    def _extract_segments(self, document: ezdxf.document.Drawing) -> List[LineString]:
        """Extract line segments from architectural layers."""
        segments = []

        for entity in document.modelspace():
            if entity.dxftype() not in {"LINE", "LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE", "ELLIPSE", "SPLINE"}:
                continue

            # Check if architectural layer
            layer = entity.dxf.layer.lower()
            if not any(hint in layer for hint in ("wall", "arch", "floor", "plan", "room", "space", "partition")):
                continue

            try:
                path = make_path(entity)
                points = [(float(v.x), float(v.y)) for v in path.flattening(0.01, segments=12)]

                for i in range(len(points) - 1):
                    seg = LineString([points[i], points[i+1]])
                    if seg.length >= 0.15:
                        segments.append(seg)
            except Exception:
                continue

        return segments

    def _is_room_candidate(self, poly: Polygon) -> bool:
        if not poly.is_valid or poly.interiors:
            return False
        area = poly.area
        if not self.config.min_room_area_m2 <= area <= 250.0:
            return False
        if len(poly.exterior.coords) > 1024:
            return False
        rectangle = poly.minimum_rotated_rectangle
        edges = [
            math.dist(rectangle.exterior.coords[i], rectangle.exterior.coords[i+1])
            for i in range(4)
        ]
        return bool(edges) and min(edges) >= self.config.min_room_width_m

    def _find_exterior(self, geometry) -> Optional[Polygon]:
        """Find building exterior using concave hull."""
        try:
            from shapely import concave_hull
            exterior = concave_hull(geometry, ratio=0.1, allow_holes=False)
            if exterior.geom_type == "Polygon":
                return exterior
            elif exterior.geom_type == "MultiPolygon":
                return max(exterior.geoms, key=lambda p: p.area)
        except Exception:
            pass
        return None


# Convenience function
def run_improved_detection(dxf_path: str, config: Optional[DetectionConfig] = None) -> List[Dict[str, Any]]:
    """Run improved detection on a DXF file."""
    if config is None:
        config = DetectionConfig()

    document = ezdxf.readfile(dxf_path)
    detector = ImprovedDetector(config)
    return detector.detect_rooms(document)