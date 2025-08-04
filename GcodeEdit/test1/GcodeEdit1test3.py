import sys
import re
from PyQt5.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout, QPushButton,
    QLabel, QTextEdit, QFileDialog, QComboBox, QStatusBar, QFrame
)
from PyQt5.QtGui import QTextCursor, QColor, QPalette
from PyQt5.QtCore import Qt, QThread, pyqtSignal

class GCodeLoader(QThread):
    loaded = pyqtSignal(str)

    def __init__(self, filename):
        super().__init__()
        self.filename = filename

    def run(self):
        with open(self.filename, 'r', encoding='utf-8', errors='ignore') as f:
            gcode = f.read()
        self.loaded.emit(gcode)

class GCodeViewer(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("G-code Resume Helper")
        self.resize(900, 600)
        self.current_file = None  # Track current file path
        self.init_ui()
        self.layer_positions = []

    def init_ui(self):
        # Set a light color palette
        palette = QPalette()
        palette.setColor(QPalette.Window, QColor("#f5f7fa"))
        palette.setColor(QPalette.Base, QColor("#ffffff"))
        palette.setColor(QPalette.AlternateBase, QColor("#e3f2fd"))
        palette.setColor(QPalette.Button, QColor("#e1f5fe"))
        palette.setColor(QPalette.ButtonText, QColor("#0277bd"))
        palette.setColor(QPalette.Text, QColor("#263238"))
        palette.setColor(QPalette.Highlight, QColor("#b3e5fc"))
        palette.setColor(QPalette.HighlightedText, QColor("#01579b"))
        self.setPalette(palette)

        main_layout = QVBoxLayout(self)
        content_layout = QHBoxLayout()

        # Left panel (40%)
        left_panel = QVBoxLayout()
        self.open_btn = QPushButton("Open G-code")
        self.open_btn.clicked.connect(self.open_gcode)
        self.file_label = QLabel("No file loaded")
        self.info_label = QLabel("Print time: \nFilament used: ")
        left_panel.addWidget(self.open_btn)
        left_panel.addWidget(self.file_label)
        left_panel.addWidget(self.info_label)

        # Layer dropdown
        self.layer_label = QLabel("Layers:")
        self.layer_combo = QComboBox()
        self.layer_combo.currentIndexChanged.connect(self.goto_layer)
        left_panel.addWidget(self.layer_label)
        left_panel.addWidget(self.layer_combo)
        left_panel.addStretch()

        # Save buttons at the bottom
        self.save_btn = QPushButton("Save")
        self.save_btn.clicked.connect(self.save_gcode)
        self.saveas_btn = QPushButton("Save As")
        self.saveas_btn.clicked.connect(self.saveas_gcode)
        left_panel.addWidget(self.save_btn)
        left_panel.addWidget(self.saveas_btn)

        # Right panel (60%)
        self.gcode_view = QTextEdit()
        self.gcode_view.setReadOnly(False)  # Allow editing
        self.gcode_view.setStyleSheet("background-color: #ffffff; color: #263238; font-family: Consolas, monospace;")

        # Add to main layout
        content_layout.addLayout(left_panel, 2)
        content_layout.addWidget(self.gcode_view, 3)

        # Status bar at the bottom
        self.status_bar = QStatusBar()
        self.status_bar.setStyleSheet("background-color: #e1f5fe; color: #0277bd;")
        # self.status_bar.showMessage("Welcome to EMPTspace G-code Editor")
        self.status_bar.showMessage("G-code Editor")

        # Company name on the right side of the status bar
        # company_label = QLabel("EMPTspace")
        company_label = QLabel("")
        company_label.setStyleSheet("color: #01579b; font-weight: bold;")
        self.status_bar.addPermanentWidget(company_label)

        # Add layouts to main layout
        main_layout.addLayout(content_layout)
        main_layout.addWidget(self.status_bar)

    def open_gcode(self):
        fname, _ = QFileDialog.getOpenFileName(
            self, "Open G-code", "", "G-code Files (*.gcode *.txt)"
        )
        if fname:
            self.current_file = fname
            self.file_label.setText(f"File: {fname.split('/')[-1]}")
            self.gcode_view.setPlainText("Loading...")
            self.layer_combo.clear()
            self.layer_combo.setEnabled(False)
            self.info_label.setText("Print time: \nFilament used: ")
            self.status_bar.showMessage("Loading file...")
            self.loader_thread = GCodeLoader(fname)
            self.loader_thread.loaded.connect(self.on_gcode_loaded)
            self.loader_thread.start()

    def on_gcode_loaded(self, gcode):
        self.gcode_view.setPlainText(gcode)
        self.update_info(gcode)
        self.populate_layers(gcode)
        self.status_bar.showMessage("File loaded successfully.", 3000)

    def update_info(self, gcode):
        # Simple parsing for print time and filament used (look for comments)
        time_match = re.search(r';\s*TIME:\s*(\d+)', gcode)
        filament_match = re.search(r';\s*Filament used:\s*([\d\.]+)\s*m', gcode)
        time_str = f"{int(time_match.group(1)) // 60} min" if time_match else "Unknown"
        filament_str = f"{filament_match.group(1)} m" if filament_match else "Unknown"
        self.info_label.setText(f"Print time: {time_str}\nFilament used: {filament_str}")

    def populate_layers(self, gcode):
        # Find all layer change comments, but ignore ";Layer height:"
        self.layer_combo.clear()
        self.layer_positions = []
        lines = gcode.splitlines()
        for idx, line in enumerate(lines):
            # Ignore lines like ";Layer height: 0.2"
            if re.match(r';\s*Layer height:', line, re.IGNORECASE):
                continue
            # Match actual layer change comments
            if (
                re.match(r';\s*LAYER[:\s]', line, re.IGNORECASE)
                or re.match(r';\s*LAYER_CHANGE', line, re.IGNORECASE)
                or re.match(r';\s*layer\s', line, re.IGNORECASE)
            ):
                self.layer_combo.addItem(f"Layer {len(self.layer_positions)}")
                pos = self._line_to_position(gcode, idx)
                self.layer_positions.append(pos)
        if self.layer_combo.count() == 0:
            self.layer_combo.addItem("No layers found")
            self.layer_combo.setEnabled(False)
        else:
            self.layer_combo.setEnabled(True)

    def _line_to_position(self, gcode, line_number):
        # Helper: get character position at start of line_number
        lines = gcode.splitlines(keepends=True)
        return sum(len(lines[i]) for i in range(line_number))

    def goto_layer(self, index):
        if not self.layer_positions or index < 0 or index >= len(self.layer_positions):
            self.gcode_view.setExtraSelections([])  # Clear highlights
            return
        cursor = self.gcode_view.textCursor()
        cursor.setPosition(self.layer_positions[index])
        self.gcode_view.setTextCursor(cursor)
        self.gcode_view.setFocus()

        # Highlight the layer line
        gcode = self.gcode_view.toPlainText()
        start = self.layer_positions[index]
        end = gcode.find('\n', start)
        if end == -1:
            end = len(gcode)
        selection = QTextEdit.ExtraSelection()
        selection.cursor = self.gcode_view.textCursor()
        selection.cursor.setPosition(start)
        selection.cursor.setPosition(end, QTextCursor.KeepAnchor)
        selection.format.setBackground(QColor("#b3e5fc"))  # Lighter blue
        self.gcode_view.setExtraSelections([selection])

    def save_gcode(self):
        if self.current_file:
            with open(self.current_file, 'w', encoding='utf-8') as f:
                f.write(self.gcode_view.toPlainText())
            self.file_label.setText(f"Saved: {self.current_file.split('/')[-1]}")
            self.status_bar.showMessage("File saved.", 3000)
        else:
            self.saveas_gcode()

    def saveas_gcode(self):
        fname, _ = QFileDialog.getSaveFileName(
            self, "Save G-code As", "", "G-code Files (*.gcode *.txt)"
        )
        if fname:
            with open(fname, 'w', encoding='utf-8') as f:
                f.write(self.gcode_view.toPlainText())
            self.current_file = fname
            self.file_label.setText(f"Saved: {fname.split('/')[-1]}")
            self.status_bar.showMessage("File saved as new file.", 3000)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    viewer = GCodeViewer()
    viewer.show()
    sys.exit(app.exec_())