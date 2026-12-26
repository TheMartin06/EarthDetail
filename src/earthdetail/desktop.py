"""Optional PySide6 desktop interface for local geospatial QA and project zones."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from earthdetail.geojson import load_geojson, validate_geojson
from earthdetail.compare import compare_geojson
from earthdetail.inventory import build_feature_inventory
from earthdetail.comparison_report import render_comparison_report
from earthdetail.mapview import GeoMapView, MapTab, geojson_overlay_features
from earthdetail.report import render_report
from earthdetail.review import ReviewQueue
from earthdetail.manifest import build_source_metadata
from earthdetail.osm import OSMDiscovery, discover_osm
from earthdetail.snapshot import save_osm_snapshot
from earthdetail.pnoa_catalog import (
    list_products as list_pnoa_products, list_regional_status as list_pnoa_status,
)
from earthdetail.wms import (
    PNOA_HISTORICAL_WMS, PNOA_MAXIMUM_CURRENT_WMS, WMSCapabilities, inspect_wms,
)
from earthdetail.sources import SOURCE_CATALOGUE
from earthdetail.catastro import inspect_catastro_wfs
from earthdetail.catastro_download import download_catastro_gml
from earthdetail.catastro_export import export_catastro_geojson
from earthdetail.updater import (
    UpdateError, check_latest_release, current_version, download_and_stage, maybe_handoff,
)
from earthdetail.zones import ZoneRecord, ZoneRegistry
from earthdetail.mtn_grid import discover_mtn25_sheets
from earthdetail.i18n import tr
from earthdetail.osm import format_osm_error


def _project_data_dir() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return base / "EarthDetail" / "project"


def main() -> int:
    if "--self-test-gis" in sys.argv:
        import traceback
        from earthdetail.packaged_selftest import run_gis_self_test
        report_path = os.environ.get("EARTHDETAIL_GIS_SELFTEST_REPORT")
        try:
            checks = run_gis_self_test()
            report = "PASS: " + ", ".join(checks)
            exit_code = 0
        except BaseException:
            report = "FAIL\\n" + traceback.format_exc()
            exit_code = 1
        if report_path:
            Path(report_path).write_text(report + "\\n", encoding="utf-8")
        else:
            print(report)
        return exit_code
    if maybe_handoff():
        return 0
    try:
        from PySide6.QtCore import QThread, QTimer, Signal
        from PySide6.QtWidgets import (
            QApplication, QComboBox, QDoubleSpinBox, QFileDialog, QHBoxLayout, QInputDialog,
            QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton, QTabWidget,
            QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
        )
    except ImportError:
        print("Desktop UI requires the optional dependency: pip install -e '.[desktop]'")
        return 2

    class UpdateCheckWorker(QThread):
        finished_check = Signal(object, object)
        def run(self) -> None:
            try:
                self.finished_check.emit(check_latest_release(), None)
            except UpdateError as exc:
                self.finished_check.emit(None, str(exc))

    class UpdateDownloadWorker(QThread):
        finished_download = Signal(object, object)
        def __init__(self, release: dict, parent=None) -> None:
            super().__init__(parent)
            self.release = release
        def run(self) -> None:
            try:
                self.finished_download.emit(download_and_stage(self.release), None)
            except UpdateError as exc:
                self.finished_download.emit(None, str(exc))

    class OSMWorker(QThread):
        finished_discovery = Signal(object, object)
        def __init__(self, bounds: tuple[float, float, float, float], parent=None) -> None:
            super().__init__(parent)
            self.bounds = bounds
        def run(self) -> None:
            try:
                self.finished_discovery.emit(discover_osm(self.bounds), None)
            except (OSError, RuntimeError, ValueError) as exc:
                self.finished_discovery.emit(None, str(exc))

    class WMSWorker(QThread):
        finished_inspection = Signal(object, object)
        def __init__(self, endpoint: str, parent=None) -> None:
            super().__init__(parent)
            self.endpoint = endpoint
        def run(self) -> None:
            try:
                self.finished_inspection.emit(inspect_wms(self.endpoint), None)
            except (RuntimeError, ValueError) as exc:
                self.finished_inspection.emit(None, str(exc))

    class MTN25Worker(QThread):
        finished_discovery = Signal(object, object)
        def __init__(self, source, bounds, destination, layer=None, parent=None):
            super().__init__(parent)
            self.source, self.bounds, self.destination, self.layer = source, bounds, destination, layer
        def run(self):
            try:
                from earthdetail.mtn_grid import discover_mtn25_sheets
                self.finished_discovery.emit(
                    discover_mtn25_sheets(self.source, self.bounds, self.destination, layer=self.layer), None
                )
            except (OSError, RuntimeError, ValueError) as exc:
                self.finished_discovery.emit(None, str(exc))

    class PNOARecordWorker(QThread):
        finished_inspection = Signal(object, object)
        def __init__(self, record_id: int, parent=None):
            super().__init__(parent)
            self.record_id = record_id
        def run(self):
            try:
                from earthdetail.pnoa_records import inspect_pnoa_record
                self.finished_inspection.emit(inspect_pnoa_record(self.record_id), None)
            except (OSError, RuntimeError, ValueError) as exc:
                self.finished_inspection.emit(None, str(exc))

    class CatastroDownloadWorker(QThread):
        finished_download = Signal(object, object)
        def __init__(self, theme, bounds, destination, zone_id, epsg, parent=None):
            super().__init__(parent)
            self.theme, self.bounds, self.destination = theme, bounds, destination
            self.zone_id, self.epsg = zone_id, epsg
        def run(self):
            try:
                from earthdetail.area import BoundingBox
                result = download_catastro_gml(
                    self.theme, BoundingBox(*self.bounds), self.destination,
                    zone_id=self.zone_id, epsg=self.epsg,
                )
                self.finished_download.emit(result, None)
            except (OSError, RuntimeError, ValueError) as exc:
                self.finished_download.emit(None, str(exc))

    class CatastroExportWorker(QThread):
        finished_export = Signal(object, object)
        def __init__(self, source, destination, parent=None):
            super().__init__(parent)
            self.source, self.destination = source, destination
        def run(self):
            try:
                self.finished_export.emit(export_catastro_geojson(self.source, self.destination), None)
            except (OSError, RuntimeError, ValueError) as exc:
                self.finished_export.emit(None, str(exc))

    class CatastroWFSWorker(QThread):
        finished_inspection = Signal(object, object)
        def __init__(self, theme: str, parent=None) -> None:
            super().__init__(parent)
            self.theme = theme
        def run(self) -> None:
            try:
                self.finished_inspection.emit(inspect_catastro_wfs(self.theme), None)
            except (OSError, RuntimeError, ValueError) as exc:
                self.finished_inspection.emit(None, str(exc))

    class MainWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle(f"EarthDetail {current_version()}")
            self.resize(980, 680)
            self.registry = ZoneRegistry(_project_data_dir() / "zones.json")
            self.selected_file: Path | None = None
            self.report_text = ""
            self.available_release: dict | None = None
            self.update_worker = None
            self.download_worker = None
            self.osm_worker = None
            self.wms_worker = None
            self.catastro_worker = None
            self.catastro_download_worker = None
            self.catastro_export_worker = None
            self.mtn25_worker = None
            self.pnoa_record_worker = None
            self.last_osm_result: OSMDiscovery | None = None

            tabs = QTabWidget()
            tabs.addTab(self._build_validation_tab(), tr("GeoJSON QA"))
            tabs.addTab(self._build_zones_tab(), tr("Project zones"))
            tabs.addTab(self._build_inventory_tab(), tr("Zone inventory"))
            tabs.addTab(self._build_sources_tab(), tr("Source catalogue"))
            tabs.addTab(self._build_osm_tab(), tr("OSM discovery"))
            tabs.addTab(MapTab(zone_registry=self.registry), tr("Map viewer"))
            tabs.addTab(self._build_review_tab(), tr("Candidate review"))
            tabs.addTab(self._build_compare_tab(), tr("Source comparison"))
            help_page = QWidget()
            help_layout = QVBoxLayout(help_page)
            help_text = QTextEdit()
            help_text.setReadOnly(True)
            help_text.setPlainText(
                "EARTHDETAIL — GUÍA RÁPIDA\n\n"
                "1. Zonas del proyecto: define las áreas que quieres estudiar.\n"
                "2. Catálogo de fuentes: consulta qué datos existen y qué conectores están realmente implementados.\n"
                "3. OpenStreetMap: consulta datos OSM de solo lectura mediante Overpass. No comprueba PNOA ni Catastro.\n"
                "4. Visor del mapa: superpone capas locales y fondos de ortofotografía. Los originales no se modifican.\n"
                "5. Revisión de propuestas: acepta o rechaza resultados con trazabilidad; aceptar no los publica en OSM.\n"
                "6. Comparación de fuentes: encuentra coincidencias y diferencias que requieren revisión.\n"
                "7. Revisión GeoJSON: valida archivos y genera informes.\n\n"
                "TÉRMINOS: OSM = OpenStreetMap; Overpass = servicio de consulta OSM; "
                "PNOA = ortofotografía aérea oficial de España; COG = GeoTIFF optimizado; "
                "WMS = servicio de imágenes de mapa; WFS = servicio de entidades vectoriales; "
                "CRS/EPSG = sistema de coordenadas; GeoJSON/GeoParquet = formatos geográficos.\n\n"
                "Si Overpass devuelve HTTP 502/503/504, el servicio público puede estar saturado. "
                "No se guarda nada si falla. Espera unos minutos antes de volver a intentarlo.\n\n"
                "Consulta la guía completa en docs/GUI_GUIDE_ES.md."
            )
            help_layout.addWidget(help_text)
            tabs.addTab(help_page, "Ayuda")
            self.setCentralWidget(tabs)
            if getattr(sys, "frozen", False):
                QTimer.singleShot(1800, self.check_updates_automatically)

        def _build_validation_tab(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            self.status = QLabel(tr("Choose a GeoJSON file for local, read-only validation."))
            self.output = QTextEdit()
            self.output.setReadOnly(True)
            choose = QPushButton(tr("Choose GeoJSON…"))
            run = QPushButton(tr("Validate selected file"))
            save = QPushButton(tr("Save report…"))
            self.update_button = QPushButton(tr("Check for updates"))
            choose.clicked.connect(self.choose_file)
            run.clicked.connect(self.validate_file)
            save.clicked.connect(self.save_report)
            self.update_button.clicked.connect(self.check_updates_manually)
            for widget in (self.status, choose, run, save, self.update_button, self.output):
                layout.addWidget(widget)
            return page

        def _build_zones_tab(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            intro = QLabel(tr(
                "Zones are cumulative project records. Adding or updating one never deletes "
                "other zones. Bounds use WGS84: west, south, east, north."
            ))
            intro.setWordWrap(True)
            layout.addWidget(intro)
            self.zone_table = QTableWidget(0, 5)
            self.zone_table.setHorizontalHeaderLabels(["ID", "Name", "W / S / E / N", "Status", "Updated"])
            self.zone_table.horizontalHeader().setStretchLastSection(True)
            layout.addWidget(self.zone_table)
            buttons = QHBoxLayout()
            add = QPushButton(tr("Add / update zone…"))
            refresh = QPushButton(tr("Refresh"))
            add.clicked.connect(self.add_zone)
            refresh.clicked.connect(self.refresh_zones)
            buttons.addWidget(add)
            buttons.addWidget(refresh)
            layout.addLayout(buttons)
            self.zone_message = QLabel(f"Local registry: {self.registry.path}")
            self.zone_message.setWordWrap(True)
            layout.addWidget(self.zone_message)
            self.refresh_zones()
            return page

        def _build_inventory_tab(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            intro = QLabel(
                tr("Local inventory of files for a zone. File presence does not prove geographic coverage.")
            )
            intro.setWordWrap(True)
            layout.addWidget(intro)
            controls = QHBoxLayout()
            self.inventory_zone = QComboBox()
            self.inventory_data_dir = QLineEdit(str(_project_data_dir() / "data"))
            browse = QPushButton(tr("Browse…"))
            browse.clicked.connect(self.choose_inventory_directory)
            run = QPushButton(tr("Generate inventory"))
            run.clicked.connect(self.run_zone_inventory)
            controls.addWidget(QLabel(tr("Zone:")))
            controls.addWidget(self.inventory_zone, 1)
            controls.addWidget(QLabel(tr("Data folder:")))
            controls.addWidget(self.inventory_data_dir, 2)
            controls.addWidget(browse)
            controls.addWidget(run)
            layout.addLayout(controls)
            self.inventory_output = QTextEdit()
            self.inventory_output.setReadOnly(True)
            self.inventory_output.setPlaceholderText(
                tr("Select a zone and generate an inventory of its local files.")
            )
            layout.addWidget(self.inventory_output, 1)
            self.refresh_inventory_zones()
            return page

        def refresh_inventory_zones(self) -> None:
            if not hasattr(self, "inventory_zone"):
                return
            selected = self.inventory_zone.currentData()
            self.inventory_zone.clear()
            for zone in self.registry.list():
                self.inventory_zone.addItem(f"{zone.name} ({zone.zone_id})", zone.zone_id)
            if selected:
                index = self.inventory_zone.findData(selected)
                if index >= 0:
                    self.inventory_zone.setCurrentIndex(index)

        def choose_inventory_directory(self) -> None:
            selected = QFileDialog.getExistingDirectory(
                self, tr("Choose data folder"), self.inventory_data_dir.text()
            )
            if selected:
                self.inventory_data_dir.setText(selected)

        def run_zone_inventory(self) -> None:
            zone_id = self.inventory_zone.currentData()
            if not zone_id:
                QMessageBox.information(self, tr("Inventory"), tr("Create or select a zone first."))
                return
            data_dir = Path(self.inventory_data_dir.text()).expanduser()
            try:
                from earthdetail.zone_inventory import build_zone_inventory
                result = build_zone_inventory(zone_id, data_dir)
                summary = result["summary"]
                lines = [
                    f"INVENTARIO · {result['zone_id']}",
                    f"Archivos: {summary['files']}",
                    f"Entidades GeoJSON: {summary['geojson_features']}",
                    f"Tamaño total: {summary['total_bytes']:,} bytes",
                    f"Manifiestos verificados: {summary['manifest_verified']}",
                    f"Manifiestos no verificados: {summary['manifest_unverified']}",
                    f"Archivos sin asignación de zona: {summary['unassigned']}",
                    "",
                    "FORMATOS:",
                ]
                lines.extend(f"  {key}: {value}" for key, value in summary["formats"].items())
                lines.extend(["", "ARCHIVOS:"])
                for item in result["items"]:
                    state = "Hash verificado" if item["manifest_verified"] else (
                        "Hash no coincidente" if item["manifest_verified"] is False else "Sin verificación"
                    )
                    lines.append(
                        f"• {item['filename']} · {item['format']} · {item['size_bytes']:,} bytes · {state}"
                    )
                    if item["provider"]:
                        lines.append(f"  Fuente: {item['provider']} · {item['product'] or 'Producto no indicado'}")
                    if item["licence"]:
                        lines.append(f"  Licencia: {item['licence']}")
                    for note in item["notes"]:
                        lines.append(f"  Aviso: {note}")
                if result["skipped"]:
                    lines.extend(["", "ARCHIVOS NO PROCESADOS:"])
                    lines.extend(f"• {item['path']}: {item['reason']}" for item in result["skipped"])
                lines.extend(["", "Aviso: inventario local; no demuestra cobertura ni integridad temática de la zona."])
                self.inventory_output.setPlainText("\n".join(lines))
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, tr("Could not generate inventory"), str(exc))

        def _build_compare_tab(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            note = QLabel(tr(
                "Compare two local WGS84 GeoJSON FeatureCollections. Exact geometry matches, "
                "possible spatial candidates and unmatched features are listed below. "
                "This is a screening tool, not proof of completeness or equivalence."
            ))
            note.setWordWrap(True)
            layout.addWidget(note)
            self.compare_left = ""
            self.compare_right = ""
            self.comparison_report = ""
            self.comparison_inventory: tuple[dict, ...] = ()
            buttons = QHBoxLayout()
            self.compare_left_button = QPushButton(tr("Choose source A…"))
            self.compare_right_button = QPushButton(tr("Choose source B…"))
            run = QPushButton(tr("Compare sources"))
            save = QPushButton(tr("Save comparison report…"))
            save.setEnabled(False)
            self.compare_save_button = save
            save.clicked.connect(self.save_comparison_report)
            self.compare_left_button.clicked.connect(lambda: self.choose_compare_file("left"))
            self.compare_right_button.clicked.connect(lambda: self.choose_compare_file("right"))
            run.clicked.connect(self.run_source_comparison)
            buttons.addWidget(self.compare_left_button)
            buttons.addWidget(self.compare_right_button)
            buttons.addWidget(run)
            buttons.addWidget(save)
            layout.addLayout(buttons)
            settings = QHBoxLayout()
            settings.addWidget(QLabel(tr("Minimum bbox overlap:")))
            self.compare_threshold = QDoubleSpinBox()
            self.compare_threshold.setRange(0.01, 1.0)
            self.compare_threshold.setSingleStep(0.05)
            self.compare_threshold.setDecimals(2)
            self.compare_threshold.setValue(0.50)
            settings.addWidget(self.compare_threshold)
            settings.addWidget(QLabel(tr("Maximum line/point envelope distance (m):")))
            self.compare_distance = QDoubleSpinBox()
            self.compare_distance.setRange(0.0, 1000.0)
            self.compare_distance.setSingleStep(1.0)
            self.compare_distance.setDecimals(1)
            self.compare_distance.setValue(12.0)
            settings.addWidget(self.compare_distance)
            settings.addStretch(1)
            layout.addLayout(settings)
            self.compare_output = QTextEdit()
            self.compare_output.setReadOnly(True)
            layout.addWidget(self.compare_output, 1)
            preview = QPushButton(tr("Preview both sources on map"))
            preview.clicked.connect(self.preview_comparison_map)
            layout.addWidget(preview)
            self.compare_map = GeoMapView()
            layout.addWidget(self.compare_map, 1)
            self.compare_map_status = QLabel(tr("Map preview is local and read-only."))
            layout.addWidget(self.compare_map_status)
            inventory_note = QLabel(tr(
                "Individual features from the last successful comparison. Select one to add "
                "it to the human review queue; this does not accept or export it."
            ))
            inventory_note.setWordWrap(True)
            layout.addWidget(inventory_note)
            self.compare_inventory_table = QTableWidget(0, 4)
            self.compare_inventory_table.setHorizontalHeaderLabels(
                ["Source", "Feature ID", "Geometry", "Properties"]
            )
            self.compare_inventory_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            self.compare_inventory_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
            self.compare_inventory_table.horizontalHeader().setStretchLastSection(True)
            layout.addWidget(self.compare_inventory_table, 1)
            inspect_selected = QPushButton(tr("Highlight selected feature on map"))
            inspect_selected.clicked.connect(self.highlight_selected_comparison_feature)
            layout.addWidget(inspect_selected)
            queue_selected = QPushButton(tr("Add selected feature to review queue…"))
            queue_selected.clicked.connect(self.queue_selected_comparison_feature)
            layout.addWidget(queue_selected)
            return page

        def clear_comparison_state(self) -> None:
            self.comparison_report = ""
            self.comparison_inventory = ()
            self.compare_output.clear()
            self.compare_inventory_table.setRowCount(0)
            self.compare_save_button.setEnabled(False)
            self.compare_map.clear_layers()
            self.compare_map_status.setText(
                "Comparison results cleared. Run comparison and preview to inspect the current sources."
            )

        def highlight_selected_comparison_feature(self) -> None:
            row = self.compare_inventory_table.currentRow()
            if row < 0 or row >= len(self.comparison_inventory):
                QMessageBox.information(
                    self, "Map inspection", "Select an individual feature from the inventory first."
                )
                return
            item = self.comparison_inventory[row]
            try:
                # Load both source layers on demand so the highlight is never shown
                # without geographic context, even if the preview button was not used.
                left = load_geojson(Path(self.compare_left))
                right = load_geojson(Path(self.compare_right))
                for label, payload in (("Source A", left), ("Source B", right)):
                    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
                        raise ValueError(f"{label} must be a GeoJSON FeatureCollection.")
                    findings = validate_geojson(payload)
                    if findings:
                        first = findings[0]
                        raise ValueError(
                            f"{label} failed GeoJSON validation ({first.code}): {first.message}"
                        )
                self.compare_map.clear_layers()
                self.compare_map.set_layer("source_a", geojson_overlay_features(left))
                self.compare_map.set_layer("source_b", geojson_overlay_features(right))
                payload = {"type": "FeatureCollection", "features": [item["feature"]]}
                selected = geojson_overlay_features(payload)
                self.compare_map.set_layer("selected_feature", selected)
                self.compare_map_status.setText(
                    f"Highlighted feature {item['feature_id']} from source {item['side']} "
                    "in yellow over source A (orange) and source B (blue)."
                )
            except (OSError, ValueError, TypeError) as exc:
                QMessageBox.warning(self, "Map inspection failed", str(exc))

        def choose_compare_file(self, side: str) -> None:
            name, _ = QFileDialog.getOpenFileName(
                self, "Choose GeoJSON source", "", "GeoJSON (*.geojson *.json)"
            )
            if not name:
                return
            if side == "left":
                self.compare_left = name
                self.compare_left_button.setText(f"Source A: {Path(name).name}")
            else:
                self.compare_right = name
                self.compare_right_button.setText(f"Source B: {Path(name).name}")
            self.clear_comparison_state()

        def run_source_comparison(self) -> None:
            if not self.compare_left or not self.compare_right:
                QMessageBox.information(
                    self, "Source comparison", "Choose both GeoJSON source files first."
                )
                return
            # Never leave a previous successful result visible if a rerun fails.
            self.clear_comparison_state()
            try:
                left = load_geojson(Path(self.compare_left))
                right = load_geojson(Path(self.compare_right))
                result = compare_geojson(
                    left, right,
                    threshold=self.compare_threshold.value(),
                    max_distance_m=self.compare_distance.value(),
                )
                self.comparison_inventory = build_feature_inventory(left, right)
                self.compare_inventory_table.setRowCount(len(self.comparison_inventory))
                for row, item in enumerate(self.comparison_inventory):
                    values = (
                        f"Source {item['side']}", item["feature_id"],
                        item["geometry_type"],
                        ", ".join(
                            f"{key}={value}" for key, value in item["properties"].items()
                        ),
                    )
                    for column, value in enumerate(values):
                        self.compare_inventory_table.setItem(
                            row, column, QTableWidgetItem(str(value))
                        )
                self.comparison_report = render_comparison_report(
                    result, Path(self.compare_left).name, Path(self.compare_right).name
                )
                self.compare_output.setMarkdown(self.comparison_report)
                self.compare_save_button.setEnabled(True)
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Comparison failed", str(exc))

        def queue_selected_comparison_feature(self) -> None:
            row = self.compare_inventory_table.currentRow()
            if row < 0 or row >= len(self.comparison_inventory):
                QMessageBox.information(
                    self, "Candidate review", "Select an individual feature from the inventory first."
                )
                return
            zones = self.registry.list()
            if not zones:
                QMessageBox.information(
                    self, "Candidate review", "Create a project zone before queuing a feature."
                )
                return
            zone_names = [f"{zone.name} ({zone.zone_id})" for zone in zones]
            selected, ok = QInputDialog.getItem(
                self, "Candidate zone", "Assign selected feature to zone:", zone_names, 0, False
            )
            if not ok:
                return
            zone = zones[zone_names.index(selected)]
            item = self.comparison_inventory[row]
            source_path = self.compare_left if item["side"] == "A" else self.compare_right
            source_file = Path(source_path).resolve()
            source_label = f"comparison-{item['side']}:{source_file.name}"
            try:
                source_metadata = build_source_metadata(source_file, item["side"])
                candidate = self.review_queue.import_feature(
                    item["feature"], zone.zone_id, source_label, source_metadata
                )
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Candidate review", str(exc))
                return
            self.refresh_review_queue()
            QMessageBox.information(
                self, "Candidate queued",
                f"Feature {item['feature_id']} from source {item['side']} is now "
                f"proposed for human review.\nCandidate ID: {candidate.candidate_id}\n"
                "No decision has been made and no data has been uploaded."
            )

        def preview_comparison_map(self) -> None:
            if not self.compare_left or not self.compare_right:
                QMessageBox.information(
                    self, "Source comparison", "Choose both GeoJSON source files first."
                )
                return
            try:
                left = load_geojson(Path(self.compare_left))
                right = load_geojson(Path(self.compare_right))
                for label, payload in (("Source A", left), ("Source B", right)):
                    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
                        raise ValueError(f"{label} must be a GeoJSON FeatureCollection.")
                    findings = validate_geojson(payload)
                    if findings:
                        first = findings[0]
                        raise ValueError(
                            f"{label} failed GeoJSON validation ({first.code}): {first.message}"
                        )
                features_a = geojson_overlay_features(left)
                features_b = geojson_overlay_features(right)
                self.compare_map.clear_layers()
                self.compare_map.set_layer("source_a", features_a)
                self.compare_map.set_layer("source_b", features_b)
                self.compare_map.set_layer("selected_feature", [])
                self.compare_map_status.setText(
                    f"Source A: {len(features_a)} geometries (orange) · "
                    f"Source B: {len(features_b)} geometries (blue) · "
                    "simplified overlay; source files unchanged."
                )
            except (OSError, ValueError, TypeError) as exc:
                QMessageBox.warning(self, "Map preview failed", str(exc))

        def save_comparison_report(self) -> None:
            if not self.comparison_report:
                QMessageBox.information(
                    self, "Source comparison", "Run a comparison before saving a report."
                )
                return
            name, _ = QFileDialog.getSaveFileName(
                self, "Save comparison report", "earthdetail-comparison.md",
                "Markdown (*.md)"
            )
            if not name:
                return
            try:
                Path(name).write_text(self.comparison_report, encoding="utf-8")
            except OSError as exc:
                QMessageBox.warning(self, "Could not save comparison report", str(exc))
                return
            QMessageBox.information(self, "Source comparison", f"Report saved: {name}")

        def _build_review_tab(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            note = QLabel(tr(
                "Import candidate GeoJSON, inspect the queue and record an explicit human decision. "
                "Only accepted candidates can be exported; nothing is uploaded to OSM."
            ))
            note.setWordWrap(True)
            layout.addWidget(note)
            self.review_queue = ReviewQueue(_project_data_dir() / "review-queue.json")
            buttons = QHBoxLayout()
            import_button = QPushButton(tr("Import GeoJSON candidates…"))
            accept_button = QPushButton(tr("Accept selected"))
            reject_button = QPushButton(tr("Reject selected"))
            export_button = QPushButton(tr("Export accepted…"))
            refresh_button = QPushButton(tr("Refresh"))
            import_button.clicked.connect(self.import_review_candidates)
            accept_button.clicked.connect(lambda: self.decide_review_candidate("accepted"))
            reject_button.clicked.connect(lambda: self.decide_review_candidate("rejected"))
            export_button.clicked.connect(self.export_review_candidates)
            refresh_button.clicked.connect(self.refresh_review_queue)
            for button in (import_button, accept_button, reject_button, export_button, refresh_button):
                buttons.addWidget(button)
            layout.addLayout(buttons)
            filters = QHBoxLayout()
            filters.addWidget(QLabel(tr("Status:")))
            self.review_status_filter = QComboBox()
            self.review_status_filter.addItems(["All", "proposed", "accepted", "rejected"])
            self.review_status_filter.currentTextChanged.connect(self.refresh_review_queue)
            filters.addWidget(self.review_status_filter)
            filters.addWidget(QLabel(tr("Source contains:")))
            self.review_source_filter = QLineEdit()
            self.review_source_filter.setPlaceholderText("Filter by source label or filename")
            self.review_source_filter.textChanged.connect(self.refresh_review_queue)
            filters.addWidget(self.review_source_filter, 1)
            layout.addLayout(filters)
            self.review_table = QTableWidget(0, 5)
            self.review_table.setHorizontalHeaderLabels(
                ["Candidate ID", "Zone", "Source", "Status", "Properties"]
            )
            self.review_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
            self.review_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
            self.review_table.cellDoubleClicked.connect(self.show_review_candidate_details)
            self.review_table.horizontalHeader().setStretchLastSection(True)
            layout.addWidget(self.review_table)
            self.review_message = QLabel(f"Local review queue: {self.review_queue.path}")
            self.review_message.setWordWrap(True)
            layout.addWidget(self.review_message)
            self.refresh_review_queue()
            return page

        def refresh_review_queue(self) -> None:
            try:
                all_records = self.review_queue.list()
                status_filter = self.review_status_filter.currentText()
                source_filter = self.review_source_filter.text().strip().casefold()
                records = tuple(
                    item for item in all_records
                    if (status_filter == "All" or item.status == status_filter)
                    and (not source_filter or source_filter in item.source.casefold()
                         or source_filter in str(item.source_metadata).casefold())
                )
            except (OSError, ValueError) as exc:
                QMessageBox.critical(self, "Review queue error", str(exc))
                return
            self.review_table.setRowCount(len(records))
            for row, item in enumerate(records):
                values = (
                    item.candidate_id, item.zone_id, item.source, item.status,
                    ", ".join(f"{key}={value}" for key, value in item.properties.items()),
                )
                for col, value in enumerate(values):
                    self.review_table.setItem(row, col, QTableWidgetItem(str(value)))
            counts = {status: sum(item.status == status for item in all_records)
                      for status in ("proposed", "accepted", "rejected")}
            self.review_message.setText(
                f"Showing {len(records)} of {len(all_records)} candidates · "
                f"Proposed: {counts['proposed']} · Accepted: {counts['accepted']} · "
                f"Rejected: {counts['rejected']}\nQueue: {self.review_queue.path}"
            )

        def show_review_candidate_details(self, row: int, _column: int) -> None:
            item = self.review_table.item(row, 0)
            if item is None:
                return
            try:
                candidate = next(
                    value for value in self.review_queue.list()
                    if value.candidate_id == item.text()
                )
            except (OSError, ValueError, StopIteration) as exc:
                QMessageBox.warning(self, "Candidate details", str(exc))
                return
            details = {
                "candidate_id": candidate.candidate_id,
                "zone_id": candidate.zone_id,
                "source": candidate.source,
                "source_metadata": candidate.source_metadata,
                "status": candidate.status,
                "properties": candidate.properties,
                "geometry": candidate.geometry,
                "created_at": candidate.created_at,
                "updated_at": candidate.updated_at,
                "review_history": [
                    {"status": event.status, "at": event.at, "note": event.note}
                    for event in candidate.history
                ],
            }
            QMessageBox.information(
                self, "Candidate details",
                json.dumps(details, ensure_ascii=False, indent=2)
            )

        def import_review_candidates(self) -> None:
            name, _ = QFileDialog.getOpenFileName(
                self, "Import candidate GeoJSON", "", "GeoJSON (*.geojson *.json)"
            )
            if not name:
                return
            zones = self.registry.list()
            if not zones:
                QMessageBox.information(self, "Candidate review", "Create a project zone first.")
                return
            zone_names = [f"{zone.name} ({zone.zone_id})" for zone in zones]
            selected, ok = QInputDialog.getItem(
                self, "Candidate zone", "Assign imported features to zone:", zone_names, 0, False
            )
            if not ok:
                return
            zone = zones[zone_names.index(selected)]
            source, ok = QInputDialog.getText(
                self, "Candidate source", "Short source label (e.g. pnoa-manual-digitising):"
            )
            if not ok or not source.strip():
                return
            try:
                count = self.review_queue.import_geojson(
                    load_geojson(Path(name)), zone.zone_id, source.strip()
                )
                self.refresh_review_queue()
                QMessageBox.information(
                    self, "Candidate import", f"Imported {count} new proposed candidate(s)."
                )
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Candidate import failed", str(exc))

        def decide_review_candidate(self, decision: str) -> None:
            row = self.review_table.currentRow()
            if row < 0 or self.review_table.item(row, 0) is None:
                QMessageBox.information(self, "Candidate review", "Select a candidate first.")
                return
            candidate_id = self.review_table.item(row, 0).text()
            note, ok = QInputDialog.getText(
                self, f"{decision.title()} candidate", "Optional review note:"
            )
            if not ok:
                return
            try:
                self.review_queue.decide(candidate_id, decision, note)
                self.refresh_review_queue()
            except (OSError, ValueError, KeyError) as exc:
                QMessageBox.warning(self, "Review decision failed", str(exc))

        def export_review_candidates(self) -> None:
            name, _ = QFileDialog.getSaveFileName(
                self, "Export accepted candidates", "accepted-candidates.geojson",
                "GeoJSON (*.geojson)"
            )
            if not name:
                return
            try:
                count = self.review_queue.export_accepted(name)
                QMessageBox.information(
                    self, "Candidate export",
                    f"Exported {count} accepted candidate(s).\n"
                    "This is a local GeoJSON file; nothing was uploaded to OSM."
                )
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, "Candidate export failed", str(exc))

        def _build_sources_tab(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            note = QLabel(tr(
                "Source catalogue plus explicit live capability checks. A successful service "
                "inspection does not prove coverage in a project zone or mean data has been downloaded."
            ))
            note.setWordWrap(True)
            layout.addWidget(note)
            pnoa_buttons = QHBoxLayout()
            latest = QPushButton(tr("Inspect PNOA latest WMS"))
            historical = QPushButton(tr("Inspect PNOA historical WMS"))
            latest.clicked.connect(lambda: self.run_wms_inspection(PNOA_MAXIMUM_CURRENT_WMS))
            historical.clicked.connect(lambda: self.run_wms_inspection(PNOA_HISTORICAL_WMS))
            pnoa_buttons.addWidget(latest)
            pnoa_buttons.addWidget(historical)
            layout.addLayout(pnoa_buttons)
            pnoa_note = QLabel(tr(
                "PNOA product catalogue. This is product-level coverage, not confirmation "
                "that a specific tile exists for the selected project zone. Exact tile "
                "availability must be checked in the CNIG download centre."
            ))
            pnoa_note.setWordWrap(True)
            layout.addWidget(pnoa_note)
            pnoa_products = list_pnoa_products()
            pnoa_table = QTableWidget(len(pnoa_products), 7)
            pnoa_table.setHorizontalHeaderLabels(
                ["Product", "Access status", "Download unit", "Formats", "Preview service", "Attribution", "Coverage / limitations / terms"]
            )
            for row, product in enumerate(pnoa_products):
                values = (
                    product.name, product.capability.value, product.download_unit,
                    ", ".join(product.formats), product.preview_endpoint or "—",
                    product.attribution,
                    product.coverage + " " + product.notes + " Licence terms: " + product.licence_url,
                )
                for col, value in enumerate(values):
                    pnoa_table.setItem(row, col, QTableWidgetItem(value))
            pnoa_table.resizeColumnsToContents()
            pnoa_table.horizontalHeader().setStretchLastSection(True)
            pnoa_table.setMaximumHeight(210)
            layout.addWidget(pnoa_table)
            status_note = QLabel(tr(
                "Published regional PNOA status snapshot (not an exact tile footprint). "
                "For a selected zone, confirm the MTN25 sheet and its metadata in CNIG."
            ))
            status_note.setWordWrap(True)
            layout.addWidget(status_note)
            regional_status = list_pnoa_status()
            status_table = QTableWidget(len(regional_status), 10)
            status_table.setHorizontalHeaderLabels(
                ["Flight lot", "Region", "Flight year", "Flight GSD", "Ortho pixel", "Flight date", "Mosaic", "Published", "Checked", "Dataset metadata"]
            )
            for row, lot in enumerate(regional_status):
                values = (
                    lot.lot_id, lot.region, str(lot.flight_year),
                    f"{lot.flight_gsd_m:.2f} m", f"{lot.orthophoto_pixel_size_m:.2f} m",
                    lot.flight_date,
                    "Listed available" if lot.maximum_current_available else "Not listed",
                    lot.download_available_on or "Unknown", lot.status_checked_on,
                    lot.dataset_metadata_url or "Not published",
                )
                for col, value in enumerate(values):
                    status_table.setItem(row, col, QTableWidgetItem(value))
            status_table.resizeColumnsToContents()
            status_table.horizontalHeader().setStretchLastSection(True)
            layout.addWidget(status_table)
            mtn_row = QHBoxLayout()
            mtn_row.addWidget(QLabel(tr("Find MTN25 sheets for:")))
            self.mtn_zone = QComboBox()
            self.refresh_mtn_zones()
            mtn_row.addWidget(self.mtn_zone)
            self.mtn_grid_button = QPushButton(tr("Intersect official CNIG grid…"))
            self.mtn_grid_button.clicked.connect(self.run_mtn25_discovery)
            mtn_row.addWidget(self.mtn_grid_button)
            layout.addLayout(mtn_row)
            self.mtn_output = QTextEdit()
            self.mtn_output.setReadOnly(True)
            self.mtn_output.setMaximumHeight(120)
            self.mtn_output.setPlaceholderText("MTN25 sheet matches will appear here.")
            layout.addWidget(self.mtn_output)
            record_row = QHBoxLayout()
            record_row.addWidget(QLabel(tr("CNIG PNOA file record:")))
            self.pnoa_record_button = QPushButton(tr("Inspect record ID…"))
            self.pnoa_record_button.clicked.connect(self.run_pnoa_record_inspection)
            record_row.addWidget(self.pnoa_record_button)
            layout.addLayout(record_row)
            self.pnoa_record_output = QTextEdit()
            self.pnoa_record_output.setReadOnly(True)
            self.pnoa_record_output.setMaximumHeight(130)
            self.pnoa_record_output.setPlaceholderText(
                "Inspect a record ID obtained from an official CNIG search result. Metadata only; no guessed download links."
            )
            layout.addWidget(self.pnoa_record_output)
            self.wms_output = QTextEdit()
            self.wms_output.setReadOnly(True)
            self.wms_output.setMaximumHeight(150)
            layout.addWidget(self.wms_output)
            catastro_row = QHBoxLayout()
            catastro_row.addWidget(QLabel(tr("Catastro INSPIRE theme:")))
            self.catastro_theme = QComboBox()
            self.catastro_theme.addItem("Cadastral parcels", "parcels")
            self.catastro_theme.addItem("Buildings", "buildings")
            self.catastro_theme.addItem("Addresses", "addresses")
            inspect_catastro = QPushButton(tr("Inspect Catastro WFS"))
            inspect_catastro.clicked.connect(self.run_catastro_inspection)
            catastro_row.addWidget(self.catastro_theme)
            catastro_row.addWidget(inspect_catastro)
            layout.addLayout(catastro_row)
            download_row = QHBoxLayout()
            download_row.addWidget(QLabel(tr("Saved project zone:")))
            self.catastro_zone = QComboBox()
            self.refresh_catastro_zones()
            download_row.addWidget(self.catastro_zone)
            self.catastro_download_button = QPushButton(tr("Download raw GML…"))
            self.catastro_download_button.clicked.connect(self.run_catastro_download)
            download_row.addWidget(self.catastro_download_button)
            self.catastro_export_button = QPushButton(tr("Prepare map layer"))
            self.catastro_export_button.clicked.connect(self.run_catastro_export)
            download_row.addWidget(self.catastro_export_button)
            layout.addLayout(download_row)
            self.catastro_output = QTextEdit()
            self.catastro_output.setReadOnly(True)
            self.catastro_output.setMaximumHeight(190)
            self.catastro_output.setPlaceholderText("Catastro WFS service metadata will appear here.")
            layout.addWidget(self.catastro_output)
            table = QTableWidget(len(SOURCE_CATALOGUE), 5)
            table.setHorizontalHeaderLabels(["Source", "Provider", "Coverage", "Data types", "Current capability"])
            for row, source in enumerate(SOURCE_CATALOGUE):
                capability = {
                    "osm": "Read-only Overpass discovery",
                    "pnoa-orthophoto": "Official WMS capabilities inspection",
                    "catastro": "INSPIRE WFS + raw GML + verified GeoJSON map export",
                    "overture": "Latest STAC release + bounded acquisition (CLI)",
                }.get(source.source_id, "Catalogue only — connector pending")
                values = (source.name, source.provider, source.global_or_regional,
                          ", ".join(source.data_types), capability)
                for col, value in enumerate(values):
                    table.setItem(row, col, QTableWidgetItem(value))
            table.resizeColumnsToContents()
            table.horizontalHeader().setStretchLastSection(True)
            layout.addWidget(table)
            return page

        def _build_osm_tab(self) -> QWidget:
            page = QWidget()
            layout = QVBoxLayout(page)
            note = QLabel(
                tr("Read-only Overpass query for a saved project zone. This checks OSM content only; it does not establish completeness or check PNOA / Catastro coverage.")
            )
            note.setWordWrap(True)
            layout.addWidget(note)
            self.osm_zone = QComboBox()
            layout.addWidget(self.osm_zone)
            self.osm_run_button = QPushButton(tr("Query selected zone"))
            self.osm_run_button.clicked.connect(self.run_osm_query)
            layout.addWidget(self.osm_run_button)
            self.osm_output = QTextEdit()
            self.osm_output.setReadOnly(True)
            layout.addWidget(self.osm_output)
            self.refresh_osm_zones()
            return page

        def refresh_osm_zones(self) -> None:
            self.osm_zone.clear()
            try:
                records = self.registry.list()
            except ValueError as exc:
                self.osm_output.setPlainText(f"Could not read zone registry: {exc}")
                return
            for zone in records:
                self.osm_zone.addItem(f"{zone.name} ({zone.zone_id})", zone)

        def run_osm_query(self) -> None:
            zone = self.osm_zone.currentData()
            if zone is None:
                QMessageBox.information(self, tr("OSM discovery"), tr("Add a project zone first."))
                return
            if self.osm_worker is not None and self.osm_worker.isRunning():
                return
            self.osm_run_button.setEnabled(False)
            self.osm_output.setPlainText(tr("Querying the public Overpass service…"))
            self.osm_worker = OSMWorker(zone.bounds, self)
            self.osm_worker.finished_discovery.connect(
                lambda result, error, selected=zone: self.osm_query_finished(selected, result, error)
            )
            self.osm_worker.finished.connect(lambda: self.osm_run_button.setEnabled(True))
            self.osm_worker.start()

        def osm_query_finished(self, zone, result: object, error: object) -> None:
            if error:
                self.osm_output.setPlainText(
                    format_osm_error(error)
                )
                return
            self.last_osm_result = result
            summary = (
                f"Zona: {zone.name} ({zone.zone_id})\n"
                f"Fecha de los datos OSM: {result.osm_base_timestamp or 'no indicada'}\n"
                f"Elementos: {result.element_count}\n"
                f"Edificios: {result.buildings}\n"
                f"Carreteras: {result.roads}\n"
                f"Caminos y senderos: {result.paths}\n"
                f"Elementos de agua: {result.water_features}\n\n"
                "Este resumen es un inventario, no una puntuación de integridad o precisión. "
                "No se ha subido ni modificado nada en OpenStreetMap."
            )
            self.osm_output.setPlainText(summary)
            answer = QMessageBox.question(
                self, tr("Save OSM snapshot?"),
                tr("Save this raw read-only response and its provenance manifest in the local project?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if answer == QMessageBox.StandardButton.Yes:
                try:
                    source, manifest = save_osm_snapshot(
                        result, _project_data_dir() / "data" / "raw" / "osm",
                        zone_id=zone.zone_id, bounds=zone.bounds,
                    )
                    self.osm_output.append(f"\nSaved snapshot: {source}\nManifest: {manifest}")
                except (OSError, ValueError) as exc:
                    QMessageBox.warning(self, tr("Could not save snapshot"), str(exc))

        def run_wms_inspection(self, endpoint: str) -> None:
            if self.wms_worker is not None and self.wms_worker.isRunning():
                return
            self.wms_output.setPlainText("Contacting the official IGN WMS GetCapabilities service…")
            self.wms_worker = WMSWorker(endpoint, self)
            self.wms_worker.finished_inspection.connect(self.wms_inspection_finished)
            self.wms_worker.start()

        def wms_inspection_finished(self, result: object, error: object) -> None:
            if error:
                self.wms_output.setPlainText(f"WMS inspection failed: {error}")
                return
            lines = [
                f"Service: {result.service_title or 'title not supplied'}",
                f"Version: {result.version}",
                f"Named layers: {len(result.layers)}",
            ]
            lines.extend(f"• {layer.name} — {layer.title}" for layer in result.layers)
            lines.append(
                "Capabilities response only: this confirms service/layer metadata, "
                "not imagery coverage or data availability inside a specific zone."
            )
            self.wms_output.setPlainText("\n".join(lines))

        def refresh_catastro_zones(self) -> None:
            self.catastro_zone.clear()
            try:
                zones = self.registry.list()
            except (OSError, ValueError) as exc:
                self.catastro_output.setPlainText(f"Could not read project zones: {exc}")
                return
            for zone in zones:
                self.catastro_zone.addItem(f"{zone.name} ({zone.zone_id})", zone)

        def run_catastro_download(self) -> None:
            zone = self.catastro_zone.currentData()
            if zone is None:
                QMessageBox.information(self, "Catastro acquisition", "Create a project zone first.")
                return
            if self.catastro_download_worker is not None and self.catastro_download_worker.isRunning():
                return
            theme = self.catastro_theme.currentData()
            data_dir = _project_data_dir() / "data" / "raw" / "catastro" / zone.zone_id
            output = data_dir / f"{zone.zone_id}-{theme}.gml"
            longitude = (zone.bounds[0] + zone.bounds[2]) / 2
            utm_zone = int((longitude + 180) // 6) + 1
            epsg = 25800 + utm_zone
            self.catastro_download_button.setEnabled(False)
            self.catastro_output.setPlainText(
                f"Requesting {theme} for {zone.name}…\n"
                f"Projected CRS: EPSG:{epsg}\n"
                "Raw GML will be preserved locally if the request succeeds."
            )
            self.catastro_download_worker = CatastroDownloadWorker(
                theme, zone.bounds, output, zone.zone_id, epsg, self
            )
            self.catastro_download_worker.finished_download.connect(self.catastro_download_finished)
            self.catastro_download_worker.finished.connect(
                lambda: self.catastro_download_button.setEnabled(True)
            )
            self.catastro_download_worker.start()

        def catastro_download_finished(self, result, error) -> None:
            if error:
                self.catastro_output.append(f"\nDownload failed: {error}\nNo new raw dataset was saved.")
                return
            data, manifest, count, digest = result
            self.catastro_output.append(
                f"\nDownload complete.\nRaw GML: {data}\nManifest: {manifest}\n"
                f"Feature members: {count}\nSHA-256: {digest}\n"
                "Map conversion remains a separate processing step."
            )

        def run_catastro_export(self) -> None:
            zone = self.catastro_zone.currentData()
            if zone is None:
                QMessageBox.information(self, "Catastro map layer", "Create a project zone first.")
                return
            if self.catastro_export_worker is not None and self.catastro_export_worker.isRunning():
                return
            theme = self.catastro_theme.currentData()
            source = _project_data_dir() / "data" / "raw" / "catastro" / zone.zone_id / f"{zone.zone_id}-{theme}.gml"
            destination = _project_data_dir() / "data" / "processed" / "catastro" / zone.zone_id / f"{zone.zone_id}-{theme}.geojson"
            if not source.is_file():
                QMessageBox.information(self, "Catastro map layer", f"No raw GML was found. Download it first.\n{source}")
                return
            self.catastro_export_button.setEnabled(False)
            self.catastro_output.append("\nPreparing verified GeoJSON map layer…")
            self.catastro_export_worker = CatastroExportWorker(source, destination, self)
            self.catastro_export_worker.finished_export.connect(self.catastro_export_finished)
            self.catastro_export_worker.finished.connect(lambda: self.catastro_export_button.setEnabled(True))
            self.catastro_export_worker.start()

        def catastro_export_finished(self, result, error) -> None:
            if error:
                self.catastro_output.append(f"\nMap conversion failed: {error}")
                return
            data, manifest, count, digest = result
            self.catastro_output.append(
                f"\nMap-ready layer created.\nGeoJSON: {data}\nManifest: {manifest}\n"
                f"Features: {count}\nSHA-256: {digest}\n"
                "Add this GeoJSON as a layer in the Map viewer. Raw GML remains unchanged."
            )

        def run_pnoa_record_inspection(self) -> None:
            record_id, accepted = QInputDialog.getInt(
                self, "Inspect CNIG PNOA record",
                "Official CNIG detailArchivo record ID (sec):", 1, 1, 2147483647
            )
            if not accepted:
                return
            if self.pnoa_record_worker is not None and self.pnoa_record_worker.isRunning():
                return
            self.pnoa_record_button.setEnabled(False)
            self.pnoa_record_output.setPlainText(f"Inspecting official CNIG record {record_id}…")
            self.pnoa_record_worker = PNOARecordWorker(record_id, self)
            self.pnoa_record_worker.finished_inspection.connect(self.pnoa_record_inspection_finished)
            self.pnoa_record_worker.finished.connect(
                lambda: self.pnoa_record_button.setEnabled(True)
            )
            self.pnoa_record_worker.start()

        def pnoa_record_inspection_finished(self, record, error) -> None:
            if error:
                self.pnoa_record_output.setPlainText(f"CNIG record inspection failed: {error}")
                return
            self.pnoa_record_output.setPlainText(
                f"Product: {record.product}\nFilename: {record.filename}\n"
                f"Catalogue date: {record.published_date or 'Not supplied'}\n"
                f"Format: {record.format} · Size: {record.size_mb if record.size_mb is not None else 'Unknown'} MB\n"
                f"Scale: {record.scale or 'Not supplied'}\n"
                f"Reference system: {record.reference_system or 'Not supplied'}\n"
                f"Download unit: {record.download_unit or 'Not supplied'}\n"
                f"Official detail: {record.detail_url}\n"
                "Direct download URL: not exposed by this record reader; none has been guessed."
            )

        def refresh_mtn_zones(self) -> None:
            self.mtn_zone.clear()
            for zone in self.registry.list():
                self.mtn_zone.addItem(f"{zone.name} ({zone.zone_id})", zone)

        def run_mtn25_discovery(self) -> None:
            zone = self.mtn_zone.currentData()
            if zone is None:
                QMessageBox.information(self, "MTN25 grid", "Create a project zone first.")
                return
            source, _ = QFileDialog.getOpenFileName(
                self, "Select official CNIG 2025 grid archive", "",
                "CNIG grid archive (*.zip);;Shapefile (*.shp)"
            )
            if not source:
                return
            if self.mtn25_worker is not None and self.mtn25_worker.isRunning():
                return
            default_output = (
                _project_data_dir() / "data" / "processed" / "reference" /
                zone.zone_id / f"{zone.zone_id}-mtn25-sheets.geojson"
            )
            output, _ = QFileDialog.getSaveFileName(
                self, "Save intersecting MTN25 sheets", str(default_output),
                "GeoJSON (*.geojson)"
            )
            if not output:
                return
            layer, accepted = QInputDialog.getText(
                self, "CNIG grid layer",
                "Optional exact current MTN25 shapefile member name (leave blank for automatic selection):"
            )
            if not accepted:
                return
            from earthdetail.area import BoundingBox
            self.mtn_grid_button.setEnabled(False)
            self.mtn_output.append("Intersecting official grid with saved project zone…")
            self.mtn25_worker = MTN25Worker(
                source, BoundingBox(*zone.bounds), output, layer.strip() or None, self
            )
            self.mtn25_worker.finished_discovery.connect(self.mtn25_discovery_finished)
            self.mtn25_worker.finished.connect(lambda: self.mtn_grid_button.setEnabled(True))
            self.mtn25_worker.start()

        def mtn25_discovery_finished(self, result, error) -> None:
            if error:
                self.mtn_output.append(f"MTN25 discovery failed: {error}")
                return
            self.mtn_output.append(
                f"Intersecting sheets: {len(result.sheets)}\n"
                f"GeoJSON: {result.output}\nManifest: {result.manifest}\n"
                f"SHA-256: {result.sha256}\n"
                "The source grid is unchanged. Sheet numbers and names come from CNIG attributes."
            )

        def run_catastro_inspection(self) -> None:
            if self.catastro_worker is not None and self.catastro_worker.isRunning():
                return
            theme = self.catastro_theme.currentData()
            self.catastro_output.setPlainText(
                f"Contacting official Catastro INSPIRE WFS GetCapabilities ({theme})…"
            )
            self.catastro_worker = CatastroWFSWorker(theme, self)
            self.catastro_worker.finished_inspection.connect(self.catastro_inspection_finished)
            self.catastro_worker.start()

        def catastro_inspection_finished(self, result: object, error: object) -> None:
            if error:
                self.catastro_output.setPlainText(f"Catastro WFS inspection failed: {error}")
                return
            lines = [
                f"Theme: {result.theme}",
                f"Service: {result.title or 'title not supplied'}",
                f"Endpoint: {result.endpoint}",
                f"WFS version: {result.version or 'not supplied'}",
                f"Advertised feature types: {len(result.feature_types)}",
            ]
            lines.extend(f"• {item.name} — {item.title}" for item in result.feature_types)
            lines.append("Operations: " + (", ".join(result.operations) or "not supplied"))
            lines.append("Output formats: " + (", ".join(result.output_formats) or "not supplied"))
            lines.append(
                "Metadata discovery only: no features were downloaded and no coverage "
                "claim is made for any saved project zone."
            )
            self.catastro_output.setPlainText("\n".join(lines))

        def refresh_zones(self) -> None:
            try:
                records = self.registry.list()
            except ValueError as exc:
                QMessageBox.critical(self, "Zone registry error", str(exc))
                return
            self.zone_table.setRowCount(len(records))
            for row, zone in enumerate(records):
                values = (zone.zone_id, zone.name,
                          ", ".join(str(v) for v in zone.bounds), zone.status, zone.updated_at)
                for col, value in enumerate(values):
                    self.zone_table.setItem(row, col, QTableWidgetItem(value))

        def add_zone(self) -> None:
            zone_id, ok = QInputDialog.getText(self, "Zone ID", "Stable ID (e.g. azabal-core):")
            if not ok or not zone_id.strip():
                return
            name, ok = QInputDialog.getText(self, "Zone name", "Human-readable name:")
            if not ok or not name.strip():
                return
            raw, ok = QInputDialog.getText(
                self, "WGS84 bounds", "Enter west,south,east,north (decimal degrees):",
                text="-6.32,40.28,-6.28,40.32",
            )
            if not ok:
                return
            try:
                bounds = tuple(float(part.strip()) for part in raw.split(","))
                if len(bounds) != 4:
                    raise ValueError("Enter exactly four comma-separated numbers.")
                self.registry.upsert(ZoneRecord(zone_id.strip(), name.strip(), bounds))
                self.refresh_zones()
                self.zone_message.setText(f"Saved zone '{zone_id.strip()}'. Other zones were preserved.")
                self.refresh_osm_zones()
                self.refresh_catastro_zones()
            except (ValueError, OSError) as exc:
                QMessageBox.warning(self, "Invalid zone", str(exc))

        def choose_file(self) -> None:
            name, _ = QFileDialog.getOpenFileName(self, "Select GeoJSON", "", "GeoJSON (*.geojson *.json)")
            if name:
                self.selected_file = Path(name)
                self.status.setText(f"Selected: {self.selected_file}")

        def validate_file(self) -> None:
            if self.selected_file is None:
                QMessageBox.information(self, "EarthDetail", "Choose a GeoJSON file first.")
                return
            try:
                self.report_text = render_report(
                    validate_geojson(load_geojson(self.selected_file)), str(self.selected_file)
                )
                self.output.setPlainText(self.report_text)
                self.status.setText("Validation complete. The source file was not modified.")
            except (OSError, ValueError) as exc:
                QMessageBox.critical(self, "Validation failed", str(exc))

        def save_report(self) -> None:
            if not self.report_text:
                QMessageBox.information(self, "EarthDetail", "Run validation before saving a report.")
                return
            name, _ = QFileDialog.getSaveFileName(self, "Save report", "earthdetail-report.md", "Markdown (*.md)")
            if name:
                try:
                    Path(name).write_text(self.report_text, encoding="utf-8")
                except OSError as exc:
                    QMessageBox.critical(self, "Could not save report", str(exc))
                    return
                self.status.setText(f"Report saved: {name}")

        def check_updates_automatically(self) -> None:
            if self.update_worker is not None and self.update_worker.isRunning():
                return
            if self.download_worker is not None and self.download_worker.isRunning():
                return
            self.update_button.setEnabled(False)
            self.update_worker = UpdateCheckWorker(self)
            self.update_worker.finished_check.connect(self.update_check_finished)
            self.update_worker.finished.connect(lambda: self.update_button.setEnabled(True))
            self.update_worker.start()

        def update_check_finished(self, release: object, error: object) -> None:
            if error:
                self.status.setText("Automatic update check unavailable; retry manually.")
                return
            if release is None:
                self.status.setText("EarthDetail is up to date.")
                return
            self.available_release = release
            answer = QMessageBox.question(
                self, "EarthDetail update available",
                f"EarthDetail {release['version']} is available. Download and verify it now?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if answer == QMessageBox.StandardButton.Yes:
                self.download_update()

        def check_updates_manually(self) -> None:
            if not getattr(sys, "frozen", False):
                QMessageBox.information(
                    self, "EarthDetail updates",
                    "The in-app updater is available in the packaged Windows executable.",
                )
                return
            self.status.setText("Checking the latest stable release…")
            self.check_updates_automatically()

        def download_update(self) -> None:
            if self.available_release is None:
                return
            self.update_button.setEnabled(False)
            self.status.setText(f"Downloading EarthDetail {self.available_release['version']}…")
            self.download_worker = UpdateDownloadWorker(self.available_release, self)
            self.download_worker.finished_download.connect(self.download_finished)
            self.download_worker.finished.connect(lambda: self.update_button.setEnabled(True))
            self.download_worker.start()

        def download_finished(self, path: object, error: object) -> None:
            if error:
                self.status.setText("Update download failed.")
                QMessageBox.warning(self, "EarthDetail update", str(error))
                return
            self.status.setText("Update downloaded and verified.")
            QMessageBox.information(
                self, "Update ready",
                "The new version has been downloaded and its SHA-256 verified.\n\n"
                "Close EarthDetail and open it again using your usual shortcut. "
                "It will start the new version automatically.\n\n"
                f"Staged file: {path}",
            )

    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
