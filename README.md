# Data Visualizer (PySide6)

Desktop data visualizer built with **PySide6 + pandas**.

- Upload **CSV / Excel / JSON**
- Preview data in a sortable table
- Create charts (Bar / Line / Scatter)
- Works on **WSL/Linux** using a **Matplotlib fallback** when QtWebEngine isn’t available

## Project location

`C:\Users\moemu\CascadeProjects\data_viz_desktop_pyinstaller`

## Requirements

- Python 3.10+ recommended
- pip

## Setup (recommended: virtual environment)

### Windows (PowerShell)

From `C:\Users\moemu\CascadeProjects\data_viz_desktop_pyinstaller`:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Run:

```powershell
python main.py
```

### WSL / Linux

From `/mnt/c/Users/moemu/CascadeProjects/data_viz_desktop_pyinstaller`:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Run:

```bash
python main.py
```

## How to use

- Click **Load sample** to quickly test everything.
- Click **Upload file** to open:
  - `.csv`, `.txt`
  - `.xlsx`, `.xls`
  - `.json`
- Choose:
  - Chart type (Bar / Line / Scatter)
  - X column
  - Y column
  - Optional color column
  - For Bar charts: aggregation (sum / mean / count)
- Click **Render chart**.

## Chart rendering notes

This app supports two chart rendering backends:

- **QtWebEngine (Plotly, interactive)**
  - Used when `PySide6.QtWebEngineWidgets` is importable.
  - If available, Plotly charts render inside an embedded browser.

- **Matplotlib fallback (non-interactive, reliable)**
  - Automatically used if QtWebEngine isn’t available (common on WSL).

### Troubleshooting charts on WSL

If the app window opens but charts don’t show or WebEngine crashes, you can rely on the Matplotlib fallback.

To ensure the fallback is available:

```bash
source .venv/bin/activate
python -c "import matplotlib; print(matplotlib.__version__)"
```

Also make sure your WSL can display GUI apps:

```bash
echo $DISPLAY
```

- On Windows 11 with WSLg, this is usually configured automatically.
- On Windows 10, you may need an X server.

## Files

- `main.py` — application code
- `requirements.txt` — Python dependencies
- `build.ps1` — PyInstaller build script (Windows)

## Notes about building an .exe

PyInstaller builds for the OS you run it on.

- Run builds on **Windows** to produce a Windows `.exe`.
- Building inside WSL produces a Linux binary.

## License

Add a license file before publishing if you want explicit usage permissions.
