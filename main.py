import os
import sys
import tempfile
from dataclasses import dataclass
from typing import Any, Optional


if sys.platform.startswith("linux"):
    is_wsl = bool(os.environ.get("WSL_DISTRO_NAME"))
    is_root = bool(getattr(os, "geteuid", lambda: -1)() == 0)
    if is_wsl or is_root:
        os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
        existing_flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
        extra_flags = "--no-sandbox --disable-gpu"
        if extra_flags not in existing_flags:
            os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (existing_flags + " " + extra_flags).strip()

if sys.platform.startswith("win"):
    existing_flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    extra_flags = "--disable-gpu"
    if existing_flags and extra_flags in existing_flags:
        pass
    elif existing_flags:
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (existing_flags + " " + extra_flags).strip()
    else:
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = extra_flags

import pandas as pd
import plotly.express as px
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QUrl
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableView,
    QVBoxLayout,
    QWidget,
)

try:
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure

    HAS_MPL = True
except Exception:
    FigureCanvas = None  # type: ignore
    Figure = None  # type: ignore
    HAS_MPL = False

try:
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings, QtWebEngine

    HAS_WEBENGINE = True
except Exception:
    QWebEngineView = None  # type: ignore
    QWebEnginePage = None  # type: ignore
    QWebEngineSettings = None  # type: ignore
    QtWebEngine = None  # type: ignore
    HAS_WEBENGINE = False


if HAS_WEBENGINE:
    class DebugWebEnginePage(QWebEnginePage):
        def javaScriptConsoleMessage(self, level, message, line_number, source_id):
            try:
                print(f"[QtWebEngine][JS] {source_id}:{line_number} {message}")
            except Exception:
                pass

        def renderProcessTerminated(self, termination_status, exit_code):
            try:
                print(f"[QtWebEngine] renderProcessTerminated status={termination_status} exit_code={exit_code}")
            except Exception:
                pass
            super().renderProcessTerminated(termination_status, exit_code)


class MatplotlibChart(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.figure = Figure(figsize=(5, 4), dpi=100)
        self.canvas = FigureCanvas(self.figure)  # type: ignore
        layout.addWidget(self.canvas)

    def clear(self) -> None:
        self.figure.clear()
        self.canvas.draw_idle()

    def plot(self, df: pd.DataFrame, spec: "ChartSpec") -> None:
        self.figure.clear()
        ax = self.figure.add_subplot(111)

        x = spec.x
        y = spec.y
        if not x or not y:
            ax.text(0.5, 0.5, "Select X and Y columns", ha="center", va="center")
            self.canvas.draw_idle()
            return

        if spec.chart_type == "Bar":
            if spec.aggregation in ("sum", "mean"):
                if not _is_numeric(df[y]):
                    ax.text(0.5, 0.5, "For sum/mean, Y must be numeric", ha="center", va="center")
                    self.canvas.draw_idle()
                    return

                if spec.color:
                    group_cols = [x, spec.color]
                    agg_df = df.groupby(group_cols, dropna=False)[y].agg(spec.aggregation).reset_index()
                    for key, sub in agg_df.groupby(spec.color, dropna=False):
                        ax.bar(sub[x].astype(str), sub[y].values, label=str(key))
                    ax.legend(loc="best")
                else:
                    agg_df = df.groupby([x], dropna=False)[y].agg(spec.aggregation).reset_index()
                    ax.bar(agg_df[x].astype(str), agg_df[y].values)
                ax.set_ylabel(f"{spec.aggregation}({y})")
            else:
                if spec.color:
                    group_cols = [x, spec.color]
                    agg_df = df.groupby(group_cols, dropna=False).size().reset_index(name="count")
                    for key, sub in agg_df.groupby(spec.color, dropna=False):
                        ax.bar(sub[x].astype(str), sub["count"].values, label=str(key))
                    ax.legend(loc="best")
                else:
                    agg_df = df.groupby([x], dropna=False).size().reset_index(name="count")
                    ax.bar(agg_df[x].astype(str), agg_df["count"].values)
                ax.set_ylabel("count")

            ax.set_xlabel(x)
            ax.tick_params(axis="x", labelrotation=45)

        elif spec.chart_type == "Line":
            if spec.color:
                for key, sub in df.groupby(spec.color, dropna=False):
                    ax.plot(sub[x], sub[y], label=str(key))
                ax.legend(loc="best")
            else:
                ax.plot(df[x], df[y])
            ax.set_xlabel(x)
            ax.set_ylabel(y)

        else:
            if spec.color:
                for key, sub in df.groupby(spec.color, dropna=False):
                    ax.scatter(sub[x], sub[y], s=18, label=str(key), alpha=0.85)
                ax.legend(loc="best")
            else:
                ax.scatter(df[x], df[y], s=18, alpha=0.85)
            ax.set_xlabel(x)
            ax.set_ylabel(y)

        self.figure.tight_layout()
        self.canvas.draw_idle()


class PandasTableModel(QAbstractTableModel):
    def __init__(self, df: pd.DataFrame):
        super().__init__()
        self._df = df

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._df.index)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._df.columns)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid():
            return None

        if role in (Qt.DisplayRole, Qt.ToolTipRole):
            value = self._df.iat[index.row(), index.column()]
            if pd.isna(value):
                return ""
            return str(value)

        if role == Qt.TextAlignmentRole:
            return Qt.AlignVCenter | Qt.AlignLeft

        return None

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole) -> Any:
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            return str(self._df.columns[section])
        return str(self._df.index[section])


@dataclass
class ChartSpec:
    chart_type: str
    x: Optional[str]
    y: Optional[str]
    color: Optional[str]
    aggregation: str


def _read_dataset(path: str) -> pd.DataFrame:
    ext = os.path.splitext(path)[1].lower()

    if ext in (".csv", ".txt"):
        try:
            return pd.read_csv(path)
        except UnicodeDecodeError:
            return pd.read_csv(path, encoding="latin-1")

    if ext in (".xlsx", ".xls"):
        return pd.read_excel(path)

    if ext == ".json":
        try:
            return pd.read_json(path)
        except ValueError:
            return pd.read_json(path, lines=True)

    raise ValueError(f"Unsupported file type: {ext}")


def _is_numeric(series: pd.Series) -> bool:
    return pd.api.types.is_numeric_dtype(series)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Data Visualizer")
        self.resize(1240, 760)

        self._df: Optional[pd.DataFrame] = None
        self._tmp_dir = tempfile.TemporaryDirectory(prefix="data-viz-")

        self._build_menu()
        self._build_ui()
        self._set_empty_state()

    def closeEvent(self, event):
        try:
            self._tmp_dir.cleanup()
        except Exception:
            pass
        super().closeEvent(event)

    def _build_menu(self) -> None:
        open_action = QAction("Open…", self)
        open_action.triggered.connect(self.open_file)

        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self.close)

        file_menu = self.menuBar().addMenu("File")
        file_menu.addAction(open_action)
        file_menu.addSeparator()
        file_menu.addAction(exit_action)

        about_action = QAction("About", self)
        about_action.triggered.connect(self.show_about)

        help_menu = self.menuBar().addMenu("Help")
        help_menu.addAction(about_action)

    def _build_ui(self) -> None:
        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(12, 12, 12, 12)
        root_layout.setSpacing(10)

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)

        title = QLabel("Data Visualizer")
        title.setStyleSheet("font-size: 20px; font-weight: 600;")

        self.open_btn = QPushButton("Upload file")
        self.open_btn.clicked.connect(self.open_file)

        self.sample_btn = QPushButton("Load sample")
        self.sample_btn.clicked.connect(self.load_sample)

        header_layout.addWidget(title)
        header_layout.addStretch(1)
        header_layout.addWidget(self.sample_btn)
        header_layout.addWidget(self.open_btn)

        splitter = QSplitter()
        splitter.setOrientation(Qt.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)

        self.dataset_label = QLabel("")
        self.dataset_label.setStyleSheet("color: #555;")

        self.table = QTableView()
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.horizontalHeader().setStretchLastSection(True)

        left_layout.addWidget(self.dataset_label)
        left_layout.addWidget(self.table, 1)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)

        controls = QWidget()
        form = QFormLayout(controls)
        form.setContentsMargins(0, 0, 0, 0)

        self.chart_type = QComboBox()
        self.chart_type.addItems(["Bar", "Line", "Scatter"])

        self.x_col = QComboBox()
        self.y_col = QComboBox()
        self.color_col = QComboBox()
        self.color_col.addItem("(none)")

        self.agg = QComboBox()
        self.agg.addItems(["sum", "mean", "count"])

        form.addRow("Chart", self.chart_type)
        form.addRow("X axis", self.x_col)
        form.addRow("Y axis", self.y_col)
        form.addRow("Color", self.color_col)
        form.addRow("Aggregation (Bar)", self.agg)

        self.render_btn = QPushButton("Render chart")
        self.render_btn.clicked.connect(self.render_chart)

        if HAS_WEBENGINE:
            self.chart_view = QWebEngineView()
            try:
                self.chart_view.setPage(DebugWebEnginePage(self.chart_view))
            except Exception:
                pass
            try:
                settings = self.chart_view.settings()
                settings.setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, True)
                settings.setAttribute(QWebEngineSettings.LocalContentCanAccessFileUrls, True)
            except Exception:
                pass
            try:
                self.chart_view.loadFinished.connect(self._on_chart_load_finished)
            except Exception:
                pass
        elif HAS_MPL:
            self.chart_view = MatplotlibChart()
        else:
            self.chart_view = QLabel(
                "Chart preview requires either Qt WebEngine or Matplotlib.\n\nTry:\n- pip install PySide6-Addons\n- pip install matplotlib"
            )
            self.chart_view.setAlignment(Qt.AlignCenter)
            self.chart_view.setStyleSheet("color: #b00;")

        right_layout.addWidget(controls)
        right_layout.addWidget(self.render_btn)
        right_layout.addWidget(self.chart_view, 1)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)

        root_layout.addWidget(header)
        root_layout.addWidget(splitter, 1)

        self.setCentralWidget(root)

    def _set_empty_state(self) -> None:
        self.dataset_label.setText("No dataset loaded")
        self.table.setModel(None)
        self.x_col.clear()
        self.y_col.clear()
        self.color_col.clear()
        self.color_col.addItem("(none)")

        if HAS_WEBENGINE:
            self.chart_view.setHtml(
                """
                <html>
                  <head>
                    <meta charset='utf-8' />
                    <style>
                      body { font-family: -apple-system, Segoe UI, Roboto, Arial; padding: 20px; color: #222; }
                      .card { border: 1px solid #e5e7eb; border-radius: 12px; padding: 18px; background: #fff; }
                      h2 { margin: 0 0 8px; font-size: 18px; }
                      p { margin: 0; color: #555; line-height: 1.5; }
                    </style>
                  </head>
                  <body>
                    <div class='card'>
                      <h2>Upload a dataset to begin</h2>
                      <p>Supported: CSV, Excel (.xlsx/.xls), JSON</p>
                      <p>Then select chart type and axes to generate an interactive chart.</p>
                    </div>
                  </body>
                </html>
                """
            )
        elif HAS_MPL:
            try:
                self.chart_view.clear()  # type: ignore
            except Exception:
                pass

    def show_about(self) -> None:
        QMessageBox.information(
            self,
            "About",
            "Data Visualizer\n\nUpload a dataset and create interactive charts.\nBuilt with PySide6 + pandas + Plotly.",
        )

    def open_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open dataset",
            "",
            "Data files (*.csv *.txt *.xlsx *.xls *.json);;All files (*.*)",
        )
        if not path:
            return
        self.load_dataset(path)

    def load_sample(self) -> None:
        df = pd.DataFrame(
            {
                "Region": ["East", "East", "West", "West", "North", "South", "South", "North"],
                "Product": ["A", "B", "A", "C", "B", "A", "C", "C"],
                "Month": ["Jan", "Feb", "Jan", "Feb", "Jan", "Feb", "Mar", "Mar"],
                "Sales": [1200, 900, 1500, 700, 1100, 1600, 400, 800],
                "Units": [12, 9, 15, 7, 11, 16, 4, 8],
            }
        )
        self._df = df
        self._apply_df(df, label="Sample dataset")

    def load_dataset(self, path: str) -> None:
        try:
            df = _read_dataset(path)
        except Exception as e:
            QMessageBox.critical(self, "Failed to load", str(e))
            return

        if df is None or df.empty:
            QMessageBox.warning(self, "Empty dataset", "The selected file produced an empty dataset.")
            return

        self._df = df
        base = os.path.basename(path)
        self._apply_df(df, label=base)

    def _apply_df(self, df: pd.DataFrame, label: str) -> None:
        self.dataset_label.setText(f"Loaded: {label} — {len(df):,} rows × {len(df.columns):,} columns")
        model = PandasTableModel(df)
        self.table.setModel(model)

        columns = [str(c) for c in df.columns]

        self.x_col.clear()
        self.y_col.clear()
        self.color_col.clear()
        self.color_col.addItem("(none)")

        self.x_col.addItems(columns)
        self.y_col.addItems(columns)
        self.color_col.addItems(columns)

        numeric_cols = [c for c in columns if _is_numeric(df[c])]
        if numeric_cols:
            self.y_col.setCurrentText(numeric_cols[0])

        if len(columns) > 1:
            self.x_col.setCurrentText(columns[0])

        self.render_chart()

    def _current_spec(self) -> ChartSpec:
        chart_type = self.chart_type.currentText()
        x = self.x_col.currentText().strip() if self.x_col.currentText() else None
        y = self.y_col.currentText().strip() if self.y_col.currentText() else None

        color = self.color_col.currentText().strip() if self.color_col.currentText() else None
        if color == "(none)":
            color = None

        aggregation = self.agg.currentText()
        return ChartSpec(chart_type=chart_type, x=x, y=y, color=color, aggregation=aggregation)

    def _on_chart_load_finished(self, ok: bool) -> None:
        if ok:
            self.statusBar().clearMessage()
            return
        self.statusBar().showMessage(
            "Chart failed to load. If you are on WSL/Linux, ensure QtWebEngine is installed and sandbox is disabled.",
            15000,
        )

    def render_chart(self) -> None:
        if not HAS_WEBENGINE:
            if self._df is None or self._df.empty:
                self._set_empty_state()
                return
            if HAS_MPL:
                try:
                    spec = self._current_spec()
                    self.chart_view.plot(self._df, spec)  # type: ignore
                except Exception as e:
                    QMessageBox.critical(self, "Chart error", str(e))
            return

        if self._df is None or self._df.empty:
            self._set_empty_state()
            return

        spec = self._current_spec()
        df = self._df.copy()

        if not spec.x or spec.x not in df.columns:
            QMessageBox.warning(self, "Chart", "Please select a valid X column.")
            return
        if not spec.y or spec.y not in df.columns:
            QMessageBox.warning(self, "Chart", "Please select a valid Y column.")
            return

        try:
            if spec.chart_type == "Bar":
                if spec.aggregation in ("sum", "mean"):
                    if not _is_numeric(df[spec.y]):
                        QMessageBox.warning(self, "Chart", "For sum/mean, Y must be numeric.")
                        return
                    group_cols = [spec.x] + ([spec.color] if spec.color else [])
                    agg_df = (
                        df.groupby(group_cols, dropna=False)[spec.y]
                        .agg(spec.aggregation)
                        .reset_index()
                        .rename(columns={spec.y: f"{spec.aggregation}({spec.y})"})
                    )
                    y_col = f"{spec.aggregation}({spec.y})"
                    fig = px.bar(agg_df, x=spec.x, y=y_col, color=spec.color)
                else:
                    group_cols = [spec.x] + ([spec.color] if spec.color else [])
                    agg_df = df.groupby(group_cols, dropna=False).size().reset_index(name="count")
                    fig = px.bar(agg_df, x=spec.x, y="count", color=spec.color)

            elif spec.chart_type == "Line":
                fig = px.line(df, x=spec.x, y=spec.y, color=spec.color)

            else:
                fig = px.scatter(df, x=spec.x, y=spec.y, color=spec.color)

            fig.update_layout(
                margin=dict(l=20, r=20, t=35, b=20),
                template="plotly_white",
                font=dict(family="Segoe UI, Arial"),
            )

            html = fig.to_html(include_plotlyjs="inline", full_html=False)
            shell = f"""
            <html>
              <head>
                <meta charset='utf-8' />
                <style>
                  html, body {{ height: 100%; margin: 0; background: #fff; }}
                  .wrap {{ height: 100%; padding: 8px; box-sizing: border-box; }}
                  .card {{ height: 100%; border: 1px solid #e5e7eb; border-radius: 12px; overflow: hidden; }}
                </style>
              </head>
              <body>
                <div class='wrap'>
                  <div class='card'>
                    {html}
                  </div>
                </div>
              </body>
            </html>
            """
            base_url = QUrl.fromLocalFile(self._tmp_dir.name + os.sep)
            self.chart_view.setHtml(shell, base_url)

        except Exception as e:
            QMessageBox.critical(self, "Chart error", str(e))


def main() -> int:
    if HAS_WEBENGINE:
        try:
            QtWebEngine.initialize()
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName("Data Visualizer")

    w = MainWindow()
    w.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
