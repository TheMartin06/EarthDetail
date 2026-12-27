"""Lightweight local vector map viewer for GeoJSON and saved OSM snapshots.

This first map milestone is deliberately read-only: it visualises local data and does
not edit OSM or imply that a background map/orthophoto has been downloaded.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from earthdetail.i18n import tr
from typing import Any

from PySide6.QtCore import Qt, QPointF, QRectF, QThread, Signal, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QPolygonF, QImage, QPixmap, QPainterPath
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QGraphicsScene, QGraphicsView, QHBoxLayout,
    QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget, QInputDialog,
    QListWidget, QListWidgetItem, QSlider, QSplitter, QDialog, QTableWidget, QTableWidgetItem, QLineEdit,
)


class GeoMapView(QGraphicsView):
    wms_refresh_requested = Signal(str, object, int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setBackgroundBrush(QBrush(QColor("#20272d")))
        self.setMinimumHeight(420)
        self._extent = None
        self._background_image: QImage | None = None
        self._background_bbox: tuple[float, float, float, float] | None = None
        self._background_attribution = ""
        self._wms_layer: str | None = None
        self._wms_base_size = (1600, 1000)
        self._wms_reference_scale: float | None = None
        self._has_fitted_view = False
        self._wms_refresh_timer = QTimer(self)
        self._wms_refresh_timer.setSingleShot(True)
        self._wms_refresh_timer.setInterval(500)
        self._wms_refresh_timer.timeout.connect(self._request_wms_refresh)
        self._layers: dict[str, list[tuple[str, list[tuple[float, float]]]]] = {}
        self._visibility: dict[str, bool] = {}
        self._styles: dict[str, str] = {}
        self._opacities: dict[str, float] = {}
        self._orders: dict[str, int] = {}

    def wheelEvent(self, event):
        factor = 1.22 if event.angleDelta().y() > 0 else 1 / 1.22
        self.scale(factor, factor)
        if self._wms_layer:
            self._wms_refresh_timer.start()

    def _request_wms_refresh(self):
        if not self._wms_layer or self._background_bbox is None or not self._wms_reference_scale:
            return
        zoom_factor = self.transform().m11() / self._wms_reference_scale
        if zoom_factor < 1.15:
            return
        try:
            from earthdetail.wms import wms_dimensions_for_zoom
            width, height = wms_dimensions_for_zoom(*self._wms_base_size, zoom_factor)
        except ValueError:
            return
        if self._background_image is not None and (
            width <= self._background_image.width() and height <= self._background_image.height()
        ):
            return
        self.wms_refresh_requested.emit(self._wms_layer, self._background_bbox, width, height)

    def set_layer(self, name: str, features: list[tuple[str, list[tuple[float, float]]]], color: str | None = None, opacity: float = 1.0, order: int = 0):
        self._layers[name] = features
        self._visibility.setdefault(name, True)
        if color:
            self._styles[name] = color
        self._opacities[name] = max(0.0, min(1.0, float(opacity)))
        self._orders[name] = max(0, int(order))
        self.redraw()

    def remove_layer(self, name: str):
        self._layers.pop(name, None)
        self._visibility.pop(name, None)
        self._styles.pop(name, None)
        self._opacities.pop(name, None)
        self._orders.pop(name, None)
        self.redraw()

    def set_visibility(self, name: str, visible: bool):
        self._visibility[name] = visible
        self.redraw()

    def set_background_image(
        self, image_bytes: bytes, bbox: tuple[float, float, float, float],
        attribution: str = "", layer: str | None = None,
    ) -> None:
        """Set a georeferenced north-up background image in WGS84."""
        image = QImage.fromData(image_bytes)
        if image.isNull():
            raise ValueError("Background data is not a supported image.")
        west, south, east, north = bbox
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
            raise ValueError("Background extent must be a valid WGS84 bbox.")
        self._background_image = image
        self._background_bbox = tuple(float(value) for value in bbox)
        self._background_attribution = attribution.strip()
        if layer:
            if self._wms_layer != layer:
                self._wms_base_size = (image.width(), image.height())
                self._wms_reference_scale = None
                self._has_fitted_view = False
            self._wms_layer = layer
        self.redraw()
        if layer and self._wms_reference_scale is None:
            self._wms_reference_scale = self.transform().m11()

    def clear_background_image(self) -> None:
        self._background_image = None
        self._background_bbox = None
        self._background_attribution = ""
        self._wms_layer = None
        self._wms_reference_scale = None
        self._wms_refresh_timer.stop()
        self.redraw()

    def clear_vector_layers(self):
        self._layers.clear()
        self._visibility.clear()
        self._styles.clear()
        self._opacities.clear()
        self._orders.clear()
        self._extent = None
        self.redraw()

    def clear_layers(self):
        self.clear_vector_layers()
        self._background_image = None
        self._background_bbox = None
        self._background_attribution = ""
        self._wms_layer = None
        self._wms_reference_scale = None
        self._wms_refresh_timer.stop()
        self._has_fitted_view = False
        self.resetTransform()
        self.redraw()

    def fit_data(self):
        if self.scene().items():
            self.fitInView(self.scene().itemsBoundingRect(), Qt.AspectRatioMode.KeepAspectRatio)
            self._has_fitted_view = True
            if self._wms_layer:
                self._wms_reference_scale = self.transform().m11()

    def redraw(self):
        self.scene().clear()
        all_points = [p for features in self._layers.values()
                      for _, coords in features for p in coords]
        if self._background_bbox is not None:
            west, south, east, north = self._background_bbox
            all_points.extend([(west, south), (east, north)])
        if not all_points:
            self.scene().setSceneRect(0, 0, 900, 520)
            self.scene().addText("Open a GeoJSON file or saved OSM snapshot to view local features.")
            return
        min_lat = min(p[1] for p in all_points); max_lat = max(p[1] for p in all_points)
        reference_latitude = (min_lat + max_lat) / 2.0
        longitude_scale = _longitude_scale(reference_latitude)
        projected_points = [
            (lon * longitude_scale, lat) for lon, lat in all_points
        ]
        min_x = min(point[0] for point in projected_points)
        max_x = max(point[0] for point in projected_points)
        min_y = min(point[1] for point in projected_points)
        max_y = max(point[1] for point in projected_points)
        if max_x - min_x < 1e-8: max_x += 0.001
        if max_y - min_y < 1e-8: max_y += 0.001
        width, height = 1000.0, 650.0
        margin = 30.0
        sx = (width - 2 * margin) / (max_x - min_x)
        sy = (height - 2 * margin) / (max_y - min_y)
        scale = min(sx, sy)
        used_w = (max_x - min_x) * scale
        used_h = (max_y - min_y) * scale
        ox = (width - used_w) / 2
        oy = (height - used_h) / 2

        def project(point):
            lon, lat = point
            x = lon * longitude_scale
            return QPointF(ox + (x - min_x) * scale,
                           height - oy - (lat - min_y) * scale)

        palette = {
            "buildings": ("#f0a35e", 1.5, False),
            "roads": ("#e6e0d4", 2.0, False),
            "water": ("#55a9d6", 2.0, False),
            "other": ("#a9c77d", 1.4, False),
            "source_a": ("#f0a35e", 2.2, False),
            "source_b": ("#55a9d6", 2.2, False),
            "selected_feature": ("#ffe066", 4.0, False),
        }
        default_colors = ["#f0a35e", "#55a9d6", "#a9c77d", "#d78ac7", "#e6d36a", "#8db7e8"]
        if self._background_image is not None and self._background_bbox is not None:
            west, south, east, north = self._background_bbox
            top_left = project((west, north))
            bottom_right = project((east, south))
            # Keep the source raster at its native pixel resolution. Scaling it
            # into the fixed 1000x650 scene here permanently discarded detail:
            # later view zooms only enlarged that already-downsampled pixmap.
            pixmap = QPixmap.fromImage(self._background_image)
            display_width = max(1e-12, bottom_right.x() - top_left.x())
            display_height = max(1e-12, bottom_right.y() - top_left.y())
            scale_x, scale_y = _background_image_scale(
                pixmap.width(), pixmap.height(), display_width, display_height
            )
            background_item = self.scene().addPixmap(pixmap)
            from PySide6.QtGui import QTransform
            background_item.setTransform(QTransform.fromScale(scale_x, scale_y))
            background_item.setPos(top_left)
            background_item.setZValue(-1000)
        ordered_layers = sorted(self._layers.items(), key=lambda item: (self._orders.get(item[0], 0), item[0]))
        for layer, features in ordered_layers:
            if not self._visibility.get(layer, True):
                continue
            if layer in palette:
                color, pen_width, fill = palette[layer]
            else:
                color, pen_width, fill = (self._styles.get(layer, default_colors[sum(map(ord, layer)) % len(default_colors)]), 1.8, False)
            # Aggregate a complete layer into one scene item instead of creating
            # one graphics item per feature. This substantially reduces Qt scene
            # overhead for dense building and road datasets.
            aggregate = QPainterPath()
            for geometry, coords in features:
                if not coords:
                    continue
                points = [project(p) for p in coords]
                if geometry == "Point":
                    point = points[0]
                    aggregate.addEllipse(QRectF(point.x() - 3, point.y() - 3, 6, 6))
                else:
                    aggregate.addPath(_path_for(points, geometry))
            pen = QPen(QColor(color), pen_width)
            pen.setCosmetic(True)
            brush = QBrush(Qt.BrushStyle.NoBrush)
            if fill:
                fill_color = QColor(color)
                fill_color.setAlpha(85)
                brush = QBrush(fill_color)
            item = self.scene().addPath(aggregate, pen, brush)
            item.setOpacity(self._opacities.get(layer, 1.0))
            item.setZValue(float(-self._orders.get(layer, 0)))
        self.scene().setSceneRect(0, 0, width, height)
        if not self._has_fitted_view:
            self.fitInView(self.scene().sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
            self._has_fitted_view = True
            if self._wms_layer:
                self._wms_reference_scale = self.transform().m11()



def _background_image_scale(
    image_width: int, image_height: int, display_width: float, display_height: float,
) -> tuple[float, float]:
    """Map native raster pixels to scene units without resampling the source image."""
    values = (image_width, image_height, display_width, display_height)
    if (image_width <= 0 or image_height <= 0
            or not all(math.isfinite(value) and value > 0 for value in values)):
        raise ValueError("Background image and display dimensions must be finite and positive.")
    return display_width / image_width, display_height / image_height


def _longitude_scale(latitude: float) -> float:
    """Approximate local east-west metric scale for a compact WGS84 map extent."""
    if not isinstance(latitude, (int, float)) or isinstance(latitude, bool) or not math.isfinite(latitude) or not -90 <= latitude <= 90:
        raise ValueError("Reference latitude must be a finite WGS84 latitude.")
    return max(1e-12, math.cos(math.radians(latitude)))

def _path_for(points: list[QPointF], geometry: str):
    from PySide6.QtGui import QPainterPath
    path = QPainterPath()
    if not points: return path
    path.moveTo(points[0])
    for point in points[1:]: path.lineTo(point)
    if geometry in {"Polygon", "MultiPolygon", "LinearRing"} and len(points) > 2:
        path.closeSubpath()
    return path


def _classify(tags: dict[str, Any]) -> str:
    if "building" in tags and tags.get("building") != "no": return "buildings"
    if "highway" in tags: return "roads"
    if "waterway" in tags or tags.get("natural") == "water": return "water"
    return "other"


def _geometry_parts(geometry: dict[str, Any]):
    """Yield independent drawable paths without joining multipart members or rings."""
    if not isinstance(geometry, dict):
        return
    kind = geometry.get("type")
    coords = geometry.get("coordinates")
    if kind == "GeometryCollection":
        children = geometry.get("geometries")
        if not isinstance(children, list):
            raise ValueError("GeoJSON GeometryCollection must contain a geometries array.")
        if any(not isinstance(child, dict) for child in children):
            raise ValueError("GeoJSON GeometryCollection members must be geometry objects.")
        for child in children:
            yield from _geometry_parts(child)
        return
    if kind == "Point":
        if _is_position(coords):
            yield "Point", [(float(coords[0]), float(coords[1]))]
        return
    if kind == "MultiPoint":
        if isinstance(coords, list):
            for point in coords:
                if _is_position(point):
                    yield "Point", [(float(point[0]), float(point[1]))]
        return
    if kind == "LineString":
        points = _positions(coords)
        if points:
            yield "LineString", points
        return
    if kind == "MultiLineString":
        if isinstance(coords, list):
            for line in coords:
                points = _positions(line)
                if points:
                    yield "LineString", points
        return
    if kind == "Polygon":
        if isinstance(coords, list):
            for ring in coords:
                points = _positions(ring)
                if points:
                    yield "LinearRing", points
        return
    if kind == "MultiPolygon":
        if isinstance(coords, list):
            for polygon in coords:
                if isinstance(polygon, list):
                    for ring in polygon:
                        points = _positions(ring)
                        if points:
                            yield "LinearRing", points


def _is_position(value: object) -> bool:
    if not (
        isinstance(value, (list, tuple)) and len(value) >= 2
        and all(isinstance(item, (int, float)) and not isinstance(item, bool)
                for item in value[:2])
    ):
        return False
    lon, lat = float(value[0]), float(value[1])
    if not (math.isfinite(lon) and math.isfinite(lat)):
        raise ValueError("GeoJSON coordinates must be finite WGS84 longitude/latitude values.")
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError(
            "GeoJSON coordinates are outside WGS84 longitude/latitude bounds. "
            "Reproject the source to EPSG:4326 before loading it."
        )
    return True


def _positions(value: object) -> list[tuple[float, float]]:
    if not isinstance(value, list):
        return []
    positions = []
    for point in value:
        if not _is_position(point):
            raise ValueError(
                "GeoJSON coordinate arrays must contain valid WGS84 positions."
            )
        positions.append((float(point[0]), float(point[1])))
    return positions


def _validate_geojson_crs(payload: dict[str, Any]) -> None:
    """Reject legacy GeoJSON CRS declarations that contradict RFC 7946 WGS84."""
    crs = payload.get("crs")
    if crs is None:
        return
    if not isinstance(crs, dict) or crs.get("type") != "name":
        raise ValueError(
            "GeoJSON declares an unsupported coordinate reference system; "
            "reproject the source to EPSG:4326 before loading it."
        )
    properties = crs.get("properties")
    name = properties.get("name") if isinstance(properties, dict) else None
    if not isinstance(name, str):
        raise ValueError(
            "GeoJSON declares an unsupported coordinate reference system; "
            "reproject the source to EPSG:4326 before loading it."
        )
    normalized = name.strip().upper().replace(" ", "")
    accepted = {
        "EPSG:4326",
        "URN:OGC:DEF:CRS:EPSG::4326",
        "HTTP://WWW.OPENGIS.NET/DEF/CRS/EPSG/0/4326",
        "CRS:84",
        "OGC:CRS84",
        "URN:OGC:DEF:CRS:OGC:1.3:CRS84",
    }
    if normalized not in accepted:
        raise ValueError(
            f"GeoJSON CRS '{name}' is not WGS84. "
            "Reproject the source to EPSG:4326 before loading it."
        )


def geojson_overlay_features(payload: dict[str, Any]) -> list[tuple[str, list[tuple[float, float]]]]:
    """Return independent drawable paths for GeoJSON comparison overlays."""
    if not isinstance(payload, dict):
        raise ValueError("GeoJSON document must be an object.")
    _validate_geojson_crs(payload)
    features: list[tuple[str, list[tuple[float, float]]]] = []

    def add(geometry):
        if isinstance(geometry, dict):
            features.extend(_geometry_parts(geometry))

    if payload.get("type") == "FeatureCollection":
        collection_features = payload.get("features")
        if not isinstance(collection_features, list):
            raise ValueError("GeoJSON FeatureCollection must contain a features array.")
        if any(not isinstance(feature, dict) for feature in collection_features):
            raise ValueError("GeoJSON FeatureCollection members must be feature objects.")
        for feature in collection_features:
            add(feature.get("geometry"))
    elif payload.get("type") == "Feature":
        add(payload.get("geometry"))
    else:
        add(payload)
    return features

def _osm_features(payload: dict[str, Any]) -> dict[str, list[tuple[str, list[tuple[float, float]]]]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list):
        raise ValueError("OSM snapshot must contain an elements array.")
    if any(not isinstance(item, dict) for item in payload["elements"]):
        raise ValueError("OSM snapshot elements must be objects.")
    nodes = {}
    for item in payload.get("elements", []):
        if item.get("type") == "node":
            node_id = item.get("id")
            if not isinstance(node_id, int) or isinstance(node_id, bool) or node_id <= 0:
                raise ValueError("OSM node IDs must be positive integers.")
            if "lon" in item and "lat" in item:
                position = (item["lon"], item["lat"])
                if not _is_position(position):
                    raise ValueError("OSM node coordinates must be valid WGS84 longitude/latitude values.")
                nodes[node_id] = (float(item["lon"]), float(item["lat"]))
    result = {key: [] for key in ("buildings", "roads", "water", "other")}
    for item in payload.get("elements", []):
        tags = item.get("tags")
        if tags is None:
            tags = {}
        if not isinstance(tags, dict):
            raise ValueError("OSM element tags must be an object.")
        coords = []
        if item.get("type") == "way":
            if isinstance(item.get("geometry"), list):
                for point in item["geometry"]:
                    if not isinstance(point, dict):
                        raise ValueError("OSM way geometry points must be objects.")
                    if "lon" not in point or "lat" not in point:
                        continue
                    position = (point["lon"], point["lat"])
                    if not _is_position(position):
                        raise ValueError("OSM way coordinates must be valid WGS84 longitude/latitude values.")
                    coords.append((float(point["lon"]), float(point["lat"])))
            else:
                node_refs = item.get("nodes", [])
                if not isinstance(node_refs, list):
                    raise ValueError("OSM way nodes must be an array.")
                if any(
                    not isinstance(node_ref, int) or isinstance(node_ref, bool) or node_ref <= 0
                    for node_ref in node_refs
                ):
                    raise ValueError("OSM way node references must be positive integers.")
                coords = [nodes[node_ref] for node_ref in node_refs if node_ref in nodes]
        elif item.get("type") == "node" and item.get("id") in nodes:
            coords = [nodes[item["id"]]]
        if not coords: continue
        category = _classify(tags)
        geometry = "Polygon" if tags.get("building") or tags.get("natural") == "water" else (
            "Point" if item.get("type") == "node" else "LineString")
        result[category].append((geometry, coords))
    return result


def _geojson_features(payload: dict[str, Any]):
    if not isinstance(payload, dict):
        raise ValueError("GeoJSON document must be an object.")
    _validate_geojson_crs(payload)
    result = {key: [] for key in ("buildings", "roads", "water", "other")}

    def add_geometry(geometry, props):
        if not isinstance(props, dict):
            raise ValueError("GeoJSON feature properties must be an object or null.")
        category = _classify(props)
        if geometry is not None and not isinstance(geometry, dict):
            raise ValueError("GeoJSON feature geometry must be an object or null.")
        result[category].extend(_geometry_parts(geometry))

    if payload.get("type") == "FeatureCollection":
        collection_features = payload.get("features")
        if not isinstance(collection_features, list):
            raise ValueError("GeoJSON FeatureCollection must contain a features array.")
        for feature in collection_features:
            if not isinstance(feature, dict) or feature.get("type") != "Feature":
                raise ValueError("GeoJSON FeatureCollection members must be Feature objects.")
            properties = feature.get("properties")
            add_geometry(feature.get("geometry"), {} if properties is None else properties)
    elif payload.get("type") == "Feature":
        properties = payload.get("properties")
        add_geometry(payload.get("geometry"), {} if properties is None else properties)
    else:
        add_geometry(payload, {})
    return result


class WMSCapabilitiesWorker(QThread):
    finished_capabilities = Signal(object, object)

    def run(self):
        try:
            from earthdetail.wms import PNOA_MAXIMUM_CURRENT_WMS, inspect_wms
            result = inspect_wms(PNOA_MAXIMUM_CURRENT_WMS, timeout=25)
            self.finished_capabilities.emit(result, None)
        except (OSError, RuntimeError, ValueError) as exc:
            self.finished_capabilities.emit(None, str(exc))


class WMSBackgroundWorker(QThread):
    finished_image = Signal(object, object)

    def __init__(self, layer: str, bbox: tuple[float, float, float, float], width: int = 1600, height: int = 1000, parent=None):
        super().__init__(parent)
        self.layer = layer
        self.bbox = bbox
        self.width = width
        self.height = height

    def run(self):
        try:
            from earthdetail.wms import PNOA_MAXIMUM_CURRENT_WMS, fetch_wms_map
            result = fetch_wms_map(
                PNOA_MAXIMUM_CURRENT_WMS, self.layer, self.bbox,
                width=self.width, height=self.height, timeout=35,
            )
            self.finished_image.emit(result, None)
        except (OSError, RuntimeError, ValueError) as exc:
            self.finished_image.emit(None, str(exc))


class OvertureMapExportWorker(QThread):
    finished_export = Signal(object, object)

    def __init__(self, source: str, destination: str, parent=None):
        super().__init__(parent)
        self.source = source
        self.destination = destination

    def run(self):
        try:
            from earthdetail.overture_export import export_overture_geojson
            result = export_overture_geojson(self.source, self.destination)
            self.finished_export.emit(result, None)
        except (OSError, RuntimeError, ValueError) as exc:
            self.finished_export.emit(None, str(exc))


class LocalCOGPreviewWorker(QThread):
    finished_preview = Signal(object, object)

    def __init__(self, source: str, parent=None):
        super().__init__(parent)
        self.source = source

    def run(self):
        try:
            from earthdetail.pnoa_raster import render_cog_preview
            self.finished_preview.emit(render_cog_preview(self.source), None)
        except (OSError, RuntimeError, ValueError) as exc:
            self.finished_preview.emit(None, str(exc))


class MapTab(QWidget):
    """Multi-source local map workspace with a persistent, independent layer list."""

    def __init__(self, parent=None, zone_registry=None):
        super().__init__(parent)
        from earthdetail.layers import LayerRegistry
        self.zone_registry = zone_registry
        self.layer_registry = LayerRegistry(
            (zone_registry.path.parent / "layers.json") if zone_registry is not None
            else Path.home() / ".earthdetail" / "layers.json"
        )
        self.map = GeoMapView()
        self.map.wms_refresh_requested.connect(self.refresh_wms_background)
        self._loaded: dict[str, tuple[object, list]] = {}
        self._colors = ["#f0a35e", "#55a9d6", "#a9c77d", "#d78ac7", "#e6d36a", "#8db7e8"]
        layout = QVBoxLayout(self)
        note = QLabel(tr(
            "Multi-source map workspace · add several local WGS84 datasets, toggle each layer "
            "independently and keep the original files unchanged."
        ))
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QHBoxLayout()
        open_geo = QPushButton(tr("Add GeoJSON layer…"))
        open_osm = QPushButton(tr("Add OSM snapshot layer…"))
        pnoa = QPushButton(tr("Load PNOA WMS background…"))
        local_cog = QPushButton(tr("Open local PNOA COG…"))
        self.local_cog_button = local_cog
        local_cog.clicked.connect(self.load_local_pnoa_cog)
        fit = QPushButton(tr("Zoom to data"))
        clear = QPushButton(tr("Clear map"))
        overture_export = QPushButton(tr("Prepare Overture GeoParquet layer…"))
        self.overture_export_button = overture_export
        overture_export.clicked.connect(self.export_overture_layer)
        save_pnoa = QPushButton(tr("Save PNOA image + georeference…"))
        save_pnoa.setEnabled(False)
        self.save_pnoa_button = save_pnoa
        for button in (open_geo, open_osm, overture_export, pnoa, local_cog, save_pnoa, fit, clear):
            buttons.addWidget(button)
        layout.addLayout(buttons)
        # The map is the primary workspace; layer management lives in a compact side panel.
        workspace = QSplitter(Qt.Orientation.Horizontal)
        side_panel = QWidget()
        side_layout = QVBoxLayout(side_panel)
        side_layout.addWidget(QLabel(tr("Project layers (uncheck to hide; remove only detaches the source):")))
        self.layer_list = QListWidget()
        self.layer_list.setMinimumWidth(210)
        self.layer_list.setMaximumWidth(330)
        side_layout.addWidget(self.layer_list, 1)
        layer_actions = QVBoxLayout()
        remove = QPushButton(tr("Remove selected layer"))
        refresh = QPushButton(tr("Reload selected layer"))
        inspect_source = QPushButton(tr("Inspect source details"))
        inspect_source.clicked.connect(self.inspect_selected_source)
        inspect_features = QPushButton(tr("Inspect individual elements"))
        inspect_features.clicked.connect(self.inspect_selected_features)
        move_up = QPushButton(tr("Move up"))
        move_down = QPushButton(tr("Move down"))
        move_up.clicked.connect(lambda: self.move_selected_layer(-1))
        move_down.clicked.connect(lambda: self.move_selected_layer(1))
        for action in (inspect_source, inspect_features, remove, refresh, move_up, move_down):
            layer_actions.addWidget(action)
        side_layout.addLayout(layer_actions)
        opacity_row = QHBoxLayout()
        opacity_row.addWidget(QLabel(tr("Selected layer opacity:")))
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(0, 100)
        self.opacity_slider.setTracking(False)
        self.opacity_slider.setValue(100)
        self.opacity_slider.valueChanged.connect(self.selected_layer_opacity_changed)
        opacity_row.addWidget(self.opacity_slider, 1)
        self.opacity_label = QLabel(tr("100%"))
        opacity_row.addWidget(self.opacity_label)
        side_layout.addLayout(opacity_row)
        workspace.addWidget(side_panel)
        workspace.addWidget(self.map)
        workspace.setStretchFactor(0, 0)
        workspace.setStretchFactor(1, 1)
        workspace.setSizes([260, 1000])
        layout.addWidget(workspace, 1)
        self.status = QLabel(tr("No local dataset loaded."))
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.wms_worker = None
        self.wms_capabilities_worker = None
        self._pending_wms_refresh = None
        self._wms_request_generation = 0
        self.overture_export_worker = None
        self.local_cog_worker = None
        self._pnoa_result = None
        self.pending_wms_bbox = None
        open_geo.clicked.connect(lambda: self.add_local_file(False))
        open_osm.clicked.connect(lambda: self.add_local_file(True))
        pnoa.clicked.connect(self.load_pnoa_background)
        save_pnoa.clicked.connect(self.save_pnoa_background)
        fit.clicked.connect(self.map.fit_data)
        clear.clicked.connect(self.clear)
        remove.clicked.connect(self.remove_selected_layer)
        refresh.clicked.connect(self.reload_selected_layer)
        self.layer_list.itemChanged.connect(self.layer_visibility_changed)
        self.layer_list.currentItemChanged.connect(self.selected_layer_changed)
        self.refresh_layer_list()
        self.restore_project_layers()

    def _layer_features(self, path: str, source_type: str):
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if source_type == "osm-json":
            grouped = _osm_features(payload)
            return [feature for group in grouped.values() for feature in group]
        return geojson_overlay_features(payload)

    def restore_project_layers(self):
        try:
            records = self.layer_registry.list()
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Project layers", str(exc))
            return
        for record in records:
            if not Path(record.source_path).is_file():
                continue
            try:
                features = self._layer_features(record.source_path, record.source_type)
                self._loaded[record.layer_id] = (record, features)
                self.map.set_layer(record.layer_id, features,
                                   self._colors[len(self._loaded) % len(self._colors)],
                                   opacity=record.opacity, order=record.order)
                self.map.set_visibility(record.layer_id, record.visible)
            except (OSError, UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
                self.status.setText(f"Could not restore {record.name}: {exc}")
        self.refresh_layer_list()

    def refresh_layer_list(self):
        self.layer_list.blockSignals(True)
        self.layer_list.clear()
        try:
            records = self.layer_registry.list()
        except (OSError, ValueError) as exc:
            self.layer_list.blockSignals(False)
            self.status.setText(f"Layer registry error: {exc}")
            return
        for record in records:
            loaded = record.layer_id in self._loaded
            suffix = "" if loaded else " · source unavailable (reload to locate)"
            item = QListWidgetItem(record.name + suffix)
            item.setData(Qt.ItemDataRole.UserRole, record.layer_id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if record.visible else Qt.CheckState.Unchecked)
            self.layer_list.addItem(item)
        self.layer_list.blockSignals(False)

    def add_local_file(self, osm: bool):
        title = "Open saved OSM snapshot" if osm else "Open GeoJSON layer"
        file_filter = "JSON (*.json)" if osm else "GeoJSON (*.geojson *.json)"
        path, _ = QFileDialog.getOpenFileName(self, title, "", file_filter)
        if path:
            self._register_local_file(path, osm)

    def _register_local_file(self, path: str, osm: bool = False):
        source_type = "osm-json" if osm else "geojson"
        try:
            features = self._layer_features(path, source_type)
            if not features:
                QMessageBox.information(self, "Map layer", "No drawable WGS84 geometries were found.")
                return
            import hashlib
            resolved = str(Path(path).resolve())
            layer_id = hashlib.sha256(f"{source_type}:{resolved}".encode("utf-8")).hexdigest()[:16]
            records = {record.layer_id: record for record in self.layer_registry.list()}
            existing = records.get(layer_id)
            from earthdetail.layers import LayerRecord
            record = LayerRecord(
                layer_id=layer_id,
                name=Path(path).stem,
                source_type=source_type,
                source_path=resolved,
                visible=True if existing is None else existing.visible,
                opacity=1.0 if existing is None else existing.opacity,
                order=len(records) if existing is None else existing.order,
                metadata={} if existing is None else existing.metadata,
            )
            self.layer_registry.upsert(record)
            self._loaded[layer_id] = (record, features)
            color = self._colors[(len(self._loaded) - 1) % len(self._colors)]
            self.map.set_layer(layer_id, features, color, opacity=record.opacity, order=record.order)
            self.map.set_visibility(layer_id, record.visible)
            self.refresh_layer_list()
            self.status.setText(
                f"Loaded {record.name} · {len(features)} drawable geometries · "
                "source file unchanged; layer settings saved locally."
            )
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
            QMessageBox.warning(self, "Could not add map layer", str(exc))

    def export_overture_layer(self):
        source, _ = QFileDialog.getOpenFileName(
            self, "Select acquired Overture GeoParquet", "", "GeoParquet (*.parquet)"
        )
        if not source:
            return
        default_output = str(
            Path(source).parent.parent / "processed" / f"{Path(source).stem}.geojson"
        )
        destination, _ = QFileDialog.getSaveFileName(
            self, "Save derived map layer", default_output, "GeoJSON (*.geojson)"
        )
        if not destination:
            return
        if self.overture_export_worker is not None and self.overture_export_worker.isRunning():
            return
        self.overture_export_button.setEnabled(False)
        self.status.setText("Verifying source manifest and preparing the Overture map layer…")
        self.overture_export_worker = OvertureMapExportWorker(source, destination, self)
        self.overture_export_worker.finished_export.connect(self.overture_export_finished)
        self.overture_export_worker.finished.connect(
            lambda: self.overture_export_button.setEnabled(True)
        )
        self.overture_export_worker.start()

    def overture_export_finished(self, result, error):
        if error:
            self.status.setText(f"Overture map export failed: {error}")
            QMessageBox.warning(self, "Overture map export", error)
            return
        output, manifest, count, digest = result
        self._register_local_file(str(output), False)
        self.status.setText(
            f"Overture derivative loaded · {count} features · SHA-256 {digest} · "
            f"manifest: {manifest} · raw GeoParquet unchanged."
        )

    def inspect_selected_features(self):
        item = self.layer_list.currentItem()
        if item is None:
            QMessageBox.information(self, tr("Feature details"), tr("Select a layer first."))
            return
        layer_id = item.data(Qt.ItemDataRole.UserRole)
        try:
            record = next(
                record for record in self.layer_registry.list()
                if record.layer_id == layer_id
            )
            if record.source_type != "geojson":
                QMessageBox.information(
                    self, tr("Feature details"),
                    "La inspección de atributos individuales está disponible actualmente para capas GeoJSON."
                )
                return
            from earthdetail.feature_inspector import inspect_geojson_features
            features = inspect_geojson_features(record.source_path)
            dialog = QDialog(self)
            dialog.setWindowTitle(f"Elementos · {record.name}")
            dialog.resize(900, 560)
            layout = QVBoxLayout(dialog)
            summary = QLabel(
                f"{len(features)} elementos · archivo original sin modificar"
            )
            layout.addWidget(summary)
            search = QLineEdit()
            search.setPlaceholderText(tr("Search by ID, geometry or attributes…"))
            layout.addWidget(search)
            table = QTableWidget(0, 4)
            table.setHorizontalHeaderLabels(["ID", "Geometría", "Atributos", "Procedencia"])
            table.setSortingEnabled(False)
            layout.addWidget(table)

            def populate_feature_table(query=""):
                needle = query.casefold().strip()
                matches = []
                for feature in features:
                    properties_text = json.dumps(feature.properties, ensure_ascii=False, sort_keys=True)
                    manifest_text = json.dumps(feature.source_manifest, ensure_ascii=False, sort_keys=True)
                    searchable = " ".join((feature.feature_id, feature.geometry_type, properties_text, manifest_text)).casefold()
                    if not needle or needle in searchable:
                        matches.append((feature, properties_text, manifest_text))
                table.setUpdatesEnabled(False)
                table.setRowCount(len(matches))
                for row, (feature, properties_text, manifest_text) in enumerate(matches):
                    values = [
                        feature.feature_id,
                        feature.geometry_type,
                        properties_text,
                        manifest_text if feature.source_manifest is not None else "Manifiesto no disponible",
                    ]
                    for column, value in enumerate(values):
                        table.setItem(row, column, QTableWidgetItem(value))
                table.setUpdatesEnabled(True)
                summary.setText(
                    f"{len(matches)} de {len(features)} elementos · archivo original sin modificar"
                )

            search.textChanged.connect(populate_feature_table)
            populate_feature_table()
            table.horizontalHeader().setStretchLastSection(True)
            close_button = QPushButton("Cerrar")
            close_button.clicked.connect(dialog.accept)
            layout.addWidget(close_button)
            dialog.exec()
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError, StopIteration) as exc:
            QMessageBox.warning(self, tr("Feature details"), str(exc))

    def inspect_selected_source(self):
        item = self.layer_list.currentItem()
        if item is None:
            QMessageBox.information(self, tr("Source details"), tr("Select a layer to inspect its source file."))
            return
        layer_id = item.data(Qt.ItemDataRole.UserRole)
        try:
            record = next(
                record for record in self.layer_registry.list()
                if record.layer_id == layer_id
            )
            source = Path(record.source_path)
            if not source.is_file():
                QMessageBox.warning(
                    self, tr("Source details"),
                    f"Archivo de origen no disponible:\n{source}"
                )
                return
            import hashlib
            digest = hashlib.sha256()
            with source.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            stat = source.stat()
            details = (
                f"Nombre: {record.name}\n"
                f"Tipo de fuente: {record.source_type}\n"
                f"Archivo: {source}\n"
                f"Tamaño: {stat.st_size:,} bytes\n"
                f"Última modificación: {stat.st_mtime:.0f} (Unix)\n"
                f"SHA-256: {digest.hexdigest()}\n"
                f"Visible: {'Sí' if record.visible else 'No'}\n"
                f"Opacidad: {record.opacity:.0%}\n"
                f"Orden: {record.order}\n"
                f"Metadatos de la capa: {json.dumps(record.metadata, ensure_ascii=False, indent=2)}\n\n"
                "La huella SHA-256 identifica el archivo actual. No sustituye a la licencia ni al manifiesto de procedencia."
            )
            QMessageBox.information(self, tr("Source details"), details)
        except (OSError, ValueError, KeyError, StopIteration) as exc:
            QMessageBox.warning(self, tr("Source details"), str(exc))

    def selected_layer_changed(self, current, previous=None):
        if current is None:
            self.opacity_slider.blockSignals(True)
            self.opacity_slider.setValue(100)
            self.opacity_slider.blockSignals(False)
            self.opacity_label.setText("100%")
            return
        layer_id = current.data(Qt.ItemDataRole.UserRole)
        record = next((item for item in self.layer_registry.list() if item.layer_id == layer_id), None)
        if record is None:
            return
        value = round(record.opacity * 100)
        self.opacity_slider.blockSignals(True)
        self.opacity_slider.setValue(value)
        self.opacity_slider.blockSignals(False)
        self.opacity_label.setText(f"{value}%")

    def selected_layer_opacity_changed(self, value):
        self.opacity_label.setText(f"{value}%")
        item = self.layer_list.currentItem()
        if item is None:
            return
        layer_id = item.data(Qt.ItemDataRole.UserRole)
        try:
            self.layer_registry.set_opacity(layer_id, value / 100)
            if layer_id in self._loaded:
                record = next(record for record in self.layer_registry.list() if record.layer_id == layer_id)
                _, features = self._loaded[layer_id]
                color = self._colors[sum(map(ord, layer_id)) % len(self._colors)]
                self._loaded[layer_id] = (record, features)
                self.map.set_layer(layer_id, features, color, opacity=record.opacity, order=record.order)
                self.map.set_visibility(layer_id, record.visible)
        except (OSError, ValueError, KeyError) as exc:
            QMessageBox.warning(self, "Layer opacity", str(exc))

    def move_selected_layer(self, direction):
        item = self.layer_list.currentItem()
        if item is None:
            return
        layer_id = item.data(Qt.ItemDataRole.UserRole)
        try:
            self.layer_registry.move(layer_id, direction)
            records = self.layer_registry.list()
            for record in records:
                if record.layer_id not in self._loaded:
                    continue
                _, features = self._loaded[record.layer_id]
                color = self._colors[sum(map(ord, record.layer_id)) % len(self._colors)]
                self._loaded[record.layer_id] = (record, features)
                self.map.set_layer(
                    record.layer_id, features, color,
                    opacity=record.opacity, order=record.order,
                )
                self.map.set_visibility(record.layer_id, record.visible)
            self.refresh_layer_list()
            for index in range(self.layer_list.count()):
                if self.layer_list.item(index).data(Qt.ItemDataRole.UserRole) == layer_id:
                    self.layer_list.setCurrentRow(index)
                    break
        except (OSError, ValueError, KeyError) as exc:
            QMessageBox.warning(self, "Layer order", str(exc))

    def layer_visibility_changed(self, item):
        layer_id = item.data(Qt.ItemDataRole.UserRole)
        visible = item.checkState() == Qt.CheckState.Checked
        try:
            self.layer_registry.set_visibility(layer_id, visible)
            self.map.set_visibility(layer_id, visible)
            if layer_id in self._loaded:
                record, features = self._loaded[layer_id]
                from dataclasses import replace
                self._loaded[layer_id] = (replace(record, visible=visible), features)
        except (OSError, ValueError, KeyError) as exc:
            QMessageBox.warning(self, "Project layers", str(exc))

    def remove_selected_layer(self):
        item = self.layer_list.currentItem()
        if item is None:
            return
        layer_id = item.data(Qt.ItemDataRole.UserRole)
        try:
            record = next(record for record in self.layer_registry.list() if record.layer_id == layer_id)
            self.layer_registry.remove(layer_id)
            self._loaded.pop(layer_id, None)
            self.map.remove_layer(layer_id)
            self.refresh_layer_list()
            self.status.setText(
                f"Detached layer {record.name}. Original file was not deleted or modified."
            )
        except (OSError, ValueError, KeyError, StopIteration) as exc:
            QMessageBox.warning(self, "Project layers", str(exc))

    def reload_selected_layer(self):
        item = self.layer_list.currentItem()
        if item is None:
            return
        layer_id = item.data(Qt.ItemDataRole.UserRole)
        try:
            record = next(record for record in self.layer_registry.list() if record.layer_id == layer_id)
            features = self._layer_features(record.source_path, record.source_type)
            self._loaded[layer_id] = (record, features)
            color = self._colors[sum(map(ord, layer_id)) % len(self._colors)]
            self.map.set_layer(layer_id, features, color)
            self.map.set_visibility(layer_id, record.visible)
            self.status.setText(f"Reloaded {record.name} · {len(features)} drawable geometries.")
            self.refresh_layer_list()
        except (OSError, ValueError, KeyError, StopIteration, json.JSONDecodeError) as exc:
            QMessageBox.warning(self, "Could not reload layer", str(exc))

    def load_local_pnoa_cog(self):
        source, _ = QFileDialog.getOpenFileName(
            self, "Open local PNOA GeoTIFF/COG", "",
            "GeoTIFF / Cloud Optimized GeoTIFF (*.tif *.tiff)"
        )
        if not source:
            return
        if self.local_cog_worker is not None and self.local_cog_worker.isRunning():
            return
        self.local_cog_button.setEnabled(False)
        self.status.setText("Reading a bounded preview from the local COG; original raster remains untouched…")
        self.local_cog_worker = LocalCOGPreviewWorker(source, self)
        self.local_cog_worker.finished_preview.connect(self.local_cog_preview_finished)
        self.local_cog_worker.finished.connect(
            lambda: self.local_cog_button.setEnabled(True)
        )
        self.local_cog_worker.start()

    def local_cog_preview_finished(self, result, error):
        if error:
            self.status.setText("Local COG preview failed.")
            QMessageBox.warning(self, "Local PNOA COG", str(error))
            return
        try:
            self.map.set_background_image(
                result.image_bytes, result.bbox,
                "Source: IGN/CNIG PNOA · local COG preview · consult product metadata for reuse terms",
            )
            self.status.setText(
                f"Local PNOA COG preview · {result.path.name} · "
                f"source {result.source_width}×{result.source_height} · "
                f"preview {result.width}×{result.height} · {result.crs} · "
                "original raster unchanged; display stretch is for visualisation only."
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Local PNOA COG", str(exc))

    def load_pnoa_background(self):
        values = None
        if self.zone_registry is not None:
            try:
                zones = self.zone_registry.list()
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "PNOA background", str(exc))
                return
            if zones:
                labels = [f"{zone.name} ({zone.zone_id})" for zone in zones]
                selected, ok = QInputDialog.getItem(
                    self, "PNOA background zone", "Use a saved project zone:",
                    labels, 0, False,
                )
                if not ok:
                    return
                values = zones[labels.index(selected)].bounds
        if values is None:
            text, ok = QInputDialog.getText(
                self, "PNOA background extent",
                "WGS84 bounds: west,south,east,north (decimal degrees):",
                text="-6.40,40.10,-6.20,40.30",
            )
            if not ok:
                return
            try:
                values = tuple(float(part.strip()) for part in text.split(","))
                if len(values) != 4:
                    raise ValueError("Enter exactly four comma-separated coordinates.")
                west, south, east, north = values
                if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
                    raise ValueError("Enter a valid non-wrapping WGS84 extent.")
            except ValueError as exc:
                QMessageBox.warning(self, "PNOA background", str(exc))
                return
        self.pending_wms_bbox = values
        self.status.setText("Inspecting PNOA WMS layers…")
        self.wms_capabilities_worker = WMSCapabilitiesWorker(self)
        self.wms_capabilities_worker.finished_capabilities.connect(
            self.pnoa_capabilities_finished
        )
        self.wms_capabilities_worker.start()

    def pnoa_capabilities_finished(self, capabilities, error):
        if error:
            self.status.setText("PNOA WMS layer inspection failed.")
            QMessageBox.warning(self, "PNOA background", str(error))
            return
        from earthdetail.wms import pnoa_layer_description
        layers = [
            f"{layer.title or layer.name} ({layer.name}) — {pnoa_layer_description(layer.name)}"
            for layer in capabilities.layers
        ]
        if not layers:
            self.status.setText("PNOA WMS advertised no named layers.")
            QMessageBox.information(self, "PNOA background", "No named WMS layers were advertised.")
            return
        selected, ok = QInputDialog.getItem(
            self, "PNOA background layer", "Choose an advertised WMS layer:",
            layers, 0, False,
        )
        if not ok:
            self.status.setText("PNOA background request cancelled.")
            return
        layer_name = capabilities.layers[layers.index(selected)].name
        self.status.setText(f"Requesting PNOA layer {layer_name} in the background…")
        self._wms_request_generation += 1
        generation = self._wms_request_generation
        self.wms_worker = WMSBackgroundWorker(layer_name, self.pending_wms_bbox, parent=self)
        self.wms_worker.finished_image.connect(
            lambda result, error, token=generation: self.pnoa_background_finished(result, error, token)
        )
        self.wms_worker.start()

    def refresh_wms_background(self, layer, bbox, width, height):
        request = (layer, tuple(bbox), int(width), int(height))
        if self.wms_worker is not None and self.wms_worker.isRunning():
            # Keep the latest zoom request; the active request may have started
            # before the user zoomed further into the map.
            self._pending_wms_refresh = request
            return
        self._start_wms_refresh(request)

    def _start_wms_refresh(self, request):
        layer, bbox, width, height = request
        self.status.setText(f"Requesting sharper PNOA image ({width}×{height})…")
        self._wms_request_generation += 1
        generation = self._wms_request_generation
        self.wms_worker = WMSBackgroundWorker(layer, bbox, width, height, self)
        self.wms_worker.finished_image.connect(
            lambda result, error, token=generation: self.pnoa_background_finished(result, error, token)
        )
        self.wms_worker.start()

    def _run_pending_wms_refresh(self):
        request = self._pending_wms_refresh
        self._pending_wms_refresh = None
        if request is not None:
            self._start_wms_refresh(request)

    def pnoa_background_finished(self, result, error, generation):
        if generation != self._wms_request_generation:
            return
        if error:
            self.status.setText("PNOA background request failed.")
            QMessageBox.warning(self, "PNOA background", str(error))
            QTimer.singleShot(0, self._run_pending_wms_refresh)
            return
        try:
            self._pnoa_result = result
            self.save_pnoa_button.setEnabled(True)
            self.map.set_background_image(
                result.image_bytes, result.bbox,
                "Source: IGN / PNOA WMS · verify product-specific terms before reuse",
                layer=result.layer,
            )
            self.status.setText(
                f"PNOA WMS background · {result.layer} · "
                f"{result.width}×{result.height} · {result.content_type} · "
                "Source: IGN / PNOA WMS · display image only; not a downloaded source dataset"
            )
        except ValueError as exc:
            QMessageBox.warning(self, "PNOA background", str(exc))
        finally:
            QTimer.singleShot(0, self._run_pending_wms_refresh)

    def save_pnoa_background(self):
        if self._pnoa_result is None:
            QMessageBox.information(self, "PNOA cache", "Load a PNOA background first.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save georeferenced PNOA image", "pnoa-background.png", "PNG image (*.png)"
        )
        if not path:
            return
        from earthdetail.pnoa_cache import save_wms_image
        try:
            result = save_wms_image(
                self._pnoa_result, path,
                endpoint="https://www.ign.es/wms-inspire/pnoa-ma",
                attribution="Source: Instituto Geográfico Nacional (IGN) / PNOA",
                licence="Consult current IGN/PNOA WMS service terms; this cache does not grant redistribution rights.",
            )
        except (OSError, RuntimeError, TypeError, ValueError) as exc:
            QMessageBox.warning(self, "PNOA cache", str(exc))
            return
        png, world, manifest, digest = result
        self.status.setText(
            f"PNOA WMS cache saved: {png.name} · georeference: {world.name} · "
            f"manifest: {manifest.name} · SHA-256: {digest}"
        )
        QMessageBox.information(
            self, "PNOA cache saved",
            f"Image: {png}\nWorld file: {world}\nManifest: {manifest}\n\n"
            "This is a georeferenced WMS display image, not a full-resolution PNOA source download.",
        )

    def clear(self):
        self._wms_request_generation += 1
        self._pending_wms_refresh = None
        self.map.clear_layers()
        self._loaded.clear()
        self.status.setText("Map display cleared. Saved layer records and source files were retained.")
        self.refresh_layer_list()
