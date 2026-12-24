"""Lightweight local vector map viewer for GeoJSON and saved OSM snapshots.

This first map milestone is deliberately read-only: it visualises local data and does
not edit OSM or imply that a background map/orthophoto has been downloaded.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QPointF, QThread, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QPolygonF, QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QGraphicsScene, QGraphicsView, QHBoxLayout,
    QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget, QInputDialog,
)


class GeoMapView(QGraphicsView):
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
        self._layers: dict[str, list[tuple[str, list[tuple[float, float]]]]] = {}
        self._visibility = {"buildings": True, "roads": True, "water": True, "other": True}

    def wheelEvent(self, event):
        factor = 1.22 if event.angleDelta().y() > 0 else 1 / 1.22
        self.scale(factor, factor)

    def set_layer(self, name: str, features: list[tuple[str, list[tuple[float, float]]]]):
        self._layers[name] = features
        self.redraw()

    def set_visibility(self, name: str, visible: bool):
        self._visibility[name] = visible
        self.redraw()

    def set_background_image(
        self, image_bytes: bytes, bbox: tuple[float, float, float, float],
        attribution: str = "",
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
        self.redraw()

    def clear_background_image(self) -> None:
        self._background_image = None
        self._background_bbox = None
        self._background_attribution = ""
        self.redraw()

    def clear_vector_layers(self):
        self._layers.clear()
        self._extent = None
        self.redraw()

    def clear_layers(self):
        self.clear_vector_layers()
        self._background_image = None
        self._background_bbox = None
        self._background_attribution = ""
        self.redraw()

    def fit_data(self):
        if self.scene().items():
            self.fitInView(self.scene().itemsBoundingRect(), Qt.AspectRatioMode.KeepAspectRatio)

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
        min_lon = min(p[0] for p in all_points); max_lon = max(p[0] for p in all_points)
        min_lat = min(p[1] for p in all_points); max_lat = max(p[1] for p in all_points)
        if max_lon - min_lon < 1e-8: max_lon += 0.001
        if max_lat - min_lat < 1e-8: max_lat += 0.001
        width, height = 1000.0, 650.0
        margin = 30.0
        sx = (width - 2 * margin) / (max_lon - min_lon)
        sy = (height - 2 * margin) / (max_lat - min_lat)
        scale = min(sx, sy)
        used_w = (max_lon - min_lon) * scale
        used_h = (max_lat - min_lat) * scale
        ox = (width - used_w) / 2
        oy = (height - used_h) / 2

        def project(point):
            lon, lat = point
            return QPointF(ox + (lon - min_lon) * scale,
                           height - oy - (lat - min_lat) * scale)

        palette = {
            "buildings": ("#f0a35e", 1.5, False),
            "roads": ("#e6e0d4", 2.0, False),
            "water": ("#55a9d6", 2.0, True),
            "other": ("#a9c77d", 1.4, False),
        "source_a": ("#f0a35e", 2.2, False),
        "source_b": ("#55a9d6", 2.2, False),
        "selected_feature": ("#ffe066", 4.0, False),
        }
        if self._background_image is not None and self._background_bbox is not None:
            west, south, east, north = self._background_bbox
            top_left = project((west, north))
            bottom_right = project((east, south))
            pixmap = QPixmap.fromImage(self._background_image).scaled(
                max(1, round(bottom_right.x() - top_left.x())),
                max(1, round(bottom_right.y() - top_left.y())),
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            background_item = self.scene().addPixmap(pixmap)
            background_item.setPos(top_left)
            background_item.setZValue(-1000)
        for layer, features in self._layers.items():
            if not self._visibility.get(layer, True):
                continue
            color, pen_width, fill = palette.get(layer, palette["other"])
            for geometry, coords in features:
                if not coords:
                    continue
                points = [project(p) for p in coords]
                pen = QPen(QColor(color), pen_width)
                pen.setCosmetic(True)
                self.scene().addPath(_path_for(points, geometry), pen,
                                     QBrush(QColor(color + "55")) if fill else QBrush(Qt.BrushStyle.NoBrush))
                if geometry == "Point":
                    self.scene().addEllipse(points[0].x()-3, points[0].y()-3, 6, 6,
                                            QPen(QColor(color)), QBrush(QColor(color)))
        self.scene().setSceneRect(0, 0, width, height)
        self.fitInView(self.scene().sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)


def _path_for(points: list[QPointF], geometry: str):
    from PySide6.QtGui import QPainterPath
    path = QPainterPath()
    if not points: return path
    path.moveTo(points[0])
    for point in points[1:]: path.lineTo(point)
    if geometry in {"Polygon", "MultiPolygon"} and len(points) > 2:
        path.closeSubpath()
    return path


def _classify(tags: dict[str, Any]) -> str:
    if "building" in tags and tags.get("building") != "no": return "buildings"
    if "highway" in tags: return "roads"
    if "waterway" in tags or tags.get("natural") == "water": return "water"
    return "other"


def geojson_overlay_features(payload: dict[str, Any]) -> list[tuple[str, list[tuple[float, float]]]]:
    """Flatten drawable GeoJSON geometries for a source-comparison overlay."""
    features: list[tuple[str, list[tuple[float, float]]]] = []

    def walk(value):
        if isinstance(value, list) and len(value) >= 2 and all(
            isinstance(item, (int, float)) and not isinstance(item, bool) for item in value[:2]
        ):
            return [(float(value[0]), float(value[1]))]
        if isinstance(value, list):
            return [point for child in value for point in walk(child)]
        return []

    def add(geometry):
        if not isinstance(geometry, dict):
            return
        kind = geometry.get("type")
        if kind == "GeometryCollection":
            for child in geometry.get("geometries", []):
                add(child)
            return
        coords = walk(geometry.get("coordinates"))
        if coords:
            features.append((kind or "LineString", coords))

    if payload.get("type") == "FeatureCollection":
        for feature in payload.get("features", []):
            if isinstance(feature, dict):
                add(feature.get("geometry"))
    elif payload.get("type") == "Feature":
        add(payload.get("geometry"))
    else:
        add(payload)
    return features


def _osm_features(payload: dict[str, Any]) -> dict[str, list[tuple[str, list[tuple[float, float]]]]]:
    nodes = {}
    for item in payload.get("elements", []):
        if item.get("type") == "node" and "lon" in item and "lat" in item:
            nodes[item.get("id")] = (float(item["lon"]), float(item["lat"]))
    result = {key: [] for key in ("buildings", "roads", "water", "other")}
    for item in payload.get("elements", []):
        tags = item.get("tags") or {}
        coords = []
        if item.get("type") == "way":
            if isinstance(item.get("geometry"), list):
                coords = [(float(p["lon"]), float(p["lat"])) for p in item["geometry"]
                          if "lon" in p and "lat" in p]
            else:
                coords = [nodes[n] for n in item.get("nodes", []) if n in nodes]
        elif item.get("type") == "node" and item.get("id") in nodes:
            coords = [nodes[item["id"]]]
        if not coords: continue
        category = _classify(tags)
        geometry = "Polygon" if tags.get("building") or tags.get("natural") == "water" else (
            "Point" if item.get("type") == "node" else "LineString")
        result[category].append((geometry, coords))
    return result


def _geojson_features(payload: dict[str, Any]):
    result = {key: [] for key in ("buildings", "roads", "water", "other")}
    def add_geometry(geometry, props):
        if not isinstance(geometry, dict): return
        kind, coords = geometry.get("type"), geometry.get("coordinates")
        category = _classify(props)
        def walk(value):
            if isinstance(value, list) and len(value) >= 2 and all(isinstance(v, (int, float)) for v in value[:2]):
                return [(float(value[0]), float(value[1]))]
            if isinstance(value, list):
                return [p for child in value for p in walk(child)]
            return []
        points = walk(coords)
        if points:
            result[category].append((kind or "LineString", points))
    if payload.get("type") == "FeatureCollection":
        for feature in payload.get("features", []):
            if isinstance(feature, dict):
                add_geometry(feature.get("geometry"), feature.get("properties") or {})
    elif payload.get("type") == "Feature":
        add_geometry(payload.get("geometry"), payload.get("properties") or {})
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

    def __init__(self, layer: str, bbox: tuple[float, float, float, float], parent=None):
        super().__init__(parent)
        self.layer = layer
        self.bbox = bbox

    def run(self):
        try:
            from earthdetail.wms import PNOA_MAXIMUM_CURRENT_WMS, fetch_wms_map
            result = fetch_wms_map(
                PNOA_MAXIMUM_CURRENT_WMS, self.layer, self.bbox,
                width=1600, height=1000, timeout=35,
            )
            self.finished_image.emit(result, None)
        except (OSError, RuntimeError, ValueError) as exc:
            self.finished_image.emit(None, str(exc))


class MapTab(QWidget):
    def __init__(self, parent=None, zone_registry=None):
        super().__init__(parent)
        self.zone_registry = zone_registry
        self.map = GeoMapView()
        layout = QVBoxLayout(self)
        note = QLabel("Local vector preview · WGS84 GeoJSON and saved Overpass JSON · read-only")
        note.setWordWrap(True)
        layout.addWidget(note)
        buttons = QHBoxLayout()
        open_geo = QPushButton("Open GeoJSON…")
        open_osm = QPushButton("Open OSM snapshot…")
        pnoa = QPushButton("Load PNOA background…")
        fit = QPushButton("Zoom to data")
        clear = QPushButton("Clear map")
        for button in (open_geo, open_osm, pnoa, fit, clear): buttons.addWidget(button)
        layout.addLayout(buttons)
        layers = QHBoxLayout()
        self.checks = {}
        for key, label in (("buildings", "Buildings"), ("roads", "Roads"),
                           ("water", "Water"), ("other", "Other")):
            check = QCheckBox(label); check.setChecked(True)
            check.toggled.connect(lambda visible, name=key: self.map.set_visibility(name, visible))
            layers.addWidget(check); self.checks[key] = check
        layout.addLayout(layers)
        layout.addWidget(self.map, 1)
        self.status = QLabel("No local dataset loaded.")
        layout.addWidget(self.status)
        self.wms_worker = None
        self.wms_capabilities_worker = None
        self.pending_wms_bbox = None
        open_geo.clicked.connect(self.open_geojson)
        pnoa.clicked.connect(self.load_pnoa_background)
        open_osm.clicked.connect(self.open_osm)
        fit.clicked.connect(self.map.fit_data)
        clear.clicked.connect(self.clear)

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
        layers = [f"{layer.title or layer.name} ({layer.name})" for layer in capabilities.layers]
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
        self.wms_worker = WMSBackgroundWorker(layer_name, self.pending_wms_bbox, self)
        self.wms_worker.finished_image.connect(self.pnoa_background_finished)
        self.wms_worker.start()

    def pnoa_background_finished(self, result, error):
        if error:
            self.status.setText("PNOA background request failed.")
            QMessageBox.warning(self, "PNOA background", str(error))
            return
        try:
            self.map.set_background_image(
                result.image_bytes, result.bbox,
                "Source: IGN / PNOA WMS · verify product-specific terms before reuse",
            )
            self.status.setText(
                f"PNOA WMS background · {result.layer} · "
                f"{result.width}×{result.height} · {result.content_type} · "
                "Source: IGN / PNOA WMS · display image only; not a downloaded source dataset"
            )
        except ValueError as exc:
            QMessageBox.warning(self, "PNOA background", str(exc))

    def _load(self, path: str, osm: bool):
        try:
            payload = json.loads(Path(path).read_text(encoding="utf-8"))
            layers = _osm_features(payload) if osm else _geojson_features(payload)
            self.map.clear_vector_layers()
            for name, features in layers.items(): self.map.set_layer(name, features)
            count = sum(len(items) for items in layers.values())
            self.status.setText(f"{Path(path).name} · {count} visible features · source file unchanged")
            if count == 0:
                QMessageBox.information(self, "Map", "No drawable WGS84 geometries were found.")
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError, KeyError) as exc:
            QMessageBox.warning(self, "Could not load map data", str(exc))

    def open_geojson(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open GeoJSON", "", "GeoJSON (*.geojson *.json)")
        if path: self._load(path, False)

    def open_osm(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open saved OSM snapshot", "", "JSON (*.json)")
        if path: self._load(path, True)

    def clear(self):
        self.map.clear_layers()
        self.status.setText("Map cleared.")
