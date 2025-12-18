$ErrorActionPreference = "Stop"

# Build Windows executable using PyInstaller
# Run from this folder.

python -m pip install --upgrade pip
python -m pip install -r requirements.txt

pyinstaller --noconfirm --clean --name "DataVisualizer" --windowed --onefile `
  --hidden-import PySide6.QtWebEngineCore `
  --hidden-import PySide6.QtWebEngineWidgets `
  --hidden-import PySide6.QtWebChannel `
  --hidden-import plotly `
  main.py

Write-Host "\nBuild finished. Your exe should be in: .\dist\DataVisualizer.exe"
