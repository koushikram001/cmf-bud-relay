"""Main window: module cards for battery / ANC / EQ / bass / toggles,
system tray behaviour and manager wiring."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QScrollArea,
    QSizePolicy,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from .. import device as D
from .. import settings as S
from ..manager import DeviceManager
from . import theme
from .widgets import (
    BatteryCell,
    GainSlider,
    ModuleCard,
    PillButton,
    StatusDot,
    Toggle,
    TripleSwitch,
    tracked,
)

log = logging.getLogger(__name__)


def log_path() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "CMFBuds" / "cmf_buds.log"


def _setup_logging() -> None:
    """Windowed builds have no console: always keep a debug log on disk."""
    path = log_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(path, mode="w", encoding="utf-8")
    except OSError:
        return
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    )
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    root.addHandler(handler)


try:
    import winreg

    _WINREG = True
except Exception:  # pragma: no cover
    _WINREG = False

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "CMFBuds2a"


def _autostart_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    return f'"{sys.executable}" -m cmf_buds'


def set_autostart(enabled: bool) -> None:
    if not _WINREG:
        return
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ, _autostart_command())
            else:
                try:
                    winreg.DeleteValue(key, RUN_NAME)
                except FileNotFoundError:
                    pass
    except OSError:
        pass


class Bridge(QObject):
    """Marshals manager callbacks (io thread) into Qt signals (ui thread)."""

    stateChanged = Signal(str, object)
    statusChanged = Signal(str, str)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.settings = S.load()
        self.manager = DeviceManager(
            address=self.settings.get("device_address"),
            name_hint=self.settings.get("device_name"),
        )
        self.bridge = Bridge()
        self.bridge.stateChanged.connect(self._apply_state)
        self.bridge.statusChanged.connect(self._apply_status)
        self.manager.on_state = self._manager_state
        self.manager.on_status = self._manager_status
        self.manager.on_raw = lambda direction, data: log.debug(
            "raw %s %s", direction, data
        )

        self._ring_state = {"left": False, "right": False}
        self._last_strength = "mid"  # remembered NC level for the NC pill
        self._tray_hint_shown = False

        self._build_ui()
        self._build_tray()
        self._sync_from_settings()
        self._refresh_from_cache()

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        self.setFixedSize(424, 792)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setWindowTitle("CMF Buds 2a")

        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # -- title bar
        title_bar = QFrame(objectName="titleBar")
        title_bar.setFixedHeight(52)
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(18, 0, 12, 0)
        title_layout.setSpacing(8)
        brand = QLabel("CMF\u2009BUDS\u20092A")
        brand.setFont(theme.dot_font(15, 700, 0))
        title_layout.addWidget(brand)
        title_layout.addStretch(1)
        min_btn = PillButton("\u2013", checkable=False)
        min_btn.setFixedSize(34, 34)
        min_btn.clicked.connect(self.showMinimized)
        close_btn = PillButton("\u00d7", checkable=False)
        close_btn.setFixedSize(34, 34)
        close_btn.clicked.connect(self._close_action)
        title_layout.addWidget(min_btn)
        title_layout.addWidget(close_btn)
        outer.addWidget(title_bar)

        # -- scroll area with cards
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget(objectName="scrollContent")
        cards = QVBoxLayout(content)
        cards.setContentsMargins(16, 4, 16, 6)
        cards.setSpacing(8)

        # status row
        status_row = QHBoxLayout()
        status_row.setContentsMargins(2, 0, 2, 2)
        status_row.setSpacing(6)
        self.status_dot = StatusDot()
        self.status_text = QLabel("CONNECTING")
        self.status_text.setObjectName("muted")
        self.status_text.setFont(theme.body_font(9, 600, 1.0))
        status_row.addWidget(self.status_dot)
        status_row.addWidget(self.status_text)
        status_row.addStretch(1)
        self.device_name = QLabel(self.settings.get("device_name") or "CMF BUDS 2A")
        self.device_name.setObjectName("faint")
        self.device_name.setFont(theme.body_font(9, 500, 0.8))
        status_row.addWidget(self.device_name)
        cards.addLayout(status_row)

        # battery
        battery_card = ModuleCard("BATTERY")
        battery_row = QHBoxLayout()
        battery_row.setSpacing(4)
        self.batt_cells = {
            "left": BatteryCell("LEFT"),
            "right": BatteryCell("RIGHT"),
            "case": BatteryCell("CASE"),
        }
        for cell in self.batt_cells.values():
            battery_row.addWidget(cell, stretch=1)
        battery_card.content_layout().addLayout(battery_row)
        cards.addWidget(battery_card)

        # ANC
        self.anc_card = ModuleCard("NOISE CONTROL")
        anc_row = QHBoxLayout()
        anc_row.setSpacing(6)
        self.anc_buttons = {}
        for key, label in (("off", "OFF"), ("transparency", "TRANSPARENT"), ("nc", "NOISE CANCEL")):
            button = PillButton(label)
            button.clicked.connect(lambda _=False, k=key: self._anc_clicked(k))
            self.anc_buttons[key] = button
            anc_row.addWidget(button, stretch=1)
        self.anc_card.content_layout().addLayout(anc_row)
        self.strength_row = QHBoxLayout()
        self.strength_row.setSpacing(6)
        self.strength_buttons = {}
        for key in D.ANC_STRENGTHS:
            button = PillButton(key.upper())
            button.clicked.connect(lambda _=False, k=key: self._anc_clicked("nc", k))
            self.strength_buttons[key] = button
            self.strength_row.addWidget(button, stretch=1)
        self.anc_card.content_layout().addLayout(self.strength_row)
        cards.addWidget(self.anc_card)

        # EQ
        self.eq_card = ModuleCard("EQUALIZER")
        grid = QGridLayout()
        grid.setSpacing(6)
        self.eq_buttons = {}
        for index, name in enumerate(D.PRESET_ORDER):
            button = PillButton(name.upper())
            button.clicked.connect(lambda _=False, n=name: self._eq_clicked(n))
            self.eq_buttons[name] = button
            grid.addWidget(button, index // 3, index % 3)
        self.eq_card.content_layout().addLayout(grid)

        self.custom_panel = QWidget()
        custom_layout = QHBoxLayout(self.custom_panel)
        custom_layout.setContentsMargins(0, 2, 0, 0)
        custom_layout.setSpacing(6)
        self.eq_sliders = {}
        for name, caption in (("bass", "BASS"), ("mid", "MID"), ("treble", "TREBLE")):
            slider = GainSlider(caption)
            slider.committed.connect(lambda _v, n=name: self._custom_eq_committed())
            self.eq_sliders[name] = slider
            custom_layout.addWidget(slider, stretch=1)
        self.custom_panel.hide()
        self.eq_card.content_layout().addWidget(self.custom_panel)
        cards.addWidget(self.eq_card)

        # bass
        self.bass_card = ModuleCard("ULTRA BASS")
        bass_inner = QHBoxLayout()
        self.bass_switch = TripleSwitch(("OFF", "1", "2"))
        self.bass_switch.posChanged.connect(self._bass_changed)
        bass_inner.addWidget(self.bass_switch)
        bass_inner.addStretch(1)
        bass_hint = QLabel(tracked("3 STAGES"))
        bass_hint.setObjectName("faint")
        bass_hint.setFont(theme.body_font(8, 600, 1.0))
        bass_inner.addWidget(bass_hint)
        self.bass_card.content_layout().addLayout(bass_inner)
        cards.addWidget(self.bass_card)

        # toggles
        self.toggles_card = ModuleCard("FEATURES")
        latency_row = QHBoxLayout()
        latency_label = QLabel(tracked("LOW LATENCY"))
        latency_label.setObjectName("dim")
        latency_label.setFont(theme.body_font(10, 500, 0.8))
        latency_row.addWidget(latency_label)
        latency_row.addStretch(1)
        self.latency_toggle = Toggle()
        self.latency_toggle.toggled.connect(self._latency_changed)
        latency_row.addWidget(self.latency_toggle)
        self.toggles_card.content_layout().addLayout(latency_row)

        ring_row = QHBoxLayout()
        ring_label = QLabel(tracked("FIND MY BUDS"))
        ring_label.setObjectName("dim")
        ring_label.setFont(theme.body_font(10, 500, 0.8))
        ring_row.addWidget(ring_label)
        ring_row.addStretch(1)
        self.ring_buttons = {}
        for side in ("left", "right"):
            button = PillButton("RING " + ("L" if side == "left" else "R"))
            button.setObjectName("ghost")
            button.toggled.connect(lambda checked, s=side: self._ring_toggled(s, checked))
            self.ring_buttons[side] = button
            ring_row.addWidget(button)
        self.toggles_card.content_layout().addLayout(ring_row)
        cards.addWidget(self.toggles_card)

        # gestures
        self.gestures_card = self._build_gestures_card()
        cards.addWidget(self.gestures_card)

        # footer
        footer = QFrame()
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(4, 0, 4, 4)
        self.fw_label = QLabel("FW --")
        self.fw_label.setObjectName("faint")
        self.fw_label.setFont(theme.dot_font(10, 500, 0))
        footer_layout.addWidget(self.fw_label)
        footer_layout.addStretch(1)
        self.tray_checkbox = QCheckBox("tray")
        self.windows_checkbox = QCheckBox("start with windows")
        for checkbox in (self.tray_checkbox, self.windows_checkbox):
            checkbox.setStyleSheet(
                f"color: {theme.FAINT}; font-size: 10px; background: transparent;"
            )
            checkbox.toggled.connect(self._setting_changed)
            footer_layout.addWidget(checkbox)
        reconnect = PillButton("RECONNECT", checkable=False)
        reconnect.setObjectName("ghost")
        reconnect.clicked.connect(self._reconnect)
        footer_layout.addWidget(reconnect)
        cards.addWidget(footer)

        cards.addStretch(1)
        scroll.setWidget(content)
        outer.addWidget(scroll)

        # gestures open as a sheet over the dashboard: no layout reflow and no
        # scrollbar (the window is a fixed 424x792, and the cards already fill
        # the viewport, so an inline expansion would always scroll).
        self.gestures_overlay = self._build_gestures_overlay()
        self.gestures_overlay.setParent(root)
        self.gestures_overlay.setGeometry(0, 52, self.width(), self.height() - 52)
        self.gestures_overlay.hide()

        self.setStyleSheet(theme.stylesheet())
        self._drag_origin = None

    def _build_gestures_card(self) -> QFrame:
        card = QFrame(objectName="card")
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 11, 14, 12)
        row.setSpacing(8)
        title = QLabel(tracked("GESTURES"))
        title.setObjectName("cardTitle")
        title.setFont(theme.body_font(9, 600, 0.8))
        row.addWidget(title)
        row.addStretch(1)
        edit = PillButton("EDIT", checkable=False)
        edit.setObjectName("ghost")
        edit.clicked.connect(self._open_gestures)
        row.addWidget(edit)
        return card

    def _build_gestures_overlay(self) -> QFrame:
        """Full-width gesture editor sheet (covers the scroll area)."""
        overlay = QFrame(objectName="sheet")
        layout = QVBoxLayout(overlay)
        layout.setContentsMargins(16, 14, 16, 16)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("GESTURES")
        title.setFont(theme.dot_font(15, 700, 0))
        header.addWidget(title)
        header.addStretch(1)
        close = PillButton("CLOSE", checkable=False)
        close.setObjectName("ghost")
        close.clicked.connect(self._close_gestures)
        header.addWidget(close)
        layout.addLayout(header)

        grid = QGridLayout()
        grid.setContentsMargins(2, 2, 2, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        grid.setColumnMinimumWidth(0, 88)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        for col, caption in ((1, "LEFT"), (2, "RIGHT")):
            caption_label = QLabel(tracked(caption))
            caption_label.setObjectName("faint")
            caption_label.setFont(theme.body_font(8, 600, 1.0))
            caption_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(caption_label, 0, col)

        self.gesture_combos = {}
        for row_index, gesture_key in enumerate(D.GESTURE_TYPES, start=1):
            label = QLabel(D.GESTURE_LABELS[gesture_key].title())
            label.setObjectName("dim")
            label.setFont(theme.body_font(9, 500, 0.5))
            grid.addWidget(label, row_index, 0)
            for side, col in (("left", 1), ("right", 2)):
                combo = QComboBox()
                combo.setFont(theme.body_font(9, 500, 0.4))
                combo.setSizeAdjustPolicy(
                    QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
                )
                combo.setMinimumContentsLength(8)
                combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                for action_key in D.GESTURE_ACTIONS:
                    combo.addItem(D.ACTION_UI_LABELS[action_key], action_key)
                    combo.setItemData(
                        combo.count() - 1,
                        D.ACTION_LABELS[action_key],
                        Qt.ItemDataRole.ToolTipRole,
                    )
                combo.activated.connect(
                    lambda _i, s=side, g=gesture_key, c=combo: self._gesture_changed(s, g, c)
                )
                self.gesture_combos[(gesture_key, side)] = combo
                grid.addWidget(combo, row_index, col)

        self.gestures_grid = QWidget()
        self.gestures_grid.setLayout(grid)
        layout.addWidget(self.gestures_grid)

        hint = QLabel(tracked("CHANGES APPLY IMMEDIATELY"))
        hint.setObjectName("faint")
        hint.setFont(theme.body_font(8, 500, 0.9))
        layout.addWidget(hint)
        layout.addStretch(1)
        return overlay

    def _open_gestures(self) -> None:
        self.gestures_overlay.setGeometry(0, 52, self.width(), self.height() - 52)
        self.gestures_overlay.raise_()
        self.gestures_overlay.show()

    def _close_gestures(self) -> None:
        self.gestures_overlay.hide()

    def _manager_state(self, key: str, value: object) -> None:
        log.debug("state %s = %r", key, value)
        self.bridge.stateChanged.emit(key, value)

    def _manager_status(self, status: str, detail: str) -> None:
        log.info("status %s %s", status, detail)
        self.bridge.statusChanged.emit(status, detail)

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(self._tray_icon(), self)
        menu = QMenu()
        show_action = QAction("Show", self)
        show_action.triggered.connect(self._show_window)
        reconnect_action = QAction("Reconnect", self)
        reconnect_action.triggered.connect(self._reconnect)
        log_action = QAction("Open log", self)
        log_action.triggered.connect(self._open_log)
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self._quit_app)
        for action in (show_action, reconnect_action, log_action, quit_action):
            menu.addAction(action)
        self.tray.setContextMenu(menu)
        self.tray.setToolTip("CMF Buds 2a")
        self.tray.activated.connect(
            lambda reason: self._show_window()
            if reason == QSystemTrayIcon.ActivationReason.Trigger
            else None
        )
        self.tray.show()

    @staticmethod
    def _tray_icon() -> QIcon:
        pixmap = QPixmap(64, 64)
        pixmap.fill(QColor("#000000"))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.ACCENT))
        painter.drawEllipse(20, 20, 24, 24)
        painter.end()
        return QIcon(pixmap)

    # ------------------------------------------------------------- settings

    def _sync_from_settings(self) -> None:
        self.tray_checkbox.blockSignals(True)
        self.windows_checkbox.blockSignals(True)
        self.tray_checkbox.setChecked(bool(self.settings.get("run_in_tray")))
        self.windows_checkbox.setChecked(bool(self.settings.get("start_with_windows")))
        self.tray_checkbox.blockSignals(False)
        self.windows_checkbox.blockSignals(False)

    def _setting_changed(self) -> None:
        self.settings["run_in_tray"] = self.tray_checkbox.isChecked()
        self.settings["start_with_windows"] = self.windows_checkbox.isChecked()
        set_autostart(self.settings["start_with_windows"])
        S.save(self.settings)

    # ----------------------------------------------------------- ui actions

    def _client(self):
        return self.manager.client

    def _anc_clicked(self, key: str, strength: str | None = None) -> None:
        client = self._client()
        if client is None:
            return
        if key == "nc" and strength is None:
            # keep whatever strength is already selected; otherwise fall back
            # to the last one the buds reported (not always "low")
            strength = next(
                (c for c in D.ANC_STRENGTHS if self.strength_buttons[c].isChecked()),
                self._last_strength,
            )
        if strength is not None:
            self._last_strength = strength
        # optimistic UI: mirror the click immediately, readback corrects if needed
        for name, button in self.anc_buttons.items():
            button.blockSignals(True)
            button.setChecked(name == key)
            button.blockSignals(False)
        for name, button in self.strength_buttons.items():
            button.blockSignals(True)
            button.setChecked(name == strength)
            button.blockSignals(False)
        self.manager.submit(client.set_anc(key, strength))

    def _eq_clicked(self, name: str) -> None:
        client = self._client()
        if client is None:
            return
        for preset_name, button in self.eq_buttons.items():
            button.blockSignals(True)
            button.setChecked(preset_name == name)
            button.blockSignals(False)
        self.custom_panel.setVisible(name == "custom")
        self.manager.submit(client.set_preset(name))

    def _custom_eq_committed(self) -> None:
        client = self._client()
        if client is None:
            return
        gains = {name: slider.value for name, slider in self.eq_sliders.items()}
        self.manager.submit(client.set_custom_eq(gains))

    def _bass_changed(self, pos: int) -> None:
        client = self._client()
        if client is None:
            return
        self.manager.submit(client.set_bass(pos))

    def _latency_changed(self, checked: bool) -> None:
        client = self._client()
        if client is None:
            return
        self.manager.submit(client.set_low_latency(checked))

    def _ring_toggled(self, side: str, checked: bool) -> None:
        client = self._client()
        if client is None:
            button = self.ring_buttons[side]
            button.blockSignals(True)
            button.setChecked(False)
            button.blockSignals(False)
            return
        self._ring_state[side] = checked
        self.manager.submit(client.ring(side, checked))

    def _gesture_changed(self, side: str, gesture_key: str, combo: QComboBox) -> None:
        client = self._client()
        if client is None:
            return
        action_key = combo.currentData()
        self.manager.submit(client.set_gesture(side, gesture_key, action_key))

    def _reconnect(self) -> None:
        self.manager.disconnect()
        self.manager.connect(self.manager._address, self.manager._name_hint)

    def _close_action(self) -> None:
        self.close()

    def _quit_app(self) -> None:
        self.manager.shutdown()
        QApplication.quit()

    def _show_window(self) -> None:
        self.show()
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.raise_()
        self.activateWindow()

    def _open_log(self) -> None:
        try:
            os.startfile(str(log_path()))
        except (OSError, AttributeError):
            log.warning("could not open log at %s", log_path())

    # --------------------------------------------------------- state -> ui

    def _refresh_from_cache(self) -> None:
        for key, value in self.manager.state.items():
            if value is not None:
                self._apply_state(key, value)

    def _apply_state(self, key: str, value: object) -> None:
        if key == "battery":
            self._apply_battery(value)
        elif key == "anc":
            self._apply_anc(value)
        elif key == "preset":
            self._apply_preset(value)
        elif key == "custom_eq":
            self._apply_custom_eq(value)
        elif key == "bass":
            self._apply_bass(value)
        elif key == "latency":
            if value is not None:
                self.latency_toggle.blockSignals(True)
                self.latency_toggle.setChecked(bool(value))
                self.latency_toggle.blockSignals(False)
        elif key == "firmware":
            if value:
                self.fw_label.setText(f"FW {value}")
        elif key == "gestures":
            self._apply_gestures(value)

    def _apply_battery(self, battery) -> None:
        if not battery:
            return
        stereo = battery.get("stereo")
        for key, cell in self.batt_cells.items():
            info = battery.get(key)
            if info is None and stereo is not None and key in ("left", "right"):
                info = stereo
            cell.set_battery(info)
        self._update_tray_tooltip()

    def _apply_anc(self, wire) -> None:
        if wire is None:
            return
        mode, strength = D.ANC_WIRE_TO_MODE.get(wire, ("off", None))
        if strength is not None:
            self._last_strength = strength
        for name, button in self.anc_buttons.items():
            button.blockSignals(True)
            button.setChecked(name == mode)
            button.blockSignals(False)
        for name, button in self.strength_buttons.items():
            button.blockSignals(True)
            button.setChecked(strength == name)
            button.blockSignals(False)
        for button in self.strength_buttons.values():
            button.setVisible(mode == "nc")

    def _apply_preset(self, code) -> None:
        if code is None:
            return
        name = D.PRESET_ALIASES.get(code)
        for preset_name, button in self.eq_buttons.items():
            button.blockSignals(True)
            button.setChecked(preset_name == name)
            button.blockSignals(False)
        self.custom_panel.setVisible(name == "custom")

    def _apply_custom_eq(self, bands) -> None:
        if not bands:
            return
        for name, slider in self.eq_sliders.items():
            slider.set_value(int(round(bands.get(name, 0) or 0)))

    def _apply_bass(self, value) -> None:
        if not value:
            return
        enabled, stop = value
        self.bass_switch.blockSignals(True)
        self.bass_switch.set_pos(stop if enabled else 0, emit=False)
        self.bass_switch.blockSignals(False)

    def _apply_gestures(self, rows) -> None:
        if not rows:
            return
        device_to_side = {D.DEVICE_LEFT: "left", D.DEVICE_RIGHT: "right"}
        type_to_key = {code: key for key, code in D.GESTURE_TYPES.items()}
        for device, _button, gtype, action in rows:
            side = device_to_side.get(device)
            gesture_key = type_to_key.get(gtype)
            action_key = D.ACTION_BY_CODE.get(action)
            if side is None or gesture_key is None:
                continue
            combo = self.gesture_combos.get((gesture_key, side))
            if combo is None or action_key is None:
                continue
            index = combo.findData(action_key)
            if index >= 0:
                combo.blockSignals(True)
                combo.setCurrentIndex(index)
                combo.blockSignals(False)

    def _apply_status(self, status: str, detail: str) -> None:
        colors = {
            "connected": theme.TEXT,
            "connecting": theme.ACCENT,
            "retrying": theme.ACCENT_DIM,
            "disconnected": theme.FAINT,
        }
        labels = {
            "connected": "CONNECTED",
            "connecting": "CONNECTING",
            "retrying": "RETRYING",
            "disconnected": "OFFLINE",
        }
        self.status_dot.set_color(colors.get(status, theme.FAINT))
        self.status_text.setText(labels.get(status, status.upper()))
        self.status_text.setToolTip(detail if detail else "")
        alive = status == "connected"
        if status == "connected" and detail:
            self.device_name.setText(detail.upper())
            self.settings["device_name"] = detail
            self.settings["device_address"] = self.manager._address
            S.save(self.settings)
        for card in (self.anc_card, self.eq_card, self.bass_card, self.toggles_card, self.gestures_card):
            card.setEnabled(alive)
        self.gestures_grid.setEnabled(alive)
        if not alive:
            self._reset_ring_buttons()
        self._update_tray_tooltip()

    def _reset_ring_buttons(self) -> None:
        for side, button in self.ring_buttons.items():
            button.blockSignals(True)
            button.setChecked(False)
            button.blockSignals(False)
        self._ring_state = {"left": False, "right": False}

    def _update_tray_tooltip(self) -> None:
        battery = self.manager.state.get("battery") or {}
        parts = []
        for key in ("left", "right", "case"):
            info = battery.get(key)
            if info is not None:
                mark = "+" if info.charging else ""
                parts.append(f"{key[0].upper()} {info.level}%{mark}")
        self.tray.setToolTip("CMF Buds 2a  " + "  ".join(parts) if parts else "CMF Buds 2a")

    # ------------------------------------------------------ window plumbing

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.settings.get("run_in_tray") and self.tray.isVisible():
            self.hide()
            if not self._tray_hint_shown:
                self.tray.showMessage(
                    "CMF Buds 2a",
                    "Still running in the tray. Right-click the icon to quit.",
                    QSystemTrayIcon.MessageIcon.Information,
                    3000,
                )
                self._tray_hint_shown = True
            event.ignore()
        else:
            event.accept()
            self.manager.shutdown()
            QApplication.quit()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.raise_()
        self.activateWindow()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        overlay = getattr(self, "gestures_overlay", None)
        if overlay is not None:
            overlay.setGeometry(0, 52, self.width(), self.height() - 52)

    # frameless drag (title bar strip only)
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() <= 52:
            self._drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_origin)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_origin = None


def run_app() -> None:
    _setup_logging()
    log.info("CMF Buds 2a starting; log at %s", log_path())
    app = QApplication(sys.argv)
    app.setApplicationName("CMF Buds 2a")
    app.setApplicationDisplayName("CMF Buds 2a")
    app.setQuitOnLastWindowClosed(False)
    theme.load_fonts()
    window = MainWindow()
    window.show()
    window.manager.start(auto_connect=True)
    app.aboutToQuit.connect(window.manager.shutdown)
    sys.exit(app.exec())
