"""Optional PySide6 desktop interface for local GeoJSON validation and updates."""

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
        from PySide6.QtWidgets import (
            QApplication, QFileDialog, QLabel, QMainWindow, QMessageBox,
            QPushButton, QTextEdit, QVBoxLayout, QWidget,
        )
    except ImportError:
        print("Desktop UI requires the optional dependency: pip install -e '.[desktop]'")
        return 2

    class MainWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle(f"EarthDetail {current_version()}")
            self.resize(820, 560)
            self.selected_file: Path | None = None
            self.status = QLabel("Choose a GeoJSON file to run a local, read-only validation.")
            self.output = QTextEdit()
            self.output.setReadOnly(True)
            choose = QPushButton("Choose GeoJSON…")
            run = QPushButton("Validate selected file")
            save = QPushButton("Save report…")
            update = QPushButton("Check for updates")
            choose.clicked.connect(self.choose_file)
            run.clicked.connect(self.validate_file)
            save.clicked.connect(self.save_report)
            update.clicked.connect(self.check_updates)
            layout = QVBoxLayout()
            layout.addWidget(self.status)
            layout.addWidget(choose)
            layout.addWidget(run)
            layout.addWidget(save)
            layout.addWidget(update)
            layout.addWidget(self.output)
            root = QWidget()
            root.setLayout(layout)
            self.setCentralWidget(root)
            self.report_text = ""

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
                payload = load_geojson(self.selected_file)
                self.report_text = render_report(validate_geojson(payload), str(self.selected_file))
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
                Path(name).write_text(self.report_text, encoding="utf-8")
                self.status.setText(f"Report saved: {name}")

        def check_updates(self) -> None:
            if not getattr(sys, "frozen", False):
                QMessageBox.information(
                    self, "EarthDetail updates",
                    "The in-app updater is available in the packaged Windows executable, not in source mode.",
                )
                return
            self.status.setText("Checking the latest stable release…")
            QApplication.processEvents()
            try:
                release = check_latest_release()
                if release is None:
                    self.status.setText("EarthDetail is up to date.")
                    QMessageBox.information(self, "EarthDetail updates", "You already have the latest stable version.")
                    return
                answer = QMessageBox.question(
                    self, "Update available",
                    f"EarthDetail {release['version']} is available. Download and verify it now?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    self.status.setText("Update postponed.")
                    return
                self.status.setText(f"Downloading EarthDetail {release['version']}…")
                QApplication.processEvents()
                path = download_and_stage(release)
                self.status.setText(f"Update {release['version']} downloaded and verified.")
                QMessageBox.information(
                    self, "Update ready",
                    f"The new version has been downloaded and its SHA-256 verified.\n\n"
                    f"Close EarthDetail and open it again using your usual shortcut. "
                    f"It will start the new version automatically.\n\nStaged file: {path}",
                )
            except UpdateError as exc:
                self.status.setText("Update check failed.")
                QMessageBox.warning(self, "EarthDetail update", str(exc))


    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
