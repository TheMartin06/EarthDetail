$ErrorActionPreference = "Stop"
py -3.11 -m venv .venv-build
.\.venv-build\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[desktop]" pyinstaller
pyinstaller --noconfirm --clean --windowed --name EarthDetail --collect-all PySide6 src/earthdetail/desktop.py
Write-Host "Build complete: dist\EarthDetail\EarthDetail.exe"
