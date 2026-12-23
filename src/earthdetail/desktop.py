"""Optional PySide6 desktop interface for local GeoJSON validation."""

from __future__ import annotations

import sys
from pathlib import Path

from earthdetail.geojson import load_geojson, validate_geojson
from earthdetail.report import render_report


def main() -> int:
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
            self.setWindowTitle("EarthDetail")
            self.resize(820, 560)
            self.selected_file: Path | None = None
            self.status = QLabel("Choose a GeoJSON file to run a local, read-only validation.")
            self.output = QTextEdit()
            self.output.setReadOnly(True)
            choose = QPushButton("Choose GeoJSON…")
            run = QPushButton("Validate selected file")
            save = QPushButton("Save report…")
            choose.clicked.connect(self.choose_file)
            run.clicked.connect(self.validate_file)
            save.clicked.connect(self.save_report)
            layout = QVBoxLayout()
            layout.addWidget(self.status)
            layout.addWidget(choose)
            layout.addWidget(run)
            layout.addWidget(save)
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

    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
