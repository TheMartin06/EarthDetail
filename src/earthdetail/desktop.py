""""Optional PySide6 desktop interface for local GeoJSON validation and updates."""
from __future__ import annotations

import sys
from pathlib import Path

from earthdetail.geojson import load_geojson, validate_geojson
from earthdetail.report import render_report
from earthdetail.updater import (
    UpdateError,
    check_latest_release,
    current_version,
    download_and_stage,
    maybe_handoff,
)


def main() -> int:
    if maybe_handoff():
        return 0
    try:
        from PySide6.QtCore import QThread, QTimer, Signal
        from PySide6.QtWidgets import (
            QApplication,
            QFileDialog,
            QLabel,
            QMainWindow,
            QMessageBox,
            QPushButton,
            QTextEdit,
            QVBoxLayout,
            QWidget,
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

    class MainWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle(f"EarthDetail {current_version()}")
            self.resize(820, 560)
            self.selected_file: Path | None = None
            self.available_release: dict | None = None
            self.update_worker: UpdateCheckWorker | None = None
            self.download_worker: UpdateDownloadWorker | None = None
            self.status = QLabel("Choose a GeoJSON file to run a local, read-only validation.")
            self.output = QTextEdit()
            self.output.setReadOnly(True)
            choose = QPushButton("Choose GeoJSON…")
            run = QPushButton("Validate selected file")
            save = QPushButton("Save report…")
            self.update_button = QPushButton("Check for updates")
            choose.clicked.connect(self.choose_file)
            run.clicked.connect(self.validate_file)
            save.clicked.connect(self.save_report)
            self.update_button.clicked.connect(self.check_updates_manually)
            layout = QVBoxLayout()
            for widget in (self.status, choose, run, save, self.update_button, self.output):
                layout.addWidget(widget)
            root = QWidget()
            root.setLayout(layout)
            self.setCentralWidget(root)
            self.report_text = ""
            if getattr(sys, "frozen", False):
                QTimer.singleShot(1800, self.check_updates_automatically)

        def choose_file(self) -> None:
            name, _ = QFileDialog.getOpenFileName(
                self, "Select GeoJSON", "", "GeoJSON (*.geojson *.json)"
            )
            if name:
                self.selected_file = Path(name)
                self.status.setText(f"Selected: {self.selected_file}")

        def validate_file(self) -> None:
            if self.selected_file is None:
                QMessageBox.information(self, "EarthDetail", "Choose a GeoJSON file first.")
                return
            try:
                payload = load_geojson(self.selected_file)
                self.report_text = render_report(
                    validate_geojson(payload), str(self.selected_file)
                )
                self.output.setPlainText(self.report_text)
                self.status.setText("Validation complete. The source file was not modified.")
            except (OSError, ValueError) as exc:
                QMessageBox.critical(self, "Validation failed", str(exc))

        def save_report(self) -> None:
            if not self.report_text:
                QMessageBox.information(
                    self, "EarthDetail", "Run validation before saving a report."
                )
                return
            name, _ = QFileDialog.getSaveFileName(
                self, "Save report", "earthdetail-report.md", "Markdown (*.md)"
            )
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
                self.status.setText(
                    "Automatic update check unavailable; retry from Check for updates."
                )
                return
            if release is None:
                self.status.setText("EarthDetail is up to date.")
                return
            self.available_release = release
            answer = QMessageBox.question(
                self,
                "EarthDetail update available",
                f"EarthDetail {release['version']} is available. Download and verify it now?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if answer == QMessageBox.StandardButton.Yes:
                self.download_update()

        def check_updates_manually(self) -> None:
            if not getattr(sys, "frozen", False):
                QMessageBox.information(
                    self,
                    "EarthDetail updates",
                    "The in-app updater is available in the packaged Windows executable.",
                )
                return
            self.status.setText("Checking the latest stable release…")
            self.check_updates_automatically()

        def download_update(self) -> None:
            if self.available_release is None:
                return
            self.update_button.setEnabled(False)
            self.status.setText(
                f"Downloading EarthDetail {self.available_release['version']}…"
            )
            self.download_worker = UpdateDownloadWorker(self.available_release, self)
            self.download_worker.finished_download.connect(self.download_finished)
            self.download_worker.finished.connect(
                lambda: self.update_button.setEnabled(True)
            )
            self.download_worker.start()

        def download_finished(self, path: object, error: object) -> None:
            if error:
                self.status.setText("Update download failed.")
                QMessageBox.warning(self, "EarthDetail update", str(error))
                return
            self.status.setText("Update downloaded and verified.")
            QMessageBox.information(
                self,
                "Update ready",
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
