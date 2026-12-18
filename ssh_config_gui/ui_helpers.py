"""Shared Qt layout helpers."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QSplitterHandle,
    QVBoxLayout,
    QWidget,
)

from ssh_config_gui.theme import COLORS

FIELD_MIN_HEIGHT = 40
FORM_ROW_GAP = 14
SPLITTER_HANDLE_WIDTH = 14


def show_status(widget: QWidget, message: str, timeout_ms: int = 5000) -> None:
    """Show *message* on the main window status bar (if available)."""
    window = widget.window()
    if isinstance(window, QMainWindow):
        window.statusBar().showMessage(message, timeout_ms)
        QApplication.processEvents()


class GripSplitterHandle(QSplitterHandle):
    """Splitter handle with a vertical three-dot grip."""

    def __init__(self, orientation: Qt.Orientation, parent: QSplitter) -> None:
        super().__init__(orientation, parent)
        self.setObjectName("splitterHandle")
        if orientation == Qt.Orientation.Horizontal:
            self.setCursor(Qt.CursorShape.SplitHCursor)
            self.setToolTip("Drag to resize")
        else:
            self.setCursor(Qt.CursorShape.SplitVCursor)
            self.setToolTip("Drag to resize")

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(COLORS["bg"]))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(COLORS["muted"]))

        # Integer pixel placement so the grip sits in the true center of the handle.
        diameter = 3
        if self.orientation() == Qt.Orientation.Horizontal:
            x = (self.width() - diameter) // 2
            mid_y = (self.height() - diameter) // 2
            for dy in (-7, 0, 7):
                painter.drawEllipse(x, mid_y + dy, diameter, diameter)
        else:
            y = (self.height() - diameter) // 2
            mid_x = (self.width() - diameter) // 2
            for dx in (-7, 0, 7):
                painter.drawEllipse(mid_x + dx, y, diameter, diameter)
        painter.end()


class GripSplitter(QSplitter):
    """Horizontal/vertical splitter with a visible drag grip on the handle."""

    def __init__(self, orientation: Qt.Orientation = Qt.Orientation.Horizontal, parent: QWidget | None = None) -> None:
        super().__init__(orientation, parent)
        self.setHandleWidth(SPLITTER_HANDLE_WIDTH)
        self.setChildrenCollapsible(False)

    def createHandle(self) -> QSplitterHandle:  # noqa: N802
        return GripSplitterHandle(self.orientation(), self)


def make_form_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("formLabel")
    label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    label.setAutoFillBackground(False)
    label.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
    return label


def prepare_field(widget: QWidget, *, min_height: int = FIELD_MIN_HEIGHT) -> QWidget:
    widget.setMinimumHeight(min_height)
    widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    return widget


class LabeledForm:
    """Two-column label + field layout (replaces QFormLayout for consistent spacing)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        self.container = QWidget(parent)
        self.container.setObjectName("formBody")
        self.grid = QGridLayout(self.container)
        self.grid.setContentsMargins(0, 4, 16, 8)
        self.grid.setHorizontalSpacing(12)
        self.grid.setVerticalSpacing(FORM_ROW_GAP)
        self.grid.setColumnStretch(0, 0)
        self.grid.setColumnStretch(1, 1)
        self._row = 0

    def add_row(self, label_text: str, field: QWidget, *, min_height: int = FIELD_MIN_HEIGHT) -> None:
        label = make_form_label(label_text)
        prepare_field(field, min_height=min_height)
        self.grid.addWidget(label, self._row, 0)
        self.grid.addWidget(field, self._row, 1)
        self._row += 1

    def add_widget_row(self, label_text: str, content: QWidget) -> None:
        label = make_form_label(label_text)
        self.grid.addWidget(label, self._row, 0, Qt.AlignmentFlag.AlignTop)
        self.grid.addWidget(content, self._row, 1)
        self._row += 1

    def add_checkbox_row(self, text: str, checkbox: QWidget) -> None:
        checkbox.setMinimumHeight(36)
        checkbox.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        # Keep checkboxes in the field column so they don't widen the label column.
        self.grid.addWidget(checkbox, self._row, 1)
        self._row += 1


def make_search_edit(placeholder: str) -> QLineEdit:
    edit = QLineEdit()
    edit.setObjectName("listSearch")
    edit.setPlaceholderText(placeholder)
    edit.setClearButtonEnabled(True)
    edit.setMinimumHeight(36)
    return edit


def content_card_with_form(title: str) -> tuple[QGroupBox, LabeledForm, QScrollArea]:
    group = QGroupBox(title)
    group.setObjectName("contentCard")
    layout = QVBoxLayout(group)
    layout.setContentsMargins(12, 22, 20, 16)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    form = LabeledForm()
    scroll.setWidget(form.container)
    layout.addWidget(scroll)
    return group, form, scroll


def action_button_row(*buttons: QPushButton) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(10)
    row.setContentsMargins(0, 6, 0, 0)
    for button in buttons:
        button.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        button.setMinimumHeight(38)
        row.addWidget(button)
    row.addStretch()
    return row
