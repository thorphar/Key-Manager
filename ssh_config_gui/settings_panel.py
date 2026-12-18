"""Application settings panel."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ssh_config_gui.app_paths import (
    paths_equal,
    save_file_paths,
)
from ssh_config_gui.theme import (
    ThemePreference,
    apply_theme,
    current_theme_preference,
    load_theme_preference,
    save_theme_preference,
)
from ssh_config_gui.ui_helpers import content_card_with_form, prepare_field, show_status

_THEME_OPTIONS: tuple[tuple[ThemePreference, str], ...] = (
    ("system", "System"),
    ("light", "Light"),
    ("dark", "Dark"),
)


class SettingsPanel(QWidget):
    dirty_changed = Signal(bool)
    theme_applied = Signal()
    paths_applied = Signal(Path, Path, Path)

    def __init__(
        self,
        settings: QSettings,
        *,
        ssh_config_path: Path,
        aws_config_path: Path,
        aws_credentials_path: Path,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._settings = settings
        self._loading = False
        self._dirty = False
        self._saved_ssh = ssh_config_path
        self._saved_aws_config = aws_config_path
        self._saved_aws_credentials = aws_credentials_path

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        appearance_group, appearance_form, _scroll = content_card_with_form("Appearance")
        self.theme_combo = QComboBox()
        for value, label in _THEME_OPTIONS:
            self.theme_combo.addItem(label, value)
        self.theme_combo.currentIndexChanged.connect(self._on_settings_edited)
        appearance_form.add_row("Theme", self.theme_combo)
        root.addWidget(appearance_group)

        files_group, files_form, _files_scroll = content_card_with_form("File locations")
        self.ssh_path_edit = self._add_path_row(
            files_form,
            "SSH config",
            ssh_config_path,
            "Open SSH config",
            "SSH config (config);;All files (*)",
        )
        self.aws_config_path_edit = self._add_path_row(
            files_form,
            "AWS config",
            aws_config_path,
            "Open AWS config",
            "AWS files (config);;All files (*)",
        )
        self.aws_credentials_path_edit = self._add_path_row(
            files_form,
            "AWS credentials",
            aws_credentials_path,
            "Open AWS credentials",
            "AWS files (credentials);;All files (*)",
        )
        root.addWidget(files_group, stretch=1)

        hint = QLabel(
            "System theme follows your OS. File paths apply when you save settings."
        )
        hint.setObjectName("hintLabel")
        hint.setWordWrap(True)
        root.addWidget(hint)

        action_row = QHBoxLayout()
        action_row.addStretch()
        save_btn = QPushButton("Save settings")
        save_btn.setObjectName("primaryButton")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self.save)
        action_row.addWidget(save_btn)
        root.addLayout(action_row)

        self.reload()

    def _add_path_row(
        self,
        form,
        label: str,
        initial: Path,
        dialog_title: str,
        file_filter: str,
    ) -> QLineEdit:
        wrap = QWidget()
        row = QHBoxLayout(wrap)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        edit = QLineEdit(str(initial))
        edit.setPlaceholderText(str(initial))
        prepare_field(edit)
        edit.textChanged.connect(self._on_settings_edited)
        row.addWidget(edit, stretch=1)
        browse = QPushButton("Browse…")
        browse.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        browse.setMinimumHeight(38)
        browse.clicked.connect(
            lambda: self._browse_path(edit, dialog_title, file_filter)
        )
        row.addWidget(browse)
        form.add_widget_row(label, wrap)
        return edit

    def _browse_path(self, edit: QLineEdit, title: str, file_filter: str) -> None:
        current = edit.text().strip()
        start = current or str(Path.home())
        start_path = Path(start).expanduser()
        start_dir = str(start_path.parent if start_path.parent.exists() else Path.home())
        path, _ = QFileDialog.getOpenFileName(self, title, start_dir, file_filter)
        if path:
            edit.setText(path)

    @property
    def is_dirty(self) -> bool:
        return self._dirty

    def _set_dirty(self, dirty: bool) -> None:
        if self._dirty != dirty:
            self._dirty = dirty
            self.dirty_changed.emit(dirty)

    def _selected_preference(self) -> ThemePreference:
        value = self.theme_combo.currentData()
        if value in ("system", "light", "dark"):
            return value
        return "system"

    def _draft_paths(self) -> tuple[Path, Path, Path]:
        return (
            Path(self.ssh_path_edit.text().strip() or str(self._saved_ssh)).expanduser(),
            Path(self.aws_config_path_edit.text().strip() or str(self._saved_aws_config)).expanduser(),
            Path(
                self.aws_credentials_path_edit.text().strip() or str(self._saved_aws_credentials)
            ).expanduser(),
        )

    def reload(self) -> None:
        preference = load_theme_preference(self._settings)
        self._loading = True
        index = self.theme_combo.findData(preference)
        self.theme_combo.setCurrentIndex(index if index >= 0 else 0)
        self.ssh_path_edit.setText(str(self._saved_ssh))
        self.aws_config_path_edit.setText(str(self._saved_aws_config))
        self.aws_credentials_path_edit.setText(str(self._saved_aws_credentials))
        self._loading = False
        self._set_dirty(False)

    def set_current_paths(
        self,
        *,
        ssh_config: Path,
        aws_config: Path,
        aws_credentials: Path,
    ) -> None:
        """Sync fields to the paths currently used by the panels (e.g. CLI overrides)."""
        self._saved_ssh = ssh_config
        self._saved_aws_config = aws_config
        self._saved_aws_credentials = aws_credentials
        self.reload()
        self._refresh_dirty()

    def _on_settings_edited(self, *_args: object) -> None:
        if self._loading:
            return
        preference = self._selected_preference()
        if preference != load_theme_preference(self._settings):
            self._apply_preference(preference)
        self._refresh_dirty()

    def _refresh_dirty(self) -> None:
        preference = self._selected_preference()
        ssh, aws_cfg, aws_creds = self._draft_paths()
        dirty = (
            preference != load_theme_preference(self._settings)
            or not paths_equal(ssh, self._saved_ssh)
            or not paths_equal(aws_cfg, self._saved_aws_config)
            or not paths_equal(aws_creds, self._saved_aws_credentials)
        )
        self._set_dirty(dirty)

    def _apply_preference(self, preference: ThemePreference) -> None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app, preference)
        self.theme_applied.emit()

    def save(self) -> str | None:
        preference = self._selected_preference()
        ssh, aws_cfg, aws_creds = self._draft_paths()
        if not self.ssh_path_edit.text().strip():
            show_status(self, "SSH config path is required")
            return None
        if not self.aws_config_path_edit.text().strip():
            show_status(self, "AWS config path is required")
            return None
        if not self.aws_credentials_path_edit.text().strip():
            show_status(self, "AWS credentials path is required")
            return None

        save_theme_preference(preference, self._settings)
        save_file_paths(
            self._settings,
            ssh_config=ssh,
            aws_config=aws_cfg,
            aws_credentials=aws_creds,
        )
        self._saved_ssh = ssh
        self._saved_aws_config = aws_cfg
        self._saved_aws_credentials = aws_creds
        self._apply_preference(preference)
        self.paths_applied.emit(ssh, aws_cfg, aws_creds)
        self._set_dirty(False)
        message = "Settings saved"
        show_status(self, message)
        return message

    def sync_from_system_if_needed(self) -> None:
        """Re-resolve theme when OS color scheme changes and preference is System."""
        if current_theme_preference() != "system":
            return
        self._apply_preference("system")
