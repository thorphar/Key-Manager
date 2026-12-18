"""SSH config editor panel."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ssh_config_gui.config_io import HostEntry, SshConfigFile, default_config_path, load_config, save_config
from ssh_config_gui.host_favorites import (
    load_favorite_hosts,
    load_favorites_only,
    save_favorite_hosts,
    save_favorites_only,
)
from ssh_config_gui.theme import make_plus_icon, make_star_icon, make_terminal_icon, make_trash_icon
from ssh_config_gui.ui_helpers import (
    GripSplitter,
    action_button_row,
    content_card_with_form,
    make_search_edit,
    prepare_field,
    show_status,
)
from ssh_config_gui.key_swap_dialog import KeySwapDialog
from ssh_config_gui.keygen_dialog import KeygenDialog
from ssh_config_gui.ssh_askpass import prompt_password_gui
from ssh_config_gui.ssh_keys import (
    SshTarget,
    apply_public_key,
    default_ssh_dir,
    find_key_pair,
    list_key_pairs,
)
from ssh_config_gui.terminal import open_ssh_in_terminal


class _HostRowWidget(QWidget):
    """One host row: favorite, name label, terminal action."""

    ROW_HEIGHT = 40

    def __init__(
        self,
        panel: "SshConfigPanel",
        row: int,
        host: HostEntry,
        terminal_icon,
        star_outline,
        star_filled,
    ) -> None:
        super().__init__()
        self._panel = panel
        self._row = row
        self._host_key = host.label
        self._star_outline = star_outline
        self._star_filled = star_filled

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 0, 6, 0)
        layout.setSpacing(6)

        self._favorite_btn = QToolButton()
        self._favorite_btn.setObjectName("hostFavoriteButton")
        self._favorite_btn.setCheckable(True)
        self._favorite_btn.setAutoRaise(False)
        self._favorite_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._favorite_btn.setFixedSize(26, 26)
        self._favorite_btn.setIconSize(QSize(16, 16))
        self._favorite_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._favorite_btn.toggled.connect(self._on_favorite_toggled)
        layout.addWidget(self._favorite_btn, stretch=0, alignment=Qt.AlignmentFlag.AlignVCenter)

        label_text = panel._host_list_label(host)
        self._label = QLabel(label_text)
        self._label.setObjectName("hostRowLabel")
        self._label.setWordWrap(False)
        self._label.setMinimumWidth(0)
        self._label.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Preferred,
        )
        self._label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self._label, stretch=1, alignment=Qt.AlignmentFlag.AlignVCenter)

        terminal_btn = QToolButton()
        terminal_btn.setObjectName("hostTerminalButton")
        terminal_btn.setIcon(terminal_icon)
        terminal_btn.setIconSize(QSize(18, 18))
        terminal_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        terminal_btn.setAutoRaise(False)
        terminal_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        terminal_btn.setFixedSize(26, 26)
        terminal_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        terminal_btn.clicked.connect(lambda: panel.open_terminal_for_host(host))
        layout.addWidget(terminal_btn, stretch=0, alignment=Qt.AlignmentFlag.AlignVCenter)

        self.setFixedHeight(self.ROW_HEIGHT)
        self.set_favorite(panel.is_favorite(host), animate=False)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(0, self.ROW_HEIGHT)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(super().sizeHint().width(), self.ROW_HEIGHT)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        child = self.childAt(event.pos())
        if child is None or child == self._label:
            self._panel.host_list.setCurrentRow(self._row)
        super().mousePressEvent(event)

    def update_label(self, host: HostEntry) -> None:
        self._host_key = host.label
        self._label.setText(self._panel._host_list_label(host))

    def set_favorite(self, favorite: bool, *, animate: bool = True) -> None:
        self._favorite_btn.blockSignals(True)
        self._favorite_btn.setChecked(favorite)
        self._favorite_btn.setIcon(self._star_filled if favorite else self._star_outline)
        self._favorite_btn.setToolTip("Remove from favorites" if favorite else "Add to favorites")
        self._favorite_btn.blockSignals(False)

    def _on_favorite_toggled(self, checked: bool) -> None:
        self._favorite_btn.setIcon(self._star_filled if checked else self._star_outline)
        self._favorite_btn.setToolTip("Remove from favorites" if checked else "Add to favorites")
        self._panel.set_host_favorite(self._host_key, checked)


class SshConfigPanel(QWidget):
    dirty_changed = Signal(bool)
    hosts_changed = Signal()

    def __init__(self, config_path: Path | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.config_path = config_path or default_config_path()
        self.config = SshConfigFile()
        self._loading_form = False
        self._dirty = False
        self._host_pane_sized = False
        self._settings = QSettings()
        self._favorites = load_favorite_hosts(self._settings)
        self._favorites_only = load_favorites_only(self._settings)
        self._terminal_icon = make_terminal_icon()
        self._star_outline = make_star_icon(filled=False)
        self._star_filled = make_star_icon(filled=True)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        self._splitter = GripSplitter(Qt.Orientation.Horizontal)

        left = QWidget()
        left.setMinimumWidth(280)
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(QLabel("Hosts"))

        filter_row = QHBoxLayout()
        filter_row.setSpacing(8)
        filter_row.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.host_search = make_search_edit("Search hosts…")
        self.host_search.textChanged.connect(lambda _text: self._apply_host_filter())
        filter_row.addWidget(self.host_search, stretch=1)
        self.favorites_only_btn = QToolButton()
        self.favorites_only_btn.setObjectName("favoritesFilterButton")
        self.favorites_only_btn.setCheckable(True)
        self.favorites_only_btn.setChecked(self._favorites_only)
        self.favorites_only_btn.setToolTip("Show only favorited hosts")
        self.favorites_only_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.favorites_only_btn.setFixedSize(36, 36)
        self.favorites_only_btn.setIconSize(QSize(18, 18))
        self.favorites_only_btn.setAutoRaise(False)
        self.favorites_only_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._sync_favorites_filter_icon()
        self.favorites_only_btn.toggled.connect(self._on_favorites_only_toggled)
        filter_row.addWidget(self.favorites_only_btn, alignment=Qt.AlignmentFlag.AlignVCenter)
        left_layout.addLayout(filter_row)

        self.host_list = QListWidget()
        self.host_list.setObjectName("hostList")
        self.host_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.host_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.host_list.setUniformItemSizes(True)
        self.host_list.currentRowChanged.connect(self._on_host_selected)
        left_layout.addWidget(self.host_list)

        host_btn_row = QHBoxLayout()
        host_btn_row.setSpacing(8)
        add_btn = QPushButton("Add host")
        add_btn.setIcon(make_plus_icon())
        add_btn.setIconSize(QSize(16, 16))
        add_btn.clicked.connect(self._add_host)
        remove_btn = QPushButton("Remove")
        remove_btn.setIcon(make_trash_icon())
        remove_btn.setIconSize(QSize(16, 16))
        remove_btn.clicked.connect(self._remove_host)
        host_btn_row.addWidget(add_btn)
        host_btn_row.addWidget(remove_btn)
        left_layout.addLayout(host_btn_row)

        self._splitter.addWidget(left)


        right = QWidget()
        right.setMinimumWidth(440)
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 4, 0)
        form_group, form, _scroll = content_card_with_form("Host settings")

        self.alias_edit = QLineEdit()
        self.alias_edit.setPlaceholderText("my-server  (space-separated for multiple aliases)")
        self.alias_edit.textChanged.connect(self._on_form_edited)
        form.add_row("Host alias", self.alias_edit)

        self.hostname_edit = QLineEdit()
        self.hostname_edit.setPlaceholderText("192.168.1.10 or example.com")
        self.hostname_edit.textChanged.connect(self._on_form_edited)
        form.add_row("HostName", self.hostname_edit)

        self.user_edit = QLineEdit()
        self.user_edit.setPlaceholderText("ubuntu")
        self.user_edit.textChanged.connect(self._on_form_edited)
        form.add_row("User", self.user_edit)

        port_field = QWidget()
        port_row = QHBoxLayout(port_field)
        port_row.setContentsMargins(0, 0, 0, 0)
        port_row.setSpacing(8)
        self.port_spin = QSpinBox()
        self.port_spin.setRange(0, 65535)
        self.port_spin.setSpecialValueText("(default)")
        self.port_spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.port_spin.valueChanged.connect(self._on_form_edited)
        prepare_field(self.port_spin)
        port_row.addWidget(self.port_spin, stretch=1)
        port_minus_btn = QPushButton("−")
        port_minus_btn.setObjectName("stepButton")
        port_minus_btn.setFixedSize(40, 38)
        port_minus_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        port_minus_btn.setToolTip("Decrease port")
        port_minus_btn.clicked.connect(self.port_spin.stepDown)
        port_row.addWidget(port_minus_btn)
        port_plus_btn = QPushButton("+")
        port_plus_btn.setObjectName("stepButton")
        port_plus_btn.setFixedSize(40, 38)
        port_plus_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        port_plus_btn.setToolTip("Increase port")
        port_plus_btn.clicked.connect(self.port_spin.stepUp)
        port_row.addWidget(port_plus_btn)
        form.add_widget_row("Port", port_field)

        key_field = QWidget()
        key_field_layout = QVBoxLayout(key_field)
        key_field_layout.setContentsMargins(0, 0, 0, 0)
        key_field_layout.setSpacing(12)
        self.key_combo = QComboBox()
        self.key_combo.setMinimumWidth(200)
        self.key_combo.currentIndexChanged.connect(self._on_key_combo_changed)
        key_field_layout.addWidget(self.key_combo)
        gen_key_btn = QPushButton("Generate…")
        gen_key_btn.clicked.connect(self._generate_key)
        apply_key_btn = QPushButton("Copy to host")
        apply_key_btn.setToolTip("Install the selected public key in the remote authorized_keys file")
        apply_key_btn.clicked.connect(self._apply_key_to_host)
        swap_key_btn = QPushButton("Swap keys…")
        swap_key_btn.setToolTip(
            "Install a new key on the server, remove the old one from authorized_keys, "
            "and update this host's IdentityFile"
        )
        swap_key_btn.clicked.connect(self._swap_keys)
        key_field_layout.addLayout(action_button_row(gen_key_btn, apply_key_btn, swap_key_btn))
        form.add_widget_row("Key pair", key_field)

        identity_field = QWidget()
        identity_row = QHBoxLayout(identity_field)
        identity_row.setContentsMargins(0, 0, 0, 0)
        identity_row.setSpacing(8)
        self.identity_edit = QLineEdit()
        self.identity_edit.setPlaceholderText(r"C:\Users\you\.ssh\id_ed25519")
        self.identity_edit.textChanged.connect(self._on_identity_edited)
        prepare_field(self.identity_edit)
        identity_row.addWidget(self.identity_edit, stretch=1)
        browse_key_btn = QPushButton("Browse…")
        browse_key_btn.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        browse_key_btn.setMinimumHeight(38)
        browse_key_btn.clicked.connect(self._browse_identity_file)
        identity_row.addWidget(browse_key_btn)
        form.add_widget_row("IdentityFile", identity_field)

        self.identities_only = QCheckBox("Use only this key (IdentitiesOnly yes)")
        self.identities_only.stateChanged.connect(self._on_form_edited)
        form.add_checkbox_row("", self.identities_only)

        self.proxy_edit = QLineEdit()
        self.proxy_edit.setPlaceholderText("bastion or user@bastion")
        self.proxy_edit.textChanged.connect(self._on_form_edited)
        form.add_row("ProxyJump", self.proxy_edit)

        self.forward_agent = QCheckBox("ForwardAgent yes")
        self.forward_agent.stateChanged.connect(self._on_form_edited)
        form.add_checkbox_row("", self.forward_agent)

        right_layout.addWidget(form_group, stretch=1)
        self._splitter.addWidget(right)
        self._splitter.setStretchFactor(1, 1)
        self._splitter.setSizes([360, 700])
        root.addWidget(self._splitter, stretch=1)

        action_row = QHBoxLayout()
        action_row.setContentsMargins(0, 8, 4, 0)
        reload_btn = QPushButton("Reload")
        reload_btn.setObjectName("ghostButton")
        reload_btn.clicked.connect(self.reload)
        save_btn = QPushButton("Save")
        save_btn.setObjectName("primaryButton")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self.save)
        action_row.addStretch()
        action_row.addWidget(reload_btn)
        action_row.addWidget(save_btn)
        root.addLayout(action_row)

        self._refresh_key_combo()
        self.reload()

    @property
    def is_dirty(self) -> bool:
        return self._dirty

    def _set_dirty(self, dirty: bool) -> None:
        if self._dirty != dirty:
            self._dirty = dirty
            self.dirty_changed.emit(dirty)

    def on_theme_changed(self) -> None:
        self._terminal_icon = make_terminal_icon()
        self._star_outline = make_star_icon(filled=False)
        self._star_filled = make_star_icon(filled=True)
        self._sync_favorites_filter_icon()
        self._refresh_host_list()
        for index in range(1, self._splitter.count()):
            self._splitter.handle(index).update()

    def _sync_favorites_filter_icon(self) -> None:
        filled = self.favorites_only_btn.isChecked()
        self.favorites_only_btn.setIcon(self._star_filled if filled else self._star_outline)

    def is_favorite(self, host: HostEntry | str) -> bool:
        key = host.label if isinstance(host, HostEntry) else host
        return bool(key) and key in self._favorites

    def set_host_favorite(self, host_key: str, favorite: bool) -> None:
        if not host_key:
            return
        if favorite:
            self._favorites.add(host_key)
        else:
            self._favorites.discard(host_key)
        save_favorite_hosts(self._favorites, self._settings)
        show_status(
            self,
            f"{'Favorited' if favorite else 'Unfavorited'} {host_key}",
            2500,
        )
        if self._favorites_only:
            self._apply_host_filter()

    def _on_favorites_only_toggled(self, checked: bool) -> None:
        self._favorites_only = checked
        save_favorites_only(checked, self._settings)
        self._sync_favorites_filter_icon()
        self._apply_host_filter()
        show_status(
            self,
            "Showing favorites only" if checked else "Showing all hosts",
            2500,
        )

    def _rename_favorite(self, old_key: str, new_key: str) -> None:
        if not old_key or old_key == new_key:
            return
        if old_key in self._favorites:
            self._favorites.discard(old_key)
            if new_key:
                self._favorites.add(new_key)
            save_favorite_hosts(self._favorites, self._settings)

    def reload(self) -> str | None:
        if self._dirty:
            answer = QMessageBox.question(
                self,
                "Discard changes?",
                "You have unsaved SSH edits. Reload from disk anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return None

        show_status(self, f"Loading SSH config from {self.config_path}…", 0)
        try:
            self.config = load_config(self.config_path)
        except OSError as exc:
            show_status(self, f"SSH load failed: {exc}")
            QMessageBox.critical(self, "Could not load SSH config", str(exc))
            return None

        self._refresh_host_list()
        self._set_dirty(False)
        self.hosts_changed.emit()
        message = f"SSH: loaded {len(self.config.hosts)} host(s)"
        show_status(self, message)
        return message

    def save(self) -> str | None:
        if not self._apply_form_to_current_host(silent=False):
            return None
        show_status(self, f"Saving SSH config to {self.config_path}…", 0)
        try:
            save_config(self.config, self.config_path, backup=True)
        except OSError as exc:
            show_status(self, f"SSH save failed: {exc}")
            QMessageBox.critical(self, "Could not save SSH config", str(exc))
            return None
        self._set_dirty(False)
        self.hosts_changed.emit()
        backup = self.config_path.with_suffix(self.config_path.suffix + ".bak")
        message = f"SSH: saved (backup {backup.name})"
        show_status(self, message)
        return message

    def set_config_path(self, path: Path) -> None:
        new_path = path.expanduser()
        if str(new_path) == str(self.config_path):
            return
        self.config_path = new_path
        self.reload()

    def save_if_dirty(self) -> bool:
        if not self._dirty:
            return True
        result = self.save()
        return result is not None

    def _browse_identity_file(self) -> None:
        ssh_dir = default_ssh_dir()
        start = self.identity_edit.text().strip() or str(ssh_dir)
        if start.startswith("~"):
            start = os.path.expanduser(start)
        start_dir = str(Path(start).parent) if Path(start).parent.exists() else str(ssh_dir)

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select private key",
            start_dir,
            "SSH keys (id_* *key*);;All files (*)",
        )
        if path:
            self.identity_edit.setText(path)
            self._sync_key_combo_to_identity()

    def _refresh_key_combo(self) -> None:
        current = self.identity_edit.text().strip()
        self.key_combo.blockSignals(True)
        self.key_combo.clear()
        self.key_combo.addItem("(Select a key…)", "")
        for pair in list_key_pairs():
            self.key_combo.addItem(pair.label, str(pair.private))
        self.key_combo.blockSignals(False)
        if current:
            self._sync_key_combo_to_identity()

    def _sync_key_combo_to_identity(self) -> None:
        identity = self.identity_edit.text().strip()
        self.key_combo.blockSignals(True)
        if not identity:
            self.key_combo.setCurrentIndex(0)
        else:
            expanded = os.path.expanduser(identity)
            index = self.key_combo.findData(expanded)
            if index < 0:
                index = self.key_combo.findData(str(Path(expanded)))
            self.key_combo.setCurrentIndex(index if index >= 0 else 0)
        self.key_combo.blockSignals(False)

    def _on_key_combo_changed(self, index: int) -> None:
        if self._loading_form or index <= 0:
            return
        path = self.key_combo.itemData(index)
        if path:
            self._loading_form = True
            self.identity_edit.setText(path)
            self._loading_form = False
            self._on_form_edited()

    def _on_identity_edited(self) -> None:
        if self._loading_form:
            return
        self._sync_key_combo_to_identity()
        self._on_form_edited()

    def _selected_key_pair(self):
        index = self.key_combo.currentIndex()
        if index <= 0:
            identity = self.identity_edit.text().strip()
            if not identity:
                return None
            return find_key_pair(identity)
        path = self.key_combo.itemData(index)
        return find_key_pair(path) if path else None

    def _generate_key(self) -> None:
        dialog = KeygenDialog(self)
        if dialog.exec() != KeygenDialog.DialogCode.Accepted or not dialog.generated_name:
            return
        self._refresh_key_combo()
        private = default_ssh_dir() / dialog.generated_name
        self._loading_form = True
        self.identity_edit.setText(str(private))
        self._loading_form = False
        self._sync_key_combo_to_identity()
        self._on_form_edited()
        show_status(self, f"Generated key {dialog.generated_name}")
        QMessageBox.information(
            self,
            "Key generated",
            f"Created:\n  {private}\n  {private}.pub",
        )

    def _apply_key_to_host(self) -> None:
        if not self._apply_form_to_current_host(silent=False):
            return

        pair = self._selected_key_pair()
        if pair is None:
            QMessageBox.warning(
                self,
                "No key selected",
                "Select a key pair from the dropdown or choose a private key file with a .pub sibling.",
            )
            return

        host = self._current_host()
        if host is None:
            return

        hostname = host.get("HostName")
        user = host.get("User")
        if not hostname or not user:
            QMessageBox.warning(
                self,
                "Missing connection details",
                "Set HostName and User for this host before copying a key.",
            )
            return

        port = self.port_spin.value()
        proxy = host.get("ProxyJump")

        answer = QMessageBox.question(
            self,
            "Copy public key to host",
            f"Install {pair.public.name} on {user}@{hostname}?\n\n"
            "If key login is not set up yet, you will be asked for the remote password.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        show_status(self, f"Copying {pair.public.name} to {user}@{hostname}…", 0)
        try:
            message = apply_public_key(
                pair.public,
                hostname=hostname,
                user=user,
                port=port if port > 0 else None,
                login_identity=pair.private,
                proxy_jump=proxy or None,
                password_prompt=lambda target: prompt_password_gui(self, target),
            )
        except (OSError, ValueError, RuntimeError) as exc:
            show_status(self, f"Key copy failed: {exc}")
            QMessageBox.critical(self, "Could not copy key", str(exc))
            return

        self.identity_edit.setText(str(pair.private))
        host.set("IdentityFile", str(pair.private))
        self._set_dirty(True)
        show_status(self, message)
        QMessageBox.information(self, "Key installed", message)

    def _swap_keys(self) -> None:
        if not self._apply_form_to_current_host(silent=False):
            return

        host = self._current_host()
        if host is None:
            QMessageBox.information(self, "No host selected", "Select a host first.")
            return

        hostname = host.get("HostName")
        user = host.get("User")
        if not hostname or not user:
            QMessageBox.warning(
                self,
                "Missing connection details",
                "Set HostName and User before swapping keys.",
            )
            return

        port = self.port_spin.value()
        target = SshTarget(
            hostname=hostname,
            user=user,
            port=port if port > 0 else None,
            proxy_jump=host.get("ProxyJump") or None,
        )
        current_key = self._selected_key_pair()

        dialog = KeySwapDialog(
            self,
            target=target,
            current_key=current_key,
            password_prompt=lambda t: prompt_password_gui(self, t),
        )
        if dialog.exec() != KeySwapDialog.DialogCode.Accepted or dialog.new_key is None:
            return

        self.identity_edit.setText(str(dialog.new_key.private))
        host.set("IdentityFile", str(dialog.new_key.private))
        if not self.identities_only.isChecked():
            self.identities_only.setChecked(True)
            host.set("IdentitiesOnly", "yes")
        self._sync_key_combo_to_identity()
        self._set_dirty(True)
        message = dialog.result_message or "Keys swapped"
        show_status(self, message)
        QMessageBox.information(self, "Keys swapped", message)

    def open_terminal_for_selection(self) -> None:
        host = self._current_host()
        if host is None or not host.names:
            QMessageBox.information(self, "No host selected", "Select a host to connect to.")
            return
        self.open_terminal_for_host(host)

    def open_terminal_for_host(self, host: HostEntry) -> None:
        if not self._apply_form_to_current_host(silent=True):
            return

        if self._dirty:
            answer = QMessageBox.question(
                self,
                "Unsaved SSH config",
                "Save SSH config before opening the terminal?\n"
                "The terminal uses the saved config file on disk.",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Ignore
                | QMessageBox.StandardButton.Cancel,
            )
            if answer == QMessageBox.StandardButton.Save:
                if self.save() is None:
                    return
            elif answer == QMessageBox.StandardButton.Cancel:
                return

        alias = host.names[0]
        show_status(self, f"Opening terminal for {alias}…", 0)
        try:
            open_ssh_in_terminal(alias, self.config_path)
        except (OSError, ValueError, RuntimeError) as exc:
            show_status(self, f"Terminal failed: {exc}")
            QMessageBox.critical(self, "Could not open terminal", str(exc))
            return
        show_status(self, f"Opened terminal for {alias}")

    def _host_list_label(self, host: HostEntry) -> str:
        subtitle = host.get("HostName")
        return host.label if not subtitle else f"{host.label}  —  {subtitle}"

    def _host_matches_filter(self, host: HostEntry, query: str) -> bool:
        if self._favorites_only and not self.is_favorite(host):
            return False
        if not query:
            return True
        haystack = " ".join(
            [
                " ".join(host.names),
                host.label,
                host.get("HostName"),
                host.get("User"),
                host.get("ProxyJump"),
                host.get("IdentityFile"),
            ]
        ).lower()
        return query in haystack

    def _apply_host_filter(self, prefer_row: int | None = None) -> None:
        query = self.host_search.text().strip().lower()
        current = self.host_list.currentRow() if prefer_row is None else prefer_row
        first_visible = -1
        for i in range(self.host_list.count()):
            item = self.host_list.item(i)
            if item is None or i >= len(self.config.hosts):
                continue
            visible = self._host_matches_filter(self.config.hosts[i], query)
            item.setHidden(not visible)
            if visible and first_visible < 0:
                first_visible = i

        if self.host_list.count() == 0:
            self._clear_form()
            return

        if 0 <= current < self.host_list.count():
            item = self.host_list.item(current)
            if item is not None and not item.isHidden():
                self.host_list.setCurrentRow(current)
                return

        if first_visible >= 0:
            self.host_list.setCurrentRow(first_visible)
        else:
            self.host_list.clearSelection()
            self._clear_form()

    def _preferred_host_pane_width(self) -> int:
        """Width that fits the longest host label plus row chrome."""
        fm = self.host_list.fontMetrics()
        text_w = fm.horizontalAdvance("Hosts")
        for host in self.config.hosts:
            text_w = max(text_w, fm.horizontalAdvance(self._host_list_label(host)))
        # favorite + terminal buttons + margins + scrollbar
        needed = text_w + 120
        return max(320, min(needed, 520))

    def _fit_host_pane_width(self) -> None:
        if self._host_pane_sized:
            return
        total = self._splitter.width()
        if total < 100:
            QTimer.singleShot(0, self._fit_host_pane_width)
            return
        left_w = self._preferred_host_pane_width()
        right_w = max(440, total - left_w)
        if left_w + right_w > total:
            left_w = max(280, total - right_w)
        self._splitter.setSizes([left_w, right_w])
        self._host_pane_sized = True

    def _refresh_host_list(self) -> None:
        row = self.host_list.currentRow()
        self.host_list.blockSignals(True)
        self.host_list.clear()
        for index, host in enumerate(self.config.hosts):
            item = QListWidgetItem()
            row_widget = _HostRowWidget(
                self,
                index,
                host,
                self._terminal_icon,
                self._star_outline,
                self._star_filled,
            )
            item.setSizeHint(QSize(0, _HostRowWidget.ROW_HEIGHT))
            self.host_list.addItem(item)
            self.host_list.setItemWidget(item, row_widget)
        self.host_list.blockSignals(False)
        self._apply_host_filter(prefer_row=row)
        self._fit_host_pane_width()

    def _current_host(self) -> HostEntry | None:
        row = self.host_list.currentRow()
        if row < 0 or row >= len(self.config.hosts):
            return None
        return self.config.hosts[row]

    def _on_host_selected(self, row: int) -> None:
        if row < 0:
            self._clear_form()
            return
        self._load_form(self.config.hosts[row])

    def _clear_form(self) -> None:
        self._loading_form = True
        self.alias_edit.clear()
        self.hostname_edit.clear()
        self.user_edit.clear()
        self.port_spin.setValue(0)
        self.identity_edit.clear()
        self._sync_key_combo_to_identity()
        self.identities_only.setChecked(False)
        self.proxy_edit.clear()
        self.forward_agent.setChecked(False)
        self._loading_form = False

    def _load_form(self, host: HostEntry) -> None:
        self._loading_form = True
        self.alias_edit.setText(" ".join(host.names))
        self.hostname_edit.setText(host.get("HostName"))
        self.user_edit.setText(host.get("User"))
        port = host.get("Port")
        self.port_spin.setValue(int(port) if port.isdigit() else 0)
        identity = host.get("IdentityFile")
        self.identity_edit.setText(os.path.expanduser(identity) if identity else "")
        self._sync_key_combo_to_identity()
        self.identities_only.setChecked(host.get("IdentitiesOnly").lower() == "yes")
        self.proxy_edit.setText(host.get("ProxyJump"))
        self.forward_agent.setChecked(host.get("ForwardAgent").lower() == "yes")
        self._loading_form = False

    def _on_form_edited(self) -> None:
        if self._loading_form:
            return
        self._apply_form_to_current_host(silent=True)
        self._set_dirty(True)

    def _apply_form_to_current_host(self, *, silent: bool) -> bool:
        host = self._current_host()
        if host is None:
            if not silent:
                QMessageBox.information(self, "No host selected", "Add or select a host first.")
            return False

        alias = self.alias_edit.text().strip()
        names = [part for part in alias.split() if part]
        if not names:
            if not silent:
                QMessageBox.warning(self, "Missing alias", "Host alias is required (the name you ssh to).")
            return False

        old_key = host.label
        host.names = names
        self._rename_favorite(old_key, host.label)
        host.set("HostName", self.hostname_edit.text())
        host.set("User", self.user_edit.text())

        port = self.port_spin.value()
        host.set("Port", str(port) if port > 0 else "")

        identity = self.identity_edit.text().strip()
        host.set("IdentityFile", identity)

        if self.identities_only.isChecked():
            host.set("IdentitiesOnly", "yes")
        else:
            host.set("IdentitiesOnly", "")

        host.set("ProxyJump", self.proxy_edit.text())

        if self.forward_agent.isChecked():
            host.set("ForwardAgent", "yes")
        else:
            host.set("ForwardAgent", "")

        row = self.host_list.currentRow()
        if row >= 0:
            item = self.host_list.item(row)
            if item is not None:
                widget = self.host_list.itemWidget(item)
                if isinstance(widget, _HostRowWidget):
                    widget.update_label(host)
                    widget.set_favorite(self.is_favorite(host), animate=False)

        return True

    def _add_host(self) -> None:
        base = "new-host"
        names = {h.names[0] for h in self.config.hosts if h.names}
        candidate = base
        n = 2
        while candidate in names:
            candidate = f"{base}-{n}"
            n += 1

        entry = HostEntry(names=[candidate], options={"HostName": [""]})
        self.config.hosts.append(entry)
        self.host_search.clear()
        self._refresh_host_list()
        self.host_list.setCurrentRow(len(self.config.hosts) - 1)
        self.alias_edit.setFocus()
        self.alias_edit.selectAll()
        self._set_dirty(True)
        self.hosts_changed.emit()

    def _remove_host(self) -> None:
        row = self.host_list.currentRow()
        if row < 0:
            return
        name = self.config.hosts[row].label
        answer = QMessageBox.question(
            self,
            "Remove host",
            f"Remove host block '{name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        removed = self.config.hosts[row]
        self._favorites.discard(removed.label)
        save_favorite_hosts(self._favorites, self._settings)
        del self.config.hosts[row]
        self._refresh_host_list()
        self._set_dirty(True)
        self.hosts_changed.emit()
