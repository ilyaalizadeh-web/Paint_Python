import sys
from PySide6.QtCore import Qt, QPoint, Signal, QTimer, QEvent
from PySide6.QtGui import QColor, QPainter, QPen, QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QFrame, QSlider, QColorDialog, QFileDialog, QMessageBox,
    QScrollArea, QSpinBox, QToolButton, QMenu, QComboBox, QSizePolicy,
    QStatusBar
)


class ColorSwatch(QPushButton):
    """پالت بدون دکمه داخلی: کلیک چپ انتخاب، کلیک راست/دوبارکلیک ویرایش رنگ."""
    def __init__(self, color, index, select_callback, edit_callback, parent=None):
        super().__init__(parent)
        self.index = index
        self.select_callback = select_callback
        self.edit_callback = edit_callback
        self.color = QColor(color)
        self.selected = False
        self.setFixedSize(44, 36)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("کلیک: انتخاب رنگ | کلیک راست یا دوبارکلیک: تغییر رنگ")
        self.clicked.connect(lambda: self.select_callback(self.index))
        self._refresh()

    def set_color(self, color):
        self.color = QColor(color)
        self._refresh()

    def set_selected(self, selected):
        self.selected = selected
        self._refresh()

    def _refresh(self):
        border = "#6658e8" if self.selected else "#d9deea"
        width = 3 if self.selected else 1
        self.setStyleSheet(
            f"QPushButton {{ background-color: {self.color.name()}; "
            f"border: {width}px solid {border}; border-radius: 9px; }}"
            f"QPushButton:hover {{ border: 3px solid #8a80f2; }}"
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.RightButton:
            self.edit_callback(self.index)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.edit_callback(self.index)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class PaintCanvas(QWidget):
    zoomChanged = Signal(float)

    def __init__(self, width=1400, height=1000):
        super().__init__()
        self.image = QImage(width, height, QImage.Format_ARGB32)
        self.image.fill(Qt.white)
        self.zoom = 1.0
        self.set_zoom(1.0)
        self.color = QColor("#e53935")
        self.brush_size = 8
        self.tool = "مداد"
        self.eraser = False
        self.drawing = False
        self.last_point = QPoint()
        self.history = []
        self.redo_history = []
        self._save_history()

    def set_zoom(self, zoom):
        self.zoom = max(0.10, min(4.0, float(zoom)))
        self.setFixedSize(
            max(1, round(self.image.width() * self.zoom)),
            max(1, round(self.image.height() * self.zoom))
        )
        self.update()
        self.zoomChanged.emit(self.zoom)

    def set_tool(self, name):
        self.tool = name
        self.eraser = False

    def set_color(self, color):
        self.color = QColor(color)
        self.eraser = False

    def set_size(self, size):
        self.brush_size = int(size)

    def _save_history(self):
        self.history.append(self.image.copy())
        if len(self.history) > 40:
            self.history.pop(0)
        self.redo_history.clear()

    def _pen(self):
        color = QColor(Qt.white) if self.eraser else QColor(self.color)
        size = self.brush_size
        if self.tool == "ماژیک" and not self.eraser:
            color.setAlpha(110)
            size *= 2
        elif self.tool == "ذغال" and not self.eraser:
            color.setAlpha(155)
        elif self.tool == "آبرنگ" and not self.eraser:
            color.setAlpha(55)
            size *= 3
        return QPen(color, size, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)

    def _image_point(self, widget_point):
        return QPoint(
            max(0, min(self.image.width() - 1, round(widget_point.x() / self.zoom))),
            max(0, min(self.image.height() - 1, round(widget_point.y() / self.zoom)))
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._save_history()
            self.drawing = True
            self.last_point = self._image_point(event.position().toPoint())
            self._draw_segment(self.last_point, self.last_point)

    def mouseMoveEvent(self, event):
        if self.drawing and (event.buttons() & Qt.LeftButton):
            point = self._image_point(event.position().toPoint())
            self._draw_segment(self.last_point, point)
            self.last_point = point

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drawing = False

    def _draw_segment(self, start, end):
        painter = QPainter(self.image)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(self._pen())
        painter.drawLine(start, end)
        painter.end()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.fillRect(self.rect(), QColor("#ffffff"))
        painter.scale(self.zoom, self.zoom)
        painter.drawImage(0, 0, self.image)
        painter.resetTransform()
        painter.setPen(QPen(QColor("#cfd5e2"), 1))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))

    def undo(self):
        if len(self.history) <= 1:
            return
        self.redo_history.append(self.history.pop())
        self.image = self.history[-1].copy()
        self._update_widget_size()
        self.update()

    def redo(self):
        if not self.redo_history:
            return
        self.image = self.redo_history.pop()
        self.history.append(self.image.copy())
        self._update_widget_size()
        self.update()

    def clear(self):
        self._save_history()
        self.image.fill(Qt.white)
        self.update()

    def resize_canvas(self, width, height):
        width, height = max(100, int(width)), max(100, int(height))
        if width == self.image.width() and height == self.image.height():
            return
        new_image = QImage(width, height, QImage.Format_ARGB32)
        new_image.fill(Qt.white)
        painter = QPainter(new_image)
        painter.drawImage(0, 0, self.image)
        painter.end()
        self.image = new_image
        self._update_widget_size()
        self._save_history()
        self.update()

    def _update_widget_size(self):
        self.setFixedSize(
            max(1, round(self.image.width() * self.zoom)),
            max(1, round(self.image.height() * self.zoom))
        )


class PaintWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Paint Studio")
        self.resize(1500, 940)
        self.colors = ["#e53935", "#2eaa63", "#f4c430"]
        self.selected_color_index = 0
        self.fit_mode = False
        self.canvas = PaintCanvas()
        self.swatches = []
        self._build_ui()
        self._apply_style()
        self._refresh_swatches()
        self._setup_shortcuts()
        QTimer.singleShot(100, self.fit_canvas)

    def _build_ui(self):
        root = QWidget()
        root.setObjectName("root")
        outer = QVBoxLayout(root)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)

        # نوار بالایی با حس Ribbon در Paint ویندوز
        header = QFrame()
        header.setObjectName("header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(18, 9, 18, 9)
        header_layout.setSpacing(10)

        brand = QLabel("Paint Studio")
        brand.setObjectName("brand")
        header_layout.addWidget(brand)
        header_layout.addSpacing(12)

        self.width_spin = QSpinBox()
        self.width_spin.setRange(100, 12000)
        self.width_spin.setSingleStep(100)
        self.width_spin.setValue(1400)
        self.width_spin.setSuffix(" px")
        self.height_spin = QSpinBox()
        self.height_spin.setRange(100, 12000)
        self.height_spin.setSingleStep(100)
        self.height_spin.setValue(1000)
        self.height_spin.setSuffix(" px")
        header_layout.addWidget(self._muted_label("عرض"))
        header_layout.addWidget(self.width_spin)
        header_layout.addWidget(self._muted_label("ارتفاع"))
        header_layout.addWidget(self.height_spin)

        preset = QToolButton()
        preset.setText("اندازه‌های آماده  ▾")
        preset.setObjectName("softToolButton")
        preset.setPopupMode(QToolButton.InstantPopup)
        preset_menu = QMenu(preset)
        for label, w, h in [
            ("800 × 600", 800, 600), ("1280 × 720 (HD)", 1280, 720),
            ("1920 × 1080 (Full HD)", 1920, 1080), ("2480 × 3508 (A4)", 2480, 3508)
        ]:
            action = preset_menu.addAction(label)
            action.triggered.connect(lambda checked=False, ww=w, hh=h: self.set_canvas_dimensions(ww, hh))
        preset.setMenu(preset_menu)
        header_layout.addWidget(preset)
        header_layout.addStretch()

        self.zoom_combo = QComboBox()
        self.zoom_combo.setObjectName("zoomCombo")
        self.zoom_combo.addItems(["25%", "50%", "75%", "100%", "125%", "150%", "200%", "300%", "400%"])
        self.zoom_combo.setCurrentText("100%")
        self.zoom_combo.currentTextChanged.connect(self.zoom_from_combo)
        header_layout.addWidget(self._muted_label("بزرگ‌نمایی"))
        header_layout.addWidget(self.zoom_combo)

        fit_button = QPushButton("تناسب با پنجره")
        fit_button.setObjectName("softToolButton")
        fit_button.clicked.connect(self.fit_canvas)
        header_layout.addWidget(fit_button)
        outer.addWidget(header)

        # نوار ابزار شبیه نوار Home در Paint
        ribbon = QFrame()
        ribbon.setObjectName("ribbon")
        ribbon_layout = QHBoxLayout(ribbon)
        ribbon_layout.setContentsMargins(14, 8, 14, 8)
        ribbon_layout.setSpacing(8)

        self.tool_button = QToolButton()
        self.tool_button.setObjectName("toolSelector")
        self.tool_button.setText("✎  مداد  ▾")
        self.tool_button.setPopupMode(QToolButton.InstantPopup)
        tool_menu = QMenu(self.tool_button)
        for tool_name, symbol in [("مداد", "✎"), ("ذغال", "◈"), ("آبرنگ", "◌"), ("ماژیک", "▰")]:
            action = tool_menu.addAction(f"{symbol}   {tool_name}")
            action.triggered.connect(lambda checked=False, name=tool_name, sym=symbol: self.select_tool(name, sym))
        self.tool_button.setMenu(tool_menu)
        ribbon_layout.addWidget(self.tool_button)

        self.eraser_button = QPushButton("پاک‌کن")
        self.eraser_button.setObjectName("ribbonButton")
        self.eraser_button.clicked.connect(self.activate_eraser)
        ribbon_layout.addWidget(self.eraser_button)

        undo_button = QPushButton("↶  بازگشت")
        undo_button.setObjectName("ribbonButton")
        undo_button.clicked.connect(self.canvas.undo)
        ribbon_layout.addWidget(undo_button)
        redo_button = QPushButton("↷  انجام دوباره")
        redo_button.setObjectName("ribbonButton")
        redo_button.clicked.connect(self.canvas.redo)
        ribbon_layout.addWidget(redo_button)

        separator = QFrame()
        separator.setObjectName("separator")
        separator.setFixedWidth(1)
        separator.setFixedHeight(34)
        ribbon_layout.addWidget(separator)

        ribbon_layout.addWidget(self._muted_label("ضخامت"))
        self.size_slider = QSlider(Qt.Horizontal)
        self.size_slider.setObjectName("sizeSlider")
        self.size_slider.setRange(1, 60)
        self.size_slider.setValue(8)
        self.size_slider.setFixedWidth(130)
        self.size_slider.valueChanged.connect(self.change_size)
        ribbon_layout.addWidget(self.size_slider)
        self.size_label = QLabel("8 px")
        self.size_label.setObjectName("sizeLabel")
        ribbon_layout.addWidget(self.size_label)
        ribbon_layout.addStretch()

        clear_button = QPushButton("پاک کردن بوم")
        clear_button.setObjectName("dangerButton")
        clear_button.clicked.connect(self.confirm_clear)
        ribbon_layout.addWidget(clear_button)
        save_button = QPushButton("ذخیره PNG")
        save_button.setObjectName("primaryButton")
        save_button.clicked.connect(self.save_image)
        ribbon_layout.addWidget(save_button)
        outer.addWidget(ribbon)

        body = QHBoxLayout()
        body.setSpacing(12)

        # پنل کناری سمت راست؛ اسکرول مستقل
        side_panel = QFrame()
        side_panel.setObjectName("sidePanel")
        side_panel.setFixedWidth(235)
        side_outer = QVBoxLayout(side_panel)
        side_outer.setContentsMargins(0, 0, 0, 0)

        self.side_scroll = QScrollArea()
        self.side_scroll.setObjectName("sideScroll")
        self.side_scroll.setWidgetResizable(True)
        self.side_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        side_content = QWidget()
        side = QVBoxLayout(side_content)
        side.setContentsMargins(15, 16, 15, 16)
        side.setSpacing(12)

        palette_title = QLabel("رنگ‌ها")
        palette_title.setObjectName("sideTitle")
        side.addWidget(palette_title)
        side.addWidget(self._section_label("پالت رنگ"))
        palette_row = QHBoxLayout()
        palette_row.setSpacing(8)
        for i, color in enumerate(self.colors):
            swatch = ColorSwatch(color, i, self.select_color, self.edit_color)
            self.swatches.append(swatch)
            palette_row.addWidget(swatch)
        side.addLayout(palette_row)
        palette_help = QLabel("کلیک برای انتخاب رنگ؛ کلیک راست یا دوبارکلیک برای ویرایش همان خانه.")
        palette_help.setObjectName("helpText")
        palette_help.setWordWrap(True)
        side.addWidget(palette_help)

        custom_color = QPushButton("انتخاب رنگ دلخواه")
        custom_color.setObjectName("sideButton")
        custom_color.clicked.connect(self.choose_custom_color)
        side.addWidget(custom_color)

        side.addWidget(self._section_label("ابزار قلم"))
        self.current_tool_label = QLabel("مداد")
        self.current_tool_label.setObjectName("toolInfo")
        side.addWidget(self.current_tool_label)

        side.addWidget(self._section_label("اطلاعات بوم"))
        self.canvas_info = QLabel("1400 × 1000 px")
        self.canvas_info.setObjectName("infoCard")
        side.addWidget(self.canvas_info)

        side.addWidget(self._section_label("میانبرها"))
        shortcuts = QLabel("Ctrl + چرخ ماوس: بزرگ‌نمایی\nCtrl + Z: بازگشت\nCtrl + Y: انجام دوباره\nCtrl + S: ذخیره PNG")
        shortcuts.setObjectName("helpText")
        shortcuts.setWordWrap(True)
        side.addWidget(shortcuts)
        side.addStretch()

        self.side_scroll.setWidget(side_content)
        side_outer.addWidget(self.side_scroll)

        # ناحیه بوم در مرکز، با اسکرول در صورت بزرگ بودن
        canvas_panel = QFrame()
        canvas_panel.setObjectName("canvasPanel")
        canvas_layout = QVBoxLayout(canvas_panel)
        canvas_layout.setContentsMargins(12, 10, 12, 10)
        canvas_header = QHBoxLayout()
        canvas_caption = QLabel("فضای طراحی")
        canvas_caption.setObjectName("canvasCaption")
        canvas_header.addWidget(canvas_caption)
        canvas_header.addStretch()
        self.zoom_status = QLabel("100%")
        self.zoom_status.setObjectName("zoomStatus")
        canvas_header.addWidget(self.zoom_status)
        canvas_layout.addLayout(canvas_header)

        self.canvas_scroll = QScrollArea()
        self.canvas_scroll.setObjectName("canvasScroll")
        self.canvas_scroll.setWidgetResizable(False)
        self.canvas_scroll.setAlignment(Qt.AlignCenter)
        self.canvas_scroll.setWidget(self.canvas)
        self.canvas_scroll.viewport().setObjectName("canvasViewport")
        canvas_layout.addWidget(self.canvas_scroll, 1)

        # در RTL، پنل اول سمت راست و بوم سمت چپ قرار می‌گیرد.
        body.addWidget(side_panel)
        body.addWidget(canvas_panel, 1)
        outer.addLayout(body, 1)

        self.setCentralWidget(root)
        self.canvas.zoomChanged.connect(self.on_zoom_changed)
        self.width_spin.valueChanged.connect(self.auto_resize_canvas)
        self.height_spin.valueChanged.connect(self.auto_resize_canvas)

        status = QStatusBar()
        status.showMessage("آماده نقاشی")
        self.setStatusBar(status)

    def _muted_label(self, text):
        label = QLabel(text)
        label.setObjectName("mutedLabel")
        return label

    def _section_label(self, text):
        label = QLabel(text)
        label.setObjectName("sectionLabel")
        return label

    def _setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+Z"), self, activated=self.canvas.undo)
        QShortcut(QKeySequence("Ctrl+Y"), self, activated=self.canvas.redo)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self.save_image)

    def _refresh_swatches(self):
        for i, swatch in enumerate(self.swatches):
            swatch.set_color(self.colors[i])
            swatch.set_selected(i == self.selected_color_index)

    def select_color(self, index):
        self.selected_color_index = index
        self.canvas.set_color(self.colors[index])
        self._refresh_swatches()
        self.statusBar().showMessage(f"رنگ قلم: {self.colors[index]}", 1800)

    def edit_color(self, index):
        selected = QColorDialog.getColor(QColor(self.colors[index]), self, "تغییر رنگ پالت")
        if selected.isValid():
            self.colors[index] = selected.name()
            self.selected_color_index = index
            self.canvas.set_color(selected)
            self._refresh_swatches()

    def choose_custom_color(self):
        selected = QColorDialog.getColor(self.canvas.color, self, "انتخاب رنگ قلم")
        if selected.isValid():
            self.canvas.set_color(selected)

    def select_tool(self, name, symbol):
        self.canvas.set_tool(name)
        self.tool_button.setText(f"{symbol}  {name}  ▾")
        self.current_tool_label.setText(name)

    def activate_eraser(self):
        self.canvas.eraser = True
        self.statusBar().showMessage("پاک‌کن فعال شد", 1800)

    def change_size(self, value):
        self.canvas.set_size(value)
        self.size_label.setText(f"{value} px")

    def set_canvas_dimensions(self, width, height):
        self.width_spin.blockSignals(True)
        self.height_spin.blockSignals(True)
        self.width_spin.setValue(width)
        self.height_spin.setValue(height)
        self.width_spin.blockSignals(False)
        self.height_spin.blockSignals(False)
        self.canvas.resize_canvas(width, height)
        self.update_canvas_info()

    def auto_resize_canvas(self, _value):
        self.canvas.resize_canvas(self.width_spin.value(), self.height_spin.value())
        self.update_canvas_info()

    def update_canvas_info(self):
        self.canvas_info.setText(f"{self.canvas.image.width()} × {self.canvas.image.height()} px")

    def zoom_from_combo(self, text):
        if text.endswith("%"):
            self.fit_mode = False
            self.canvas.set_zoom(int(text[:-1]) / 100.0)

    def on_zoom_changed(self, zoom):
        percent = round(zoom * 100)
        self.zoom_status.setText(f"{percent}%")
        text = f"{percent}%"
        if self.zoom_combo.currentText() != text:
            self.zoom_combo.blockSignals(True)
            index = self.zoom_combo.findText(text)
            if index < 0:
                self.zoom_combo.addItem(text)
                index = self.zoom_combo.findText(text)
            self.zoom_combo.setCurrentIndex(index)
            self.zoom_combo.blockSignals(False)

    def fit_canvas(self):
        viewport = self.canvas_scroll.viewport().size()
        if viewport.width() < 20 or viewport.height() < 20:
            return
        margin = 36
        scale_x = max(0.1, (viewport.width() - margin) / self.canvas.image.width())
        scale_y = max(0.1, (viewport.height() - margin) / self.canvas.image.height())
        self.fit_mode = True
        self.canvas.set_zoom(min(1.0, scale_x, scale_y))

    def wheelEvent(self, event):
        # وقتی نشانگر روی ناحیه بوم است، Ctrl+چرخ ماوس زوم می‌کند.
        if event.modifiers() & Qt.ControlModifier:
            delta = event.angleDelta().y()
            factor = 1.1 if delta > 0 else (1 / 1.1)
            self.fit_mode = False
            self.canvas.set_zoom(self.canvas.zoom * factor)
            event.accept()
            return
        super().wheelEvent(event)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Wheel and (event.modifiers() & Qt.ControlModifier):
            delta = event.angleDelta().y()
            if delta:
                factor = 1.1 if delta > 0 else (1 / 1.1)
                self.fit_mode = False
                self.canvas.set_zoom(self.canvas.zoom * factor)
                event.accept()
                return True
        return super().eventFilter(watched, event)

    def save_image(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "ذخیره تصویر", "my-drawing.png", "PNG Image (*.png)"
        )
        if path:
            if not path.lower().endswith(".png"):
                path += ".png"
            if self.canvas.image.save(path, "PNG"):
                self.statusBar().showMessage("تصویر با فرمت PNG ذخیره شد.", 3000)
                QMessageBox.information(self, "ذخیره شد", "تصویر با موفقیت به صورت PNG ذخیره شد.")
            else:
                QMessageBox.warning(self, "خطا", "ذخیره تصویر انجام نشد.")

    def confirm_clear(self):
        answer = QMessageBox.question(
            self, "پاک کردن بوم", "تمام نقاشی پاک شود؟",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if answer == QMessageBox.Yes:
            self.canvas.clear()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.fit_mode:
            QTimer.singleShot(80, self.fit_canvas)

    def _apply_style(self):
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background: #f3f5fa; color: #20283a;
                font-family: Segoe UI, Tahoma; font-size: 10pt;
            }
            #root { background: #f3f5fa; }
            #header, #ribbon, #sidePanel, #canvasPanel {
                background: #ffffff; border: 1px solid #e3e7f0; border-radius: 13px;
            }
            #brand { color: #514bd8; font-size: 17pt; font-weight: 800; padding-right: 5px; }
            #mutedLabel { color: #758099; font-weight: 650; }
            QSpinBox, QComboBox {
                background: #f7f8fc; border: 1px solid #e1e6ef; border-radius: 8px;
                padding: 7px 9px; min-height: 20px; selection-background-color: #6558e8;
            }
            QSpinBox:focus, QComboBox:focus { border: 1px solid #8279f1; }
            QToolButton, QPushButton {
                background: #f1f3f9; color: #30394f; border: 1px solid #e2e6ef;
                border-radius: 9px; padding: 8px 12px; font-weight: 650;
            }
            QToolButton:hover, QPushButton:hover { background: #e9ecf8; border-color: #d3d7f5; }
            QToolButton::menu-indicator { image: none; }
            #softToolButton { background: #f4f5fb; }
            #toolSelector { background: #f0efff; color: #514bd8; border: 1px solid #dedbff; min-width: 105px; }
            #ribbonButton { min-width: 75px; }
            #primaryButton { background: #625bf2; color: white; border: none; padding: 9px 16px; }
            #primaryButton:hover { background: #5149df; }
            #dangerButton { background: #fff1f1; color: #c94b55; border: 1px solid #f5d9dc; }
            #dangerButton:hover { background: #ffe5e7; }
            #sideTitle { color: #273149; font-size: 14pt; font-weight: 800; padding-bottom: 4px; }
            #sectionLabel { color: #68748d; font-weight: 750; padding-top: 5px; }
            #helpText { color: #8791a6; font-size: 9pt; }
            #toolInfo, #infoCard {
                background: #f5f6fc; color: #4c5570; border: 1px solid #e9ebf3;
                border-radius: 9px; padding: 10px; font-weight: 650;
            }
            #canvasCaption { color: #30394f; font-size: 11pt; font-weight: 800; }
            #zoomStatus { background: #f0efff; color: #5b53dc; border-radius: 7px; padding: 5px 9px; font-weight: 750; }
            #canvasScroll { background: #e8ecf4; border: 1px solid #dfe4ee; border-radius: 10px; }
            #canvasViewport { background: #e8ecf4; }
            #sideScroll { background: transparent; border: none; }
            #separator { background: #e5e8f0; }
            QSlider::groove:horizontal { height: 6px; background: #e5e8f1; border-radius: 3px; }
            QSlider::handle:horizontal { background: #655cf0; width: 16px; margin: -5px 0; border-radius: 8px; }
            QScrollBar:vertical { width: 11px; background: #f0f2f7; margin: 3px; border-radius: 5px; }
            QScrollBar::handle:vertical { background: #b8c0d0; min-height: 28px; border-radius: 5px; }
            QScrollBar::handle:vertical:hover { background: #929db3; }
            QScrollBar:horizontal { height: 11px; background: #f0f2f7; margin: 3px; border-radius: 5px; }
            QScrollBar::handle:horizontal { background: #b8c0d0; min-width: 28px; border-radius: 5px; }
            QScrollBar::handle:horizontal:hover { background: #929db3; }
            QScrollBar::add-line, QScrollBar::sub-line { width: 0px; height: 0px; }
            QStatusBar { background: #ffffff; color: #7a849a; border-top: 1px solid #e7eaf1; }
        """)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setLayoutDirection(Qt.RightToLeft)
    window = PaintWindow()
    window.show()
    sys.exit(app.exec())
