# ------------------------------------------------------------------------------
# G-code Resume Helper - Editor and Optimizer
#
# Developer: Kezin B. Wilson
# Organization: Axlton Bionics / EMPTspace
# Contact: kezinbwilson@gmail.com
#
# Description:
#   A PyQt5-based G-code editor with support for previewing, editing, and 
#   removing layer ranges from 3D print files. Designed to assist in quick 
#   modifications of slicing outputs.
#
# Key Features:
#   - Light/Dark theme toggle
#   - G-code file loader with async threading
#   - Print statistics preview (time, filament, volume, printer, slicer, etc.)
#   - Layer navigation with dropdown selection
#   - Select and remove a range of layers
#   - Undo functionality for layer deletion
#   - Save and Save As options
#   - Material and printer setting extraction
#   - G-code statistics panel (total lines, moves)
#   - Recent file tracking (planned)
#
# Last Modified: August 4, 2025
# ------------------------------------------------------------------------------

import sys
import re
from PyQt5.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout, QPushButton,
    QLabel, QTextEdit, QFileDialog, QComboBox, QStatusBar, QFrame,QCheckBox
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
        self.resize(1200, 900)
        self.current_file = None  # Track current file path
        self.init_ui()
        self.layer_positions = []
        self.toggle_theme()
        self.gcode_backup = None  # Used for undo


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
        self.theme_toggle = QPushButton("🌙")
        # self.theme_toggle = QPushButton("☀️")
        self.theme_toggle.setStyleSheet("""
                font-size: 14px;
                font-family: 'Segoe UI';
                color: #ffffff;
                background-color: #dddddd;
                border-radius: 20px;
                min-width: 40px;
                min-height: 40px;
                max-width: 40px;
                max-height: 40px;
            """)
        self.theme_toggle.clicked.connect(self.toggle_theme)
        left_panel.addWidget(self.theme_toggle)

        self.open_btn = QPushButton("Open G-code")
        self.open_btn.setStyleSheet("""
                font-size: 14px;
                border: 2px solid #dddddd;
                border-radius: 10px;
                min-width: 40px;
                min-height: 40px;
                max-width: 150px;
                max-height: 40px;
            """)
        self.open_btn.clicked.connect(self.open_gcode)
        
        self.file_label = QLabel("No file loaded")
        self.file_label.setStyleSheet("font-size: 14px; font-family : 'Segoe UI', sans-serif; color: #0277bd;")

        self.info_label = QLabel("Print time: \nFilament used: ")
        self.info_label.setStyleSheet("font-size: 14px;font-family : 'Segoe UI', sans-serif; color: #0277bd;")

        left_panel.addWidget(self.open_btn)
        left_panel.addWidget(self.file_label)
        left_panel.addWidget(self.info_label)

        # Layer dropdown
        self.layer_label = QLabel("Go to Layers:")
        self.layer_label.setStyleSheet("font-size: 14px;font-family : 'Segoe UI', sans-serif; color: #0277bd;")
        
        self.layer_combo = QComboBox()
        self.layer_combo.setMaxVisibleItems(15)

        self.layer_combo.setStyleSheet("""
                font-size: 14px;
                border: 2px solid #ddd;
                border-radius: 5px;
            """)
        self.layer_combo.currentIndexChanged.connect(self.goto_layer)

        
        left_panel.addWidget(self.layer_label)
        left_panel.addWidget(self.layer_combo)
        
        # Add checkbox below the dropdown
        self.set_range_checkbox = QCheckBox("Set range to remove")
        self.set_range_checkbox.setStyleSheet("""
            font-size: 14px;
            color: #0277bd;
            font-family: 'Segoe UI';
        """)
        self.set_range_checkbox.setChecked(False)  # default unchecked
        left_panel.addWidget(self.set_range_checkbox)
        
        # "From:" label and dropdown
        self.from_label = QLabel("From:")
        self.from_label.setStyleSheet("font-size: 14px; color: #0277bd; font-family: 'Segoe UI';")
        self.from_dropdown = QComboBox()
        self.from_dropdown.setStyleSheet("font-size: 14px; border: 2px solid #ddd; border-radius: 5px;")
        self.from_dropdown.setMaxVisibleItems(15)
        self.from_dropdown.currentIndexChanged.connect(self.update_to_dropdown)

        # "To:" label and dropdown
        self.to_label = QLabel("To:")
        self.to_label.setStyleSheet("font-size: 14px; color: #0277bd; font-family: 'Segoe UI';")
        self.to_dropdown = QComboBox()
        self.to_dropdown.setStyleSheet("font-size: 14px; border: 2px solid #ddd; border-radius: 5px;")
        self.to_dropdown.setMaxVisibleItems(15)

        # Initially hide them
        self.from_label.hide()
        self.from_dropdown.hide()
        self.to_label.hide()
        self.to_dropdown.hide()

        # Add to layout
        left_panel.addWidget(self.from_label)
        left_panel.addWidget(self.from_dropdown)
        left_panel.addWidget(self.to_label)
        left_panel.addWidget(self.to_dropdown)

        self.set_range_checkbox.stateChanged.connect(self.toggle_range_widgets)
        
        # Remove Layers Button
        self.remove_layers_btn = QPushButton("Remove Layers")
        self.remove_layers_btn.setStyleSheet("""
            font-size: 14px;
            color: #ffffff;
            background-color: #d32f2f;
            border: 2px solid #b71c1c;
            border-radius: 10px;
            min-width: 160px;
            min-height: 30px;
            max-width: 170px;
            max-height: 40px;
        """)
        self.remove_layers_btn.clicked.connect(self.remove_selected_layers)
        self.remove_layers_btn.hide()  # Start hidden

        left_panel.addWidget(self.remove_layers_btn)
        
        # undo button
        self.undo_btn = QPushButton("Undo")
        self.undo_btn.setStyleSheet("""
            font-size: 14px;
            color: #ffffff;
            background-color: #455a64;
            border: 2px solid #263238;
            border-radius: 10px;
            min-width: 160px;
            min-height: 30px;
            max-width: 170px;
            max-height: 40px;
        """)
        self.undo_btn.clicked.connect(self.undo_removal)
        self.undo_btn.setEnabled(False)
        self.undo_btn.hide()

        left_panel.addWidget(self.undo_btn)


        left_panel.addStretch()

        # Save buttons at the bottom
        self.save_btn = QPushButton("Save")
        self.save_btn.setStyleSheet("""
                font-size: 14px;
                color: #0277bd;
                border: 2px solid #dddddd;
                border-radius: 10px;
                min-width: 160px;
                min-height: 30px;
                max-width: 170px;
                max-height: 40px;
            """)
        self.save_btn.setFixedWidth(160)
        self.save_btn.clicked.connect(self.save_gcode)
        
        self.saveas_btn = QPushButton("Save As")
        self.saveas_btn.setStyleSheet("""
                font-size: 14px;
                color: #0277bd;
                border: 2px solid #dddddd;
                border-radius: 10px;
                min-width: 160px;
                min-height: 30px;
                max-width: 170px;
                max-height: 40px;
            """)
        self.saveas_btn.setFixedWidth(160)
        self.saveas_btn.clicked.connect(self.saveas_gcode)

        # Create horizontal layout for Save and Save As buttons
        save_buttons_layout = QHBoxLayout()
        save_buttons_layout.addWidget(self.save_btn)
        save_buttons_layout.addSpacing(10)  # optional spacing between buttons
        save_buttons_layout.addWidget(self.saveas_btn)

        # Center them horizontally using wrapper layout
        centered_save_layout = QHBoxLayout()
        centered_save_layout.addStretch()
        centered_save_layout.addLayout(save_buttons_layout)
        centered_save_layout.addStretch()

        # Add to left panel
        left_panel.addLayout(centered_save_layout)


        # Right panel (60%)
        self.gcode_view = QTextEdit()
        self.gcode_view.setReadOnly(False)  # Allow editing
        self.gcode_view.setStyleSheet("background-color: #ffffff; color: #263238; font-family: Consolas, monospace;")

        # Add to main layout
        content_layout.addLayout(left_panel, 3)
        content_layout.addWidget(self.gcode_view, 7)

        # Status bar at the bottom
        self.status_bar = QStatusBar()
        self.status_bar.setStyleSheet("background-color: #e1f5fe; color: #0277bd;border-radius: 20px;")
        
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
    
    def toggle_range_widgets(self, state):
        if state == Qt.Checked:
            self.from_label.show()
            self.from_dropdown.show()
            self.to_label.show()
            self.to_dropdown.show()
            self.remove_layers_btn.show()
            self.undo_btn.show()
            self.update_from_dropdown()
        else:
            self.from_label.hide()
            self.from_dropdown.hide()
            self.to_label.hide()
            self.to_dropdown.hide()
            self.remove_layers_btn.hide()
            self.undo_btn.hide()

            
    def remove_selected_layers(self):
        from_index = self.from_dropdown.currentIndex()
        to_index = self.to_dropdown.currentIndex() + self.from_dropdown.currentIndex()

        if from_index < 0 or to_index >= len(self.layer_positions):
            self.status_bar.showMessage("Invalid layer range.", 3000)
            return

        gcode = self.gcode_view.toPlainText()
        self.gcode_backup = gcode  # Save backup for undo
        self.undo_btn.setEnabled(True)

        start_pos = self.layer_positions[from_index]
        end_pos = self.layer_positions[to_index] if to_index + 1 < len(self.layer_positions) else len(gcode)

        new_gcode = gcode[:start_pos] + gcode[end_pos:]
        self.gcode_view.setPlainText(new_gcode)

        self.populate_layers(new_gcode)
        self.status_bar.showMessage(f"Removed layers {from_index} to {to_index}.", 3000)

    def undo_removal(self):
        if self.gcode_backup:
            self.gcode_view.setPlainText(self.gcode_backup)
            self.populate_layers(self.gcode_backup)
            self.status_bar.showMessage("Undo successful.", 3000)
            self.gcode_backup = None
            self.undo_btn.setEnabled(False)

                
    def update_from_dropdown(self):
        self.from_dropdown.clear()
        for i in range(len(self.layer_positions)):
            self.from_dropdown.addItem(f"Layer {i}")
        self.update_to_dropdown()

    def update_to_dropdown(self):
        from_index = self.from_dropdown.currentIndex()
        self.to_dropdown.clear()
        for i in range(from_index, len(self.layer_positions)):
            self.to_dropdown.addItem(f"Layer {i}")
        
    def toggle_theme(self):
        if self.theme_toggle.text() == "🌙":
            dark_palette = QPalette()
            dark_palette.setColor(QPalette.Window, QColor("#121212"))
            dark_palette.setColor(QPalette.Base, QColor("#1e1e1e"))
            dark_palette.setColor(QPalette.AlternateBase, QColor("#2c2c2c"))
            dark_palette.setColor(QPalette.Button, QColor("#2c2c2c"))
            dark_palette.setColor(QPalette.ButtonText, QColor("#ffffff"))
            dark_palette.setColor(QPalette.Text, QColor("#ffffff"))
            dark_palette.setColor(QPalette.Highlight, QColor("#00acc1"))
            dark_palette.setColor(QPalette.HighlightedText, QColor("#000000"))
            self.setPalette(dark_palette)

            # Update text editor and labels
            self.gcode_view.setStyleSheet("""
                background-color: #1e1e1e;
                color: #ffffff;
                font-family: Consolas, monospace;
                font-size: 14px;
            """)
            
            self.open_btn.setStyleSheet("""
                background-color: #2c2c2c;                        
                font-size: 14px;
                color: #0277bd;
                border: 2px solid #2c2c2c;
                border-radius: 10px;
                min-width: 160px;
                min-height: 30px;
                max-width: 170px;
                max-height: 40px;
            """)
            self.layer_combo.setStyleSheet("""
                font-size: 14px;
                font-family: 'Segoe UI';
                color: #ffffff;
                background-color: #2c2c2c;
                selection-background-color: #00acc1;
                selection-color: #000000;
                border: 2px solid #2c2c2c;
                border-radius: 5px;
            """)

            self.save_btn.setStyleSheet("""
                background-color: #2c2c2c;                        
                font-size: 14px;
                color: #0277bd;
                border: 2px solid #2c2c2c;
                border-radius: 10px;
                min-width: 160px;
                min-height: 30px;
                max-width: 170px;
                max-height: 40px;
            """)
            self.saveas_btn.setStyleSheet("""
                background-color: #2c2c2c;                        
                font-size: 14px;
                color: #0277bd;
                border: 2px solid #2c2c2c;
                border-radius: 10px;
                min-width: 160px;
                min-height: 30px;
                max-width: 170px;
                max-height: 40px;
            """)
            self.status_bar.setStyleSheet("background-color: #2c2c2c; color: #0277bd;border-radius: 20px;")
            self.theme_toggle.setText("☀️")
            self.theme_toggle.setStyleSheet("""
                background-color: #2c2c2c;                        
                font-size: 14px;
                color: #0277bd;
                border: 2px solid #2c2c2c;
                border-radius: 20px;
                min-width: 40px;
                min-height: 40px;
                max-width: 40px;
                max-height: 40px;
            """)
            self.set_range_checkbox.setStyleSheet("""
                font-size: 14px;
                color: #0277bd;
                font-family: 'Segoe UI';
            """)
            self.from_label.setStyleSheet("font-size: 14px; color: #ffffff; font-family: 'Segoe UI';")
            self.to_label.setStyleSheet("font-size: 14px; color: #ffffff; font-family: 'Segoe UI';")
            self.from_dropdown.setStyleSheet("""
                font-size: 14px;
                color: #ffffff;
                background-color: #2c2c2c;
                selection-background-color: #00acc1;
                selection-color: #000000;
                border: 2px solid #2c2c2c;
                border-radius: 5px;
            """)
            self.to_dropdown.setStyleSheet("""
                font-size: 14px;
                color: #ffffff;
                background-color: #2c2c2c;
                selection-background-color: #00acc1;
                selection-color: #000000;
                border: 2px solid #2c2c2c;
                border-radius: 5px;
            """)
            
            self.remove_layers_btn.setStyleSheet("""
                font-size: 14px;
                color: #ffffff;
                background-color: #d32f2f;
                border: 2px solid #b71c1c;
                border-radius: 10px;
                min-width: 160px;
                min-height: 30px;
                max-width: 170px;
                max-height: 40px;
            """)
            
            self.undo_btn.setStyleSheet("""
                font-size: 14px;
                color: #ffffff;
                background-color: #455a64;
                border: 2px solid #263238;
                border-radius: 10px;
                min-width: 160px;
                min-height: 30px;
                max-width: 170px;
                max-height: 40px;
            """)

        else:
            self.set_light_theme()
            self.theme_toggle.setText("🌙")
            self.theme_toggle.setStyleSheet("""
                background-color: #ffffff;                       
                font-size: 14px;
                color: #0277bd;
                border: 2px solid #dddddd;
                border-radius: 20px;
                min-width: 40px;
                min-height: 40px;
                max-width: 40px;
                max-height: 40px;
            """)
    
    def set_light_theme(self):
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

        self.gcode_view.setStyleSheet("""
            background-color: #ffffff;
            color: #263238;
            font-family: Consolas, monospace;
            font-size: 14px;
        """)
        self.open_btn.setStyleSheet("""
                font-size: 14px;
                color: #0277bd;
                border: 2px solid #dddddd;
                border-radius: 10px;
                min-width: 160px;
                min-height: 30px;
                max-width: 170px;
                max-height: 40px;
            """)
        self.layer_combo.setStyleSheet("""
            font-size: 14px;
            font-family: 'Segoe UI';
            color: #0277bd;
            background-color: #ffffff;
            selection-background-color: #b3e5fc;
            selection-color: #01579b;
            border: 2px solid #dddddd;
            border-radius: 5px;
        """)

        self.save_btn.setStyleSheet("""
                font-size: 14px;
                color: #0277bd;
                border: 2px solid #dddddd;
                border-radius: 10px;
                min-width: 160px;
                min-height: 30px;
                max-width: 170px;
                max-height: 40px;
            """)
        self.saveas_btn.setStyleSheet("""
                font-size: 14px;
                color: #0277bd;
                border: 2px solid #dddddd;
                border-radius: 10px;
                min-width: 160px;
                min-height: 30px;
                max-width: 170px;
                max-height: 40px;
            """)
        
        self.set_range_checkbox.setStyleSheet("""
                font-size: 14px;
                color: #0277bd;
                font-family: 'Segoe UI';
            """)
        self.from_label.setStyleSheet("font-size: 14px; color: #0277bd; font-family: 'Segoe UI';")
        self.to_label.setStyleSheet("font-size: 14px; color: #0277bd; font-family: 'Segoe UI';")
        self.from_dropdown.setStyleSheet("""
            font-size: 14px;
            color: #0277bd;
            background-color: #ffffff;
            selection-background-color: #b3e5fc;
            selection-color: #01579b;
            border: 2px solid #dddddd;
            border-radius: 5px;
        """)
        self.to_dropdown.setStyleSheet("""
            font-size: 14px;
            color: #0277bd;
            background-color: #ffffff;
            selection-background-color: #b3e5fc;
            selection-color: #01579b;
            border: 2px solid #dddddd;
            border-radius: 5px;
        """)
        
        self.remove_layers_btn.setStyleSheet("""
            font-size: 14px;
            color: #ffffff;
            background-color: #d32f2f;
            border: 2px solid #b71c1c;
            border-radius: 10px;
            min-width: 160px;
            min-height: 30px;
            max-width: 170px;
            max-height: 40px;
        """)
        
        self.undo_btn.setStyleSheet("""
            font-size: 14px;
            color: #ffffff;
            background-color: #455a64;
            border: 2px solid #263238;
            border-radius: 10px;
            min-width: 160px;
            min-height: 30px;
            max-width: 170px;
            max-height: 40px;
        """)


        self.status_bar.setStyleSheet("background-color: #e1f5fe; color: #0277bd;border-radius: 20px;")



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
        # Parse print time and filament used
        time_match = re.search(r';\s*TIME:\s*(\d+)', gcode)
        filament_match = re.search(r';\s*Filament used:\s*([\d\.]+)\s*m', gcode)
        time_str = f"{int(time_match.group(1)) // 60} min" if time_match else "Unknown"

        if filament_match:
            filament_m = float(filament_match.group(1))
            radius_mm = 1.75 / 2
            area_mm2 = 3.1416 * radius_mm**2
            volume_mm3 = filament_m * 1000 * area_mm2
            volume_cm3 = volume_mm3 / 1000
            weight_g = volume_cm3 * 1.24
            filament_str = f"{filament_m:.2f} m ({weight_g:.1f} g)"
        else:
            filament_str = "Unknown"

        # Build volume info
        minx = re.search(r';\s*MINX:\s*([\d.]+)', gcode)
        maxx = re.search(r';\s*MAXX:\s*([\d.]+)', gcode)
        miny = re.search(r';\s*MINY:\s*([\d.]+)', gcode)
        maxy = re.search(r';\s*MAXY:\s*([\d.]+)', gcode)
        minz = re.search(r';\s*MINZ:\s*([\d.]+)', gcode)
        maxz = re.search(r';\s*MAXZ:\s*([\d.]+)', gcode)

        if all([minx, maxx, miny, maxy, minz, maxz]):
            dx = float(maxx.group(1)) - float(minx.group(1))
            dy = float(maxy.group(1)) - float(miny.group(1))
            dz = float(maxz.group(1)) - float(minz.group(1))
            area_mm2 = dx * dy
            volume_mm3 = area_mm2 * dz
            area_cm2 = area_mm2 / 100.0
            volume_cm3 = volume_mm3 / 1000.0
            build_info = f"Build Area: {dx:.1f} × {dy:.1f} mm ({area_cm2:.2f} cm²)\nVolume: {dz:.1f} mm height, {volume_cm3:.2f} cm³"
        else:
            build_info = "Build Info: N/A"

        printer = re.search(r';\s*TARGET_MACHINE.NAME:\s*(.+)', gcode)
        slicer = re.search(r';\s*Generated with\s*(.+)', gcode)
        flavor = re.search(r';\s*FLAVOR:\s*(.+)', gcode)
        layer_height = re.search(r';\s*Layer height:\s*([\d\.]+)', gcode)

        printer_str = printer.group(1) if printer else "Unknown"
        slicer_str = slicer.group(1) if slicer else "Unknown"
        flavor_str = flavor.group(1) if flavor else "Unknown"
        layer_height_str = layer_height.group(1) if layer_height else "Unknown"

        total_lines = len(gcode.splitlines())
        move_cmds = len(re.findall(r'\bG[01]\b', gcode))
        comment_lines = len(re.findall(r'^;.*', gcode, re.MULTILINE))

        stats_info = (
            f"Total lines: {total_lines}\n"
            f"G0/G1 moves: {move_cmds}\n"
        )

        self.info_label.setText(
            f"Print time: {time_str}\n"
            f"Filament used: {filament_str}\n"
            f"Build Area: {dx:.1f} × {dy:.1f} mm ({area_cm2:.2f} cm²)\n"
            f"Volume: {dz:.1f} mm height, {volume_cm3:.2f} cm³\n\n"
            f"Printer: {printer_str}\n"
            f"Slicer: {slicer_str}\n"
            f"Flavor: {flavor_str}\n"
            f"Layer height: {layer_height_str} mm"
            f"Layer height: {layer_height_str} mm\n\n"
            f"{stats_info}"
        )

    def populate_layers(self, gcode):
        self.layer_combo.clear()
        self.layer_positions = []
        lines = gcode.splitlines()
        
        for idx, line in enumerate(lines):
            if re.match(r';\s*Layer height:', line, re.IGNORECASE):
                continue
            if re.search(r';\s*(LAYER[:\s]*\d+|LAYER_CHANGE)', line, re.IGNORECASE):
                self.layer_combo.addItem(f"Layer {len(self.layer_positions)}")
                pos = self._line_to_position(gcode, idx)
                self.layer_positions.append(pos)

        if self.layer_positions:
            self.layer_combo.setEnabled(True)
            self.layer_combo.update()
            self.layer_combo.repaint()
        else:
            self.layer_combo.addItem("No layers found")
            self.layer_combo.setEnabled(False)
        
        if self.set_range_checkbox.isChecked():
            self.update_from_dropdown()


    # Force refresh if needed
    QApplication.processEvents()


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