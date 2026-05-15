import logging
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QBrush, QColor, QDragEnterEvent, QDropEvent, QPainter
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from src.audio.metronome import Metronome
from src.audio.player import StemPlayer
from src.audio.processor import ProcessingWorker
from src.utils.config import (
    APP_NAME,
    COLORS,
    OUTPUT_DIR,
    STEM_COLORS,
    SUPPORTED_FORMATS,
    SUPPORTED_MODELS,
)

logger = logging.getLogger(__name__)

_C = COLORS

STYLESHEET = f"""
QWidget {{
    background-color: {_C['bg']};
    color: {_C['text']};
    font-size: 13px;
}}
QMainWindow, QDialog {{
    background-color: {_C['bg']};
}}
QGroupBox {{
    background-color: {_C['surface']};
    border: 1px solid {_C['border']};
    border-radius: 8px;
    margin-top: 10px;
    padding: 12px 10px 10px 10px;
    font-weight: bold;
    font-size: 11px;
    color: {_C['text_dim']};
    text-transform: uppercase;
    letter-spacing: 1px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 4px;
}}
QPushButton {{
    background-color: {_C['surface2']};
    color: {_C['text']};
    border: 1px solid {_C['border']};
    border-radius: 6px;
    padding: 6px 14px;
}}
QPushButton:hover {{
    background-color: {_C['accent']};
    border-color: {_C['accent']};
}}
QPushButton:pressed {{
    background-color: {_C['accent_hover']};
}}
QPushButton:checked {{
    background-color: {_C['accent']};
    border-color: {_C['accent']};
    color: white;
}}
QPushButton:disabled {{
    background-color: {_C['surface']};
    color: {_C['text_dim']};
    border-color: {_C['border']};
}}
QPushButton#startBtn {{
    background-color: {_C['accent']};
    font-weight: bold;
    padding: 8px 22px;
    font-size: 14px;
}}
QPushButton#startBtn:hover {{
    background-color: {_C['accent_hover']};
}}
QPushButton#cancelBtn {{
    background-color: {_C['error']};
    border-color: {_C['error']};
}}
QPushButton#cancelBtn:hover {{
    background-color: #ef4444;
}}
QPushButton#playBtn {{
    background-color: {_C['success']};
    border-color: {_C['success']};
    font-size: 16px;
    font-weight: bold;
    padding: 6px 18px;
}}
QPushButton#playBtn:hover {{
    background-color: #22c55e;
}}
QPushButton#metroStartBtn {{
    background-color: {_C['accent']};
    border-color: {_C['accent']};
    font-weight: bold;
    min-width: 100px;
}}
QPushButton#metroStartBtn:hover {{
    background-color: {_C['accent_hover']};
}}
QPushButton#muteBtn, QPushButton#soloBtn {{
    font-weight: bold;
    font-size: 12px;
    letter-spacing: 1px;
    border-radius: 16px;
    padding: 0px;
}}
QSlider::groove:horizontal {{
    height: 4px;
    background-color: {_C['surface2']};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background-color: {_C['accent']};
    width: 14px;
    height: 14px;
    border-radius: 7px;
    margin: -5px 0;
}}
QSlider::sub-page:horizontal {{
    background-color: {_C['accent']};
    border-radius: 2px;
}}
QSlider::handle:horizontal:disabled {{
    background-color: {_C['border']};
}}
QProgressBar {{
    background-color: {_C['surface2']};
    border: none;
    border-radius: 4px;
    height: 10px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    background-color: {_C['accent']};
    border-radius: 4px;
}}
QComboBox {{
    background-color: {_C['surface2']};
    border: 1px solid {_C['border']};
    border-radius: 6px;
    padding: 5px 10px;
    color: {_C['text']};
    min-width: 120px;
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox QAbstractItemView {{
    background-color: {_C['surface2']};
    selection-background-color: {_C['accent']};
    border: 1px solid {_C['border']};
    color: {_C['text']};
}}
QSpinBox {{
    background-color: {_C['surface2']};
    border: 1px solid {_C['border']};
    border-radius: 6px;
    padding: 4px 8px;
    color: {_C['text']};
    min-width: 60px;
}}
QSpinBox::up-button, QSpinBox::down-button {{
    background-color: {_C['surface2']};
    border: none;
    width: 16px;
}}
QLabel {{ background-color: transparent; }}
QScrollArea {{ border: none; }}
"""


def _fmt_time(seconds: float) -> str:
    m = int(seconds) // 60
    s = int(seconds) % 60
    return f"{m:02d}:{s:02d}"


# ═══════════════════════════════════════════════════════════════════ Workers

class BPMDetectWorker(QThread):
    bpm_detected = pyqtSignal(float, float)  # bpm, beat_phase_seconds
    error_occurred = pyqtSignal(str)

    def __init__(self, file_path: str):
        super().__init__()
        self.file_path = file_path

    def run(self):
        try:
            from src.audio.metronome import BPMDetector
            bpm, phase = BPMDetector.detect(self.file_path)
            self.bpm_detected.emit(bpm, phase)
        except Exception as e:
            logger.exception("BPM detection failed")
            self.error_occurred.emit(str(e))


# ═══════════════════════════════════════════════════════════════ Custom widgets

class WaveformWidget(QWidget):
    N_POINTS = 900

    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        self.setFixedHeight(36)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._color = QColor(color)
        self._mins: Optional[np.ndarray] = None
        self._maxs: Optional[np.ndarray] = None
        self._position = 0.0

    def set_audio(self, audio: np.ndarray):
        mono = audio.mean(axis=0) if audio.shape[0] > 1 else audio[0]
        n = len(mono)
        step = max(1, n // self.N_POINTS)
        actual = n // step
        trimmed = mono[: actual * step].reshape(actual, step).astype(np.float64)
        self._mins = trimmed.min(axis=1)
        self._maxs = trimmed.max(axis=1)
        self._position = 0.0
        self.update()

    def set_position(self, fraction: float):
        if abs(self._position - fraction) > 0.0005:
            self._position = fraction
            self.update()

    def clear(self):
        self._mins = None
        self._maxs = None
        self._position = 0.0
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        w, h = self.width(), self.height()
        h2 = h / 2.0
        painter.fillRect(0, 0, w, h, QColor(_C["surface2"]))

        if self._mins is None:
            painter.setPen(QColor(_C["border"]))
            painter.drawLine(0, int(h2), w, int(h2))
            painter.end()
            return

        n = len(self._mins)
        fill = QColor(self._color)
        fill.setAlpha(210)
        painter.setPen(Qt.PenStyle.NoPen)

        for x in range(w):
            idx = min(int(x * n / w), n - 1)
            y_top = int((1.0 - float(self._maxs[idx])) * h2)
            y_bot = int((1.0 - float(self._mins[idx])) * h2)
            painter.fillRect(x, y_top, 1, max(1, y_bot - y_top), fill)

        px = min(int(self._position * w), w - 2)
        painter.fillRect(px, 0, 2, h, QColor("#ffffff"))
        painter.end()


class BeatIndicator(QWidget):
    """Row of dots showing position within the bar; flashes on each beat."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(120, 24)
        self._n = 4
        self._active = -1   # which dot is lit (-1 = none)
        self._accent = False

    def flash(self, beat_num: int, n_beats: int, accent: bool):
        self._n = n_beats
        self._active = beat_num
        self._accent = accent
        self.update()
        QTimer.singleShot(130, self._dim)

    def _dim(self):
        self._active = -1
        self.update()

    def reset(self):
        self._active = -1
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        n = max(1, self._n)
        r = 7
        gap = min((w - 2 * r) / max(n - 1, 1), 22)
        total_w = r * 2 + (n - 1) * gap
        ox = (w - total_w) / 2
        cy = h / 2

        for i in range(n):
            cx = ox + r + i * gap
            if i == self._active:
                color = QColor("#f0f9ff") if self._accent else QColor(_C["accent"])
            else:
                color = QColor(_C["surface2"])
            painter.setBrush(QBrush(color))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(int(cx - r), int(cy - r), r * 2, r * 2)

        painter.end()


class MetronomeWidget(QGroupBox):
    detect_requested = pyqtSignal()

    def __init__(self, metro: Metronome, parent=None):
        super().__init__("Metronome", parent)
        self.metro = metro
        self._tap_times: List[float] = []
        self._detect_worker: Optional[BPMDetectWorker] = None
        self._beat_phase: float = 0.0
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # ── Row 1: beat indicator · BPM display · Detect · Tap ────────────
        row1 = QHBoxLayout()
        row1.setSpacing(10)

        self.beat_indicator = BeatIndicator()
        row1.addWidget(self.beat_indicator)

        self.bpm_label = QLabel("120.0")
        self.bpm_label.setStyleSheet(
            f"font-size: 30px; font-weight: bold; color: {_C['text']}; min-width: 76px;"
        )
        self.bpm_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row1.addWidget(self.bpm_label)

        bpm_unit = QLabel("BPM")
        bpm_unit.setStyleSheet(f"color: {_C['text_dim']}; font-size: 13px;")
        bpm_unit.setAlignment(Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft)
        row1.addWidget(bpm_unit)

        row1.addStretch()

        self.detect_btn = QPushButton("Detect BPM")
        self.detect_btn.setEnabled(False)
        self.detect_btn.setToolTip("Auto-detect BPM from the loaded audio file")
        self.detect_btn.clicked.connect(self._on_detect_clicked)
        row1.addWidget(self.detect_btn)

        self.tap_btn = QPushButton("Tap Tempo")
        self.tap_btn.setToolTip("Tap repeatedly to set BPM")
        self.tap_btn.clicked.connect(self._on_tap)
        row1.addWidget(self.tap_btn)

        layout.addLayout(row1)

        # ── Row 2: BPM slider · half/double · sig · start ─────────────────
        row2 = QHBoxLayout()
        row2.setSpacing(10)

        slow_btn = QPushButton("÷2")
        slow_btn.setFixedWidth(36)
        slow_btn.setToolTip("Half tempo")
        slow_btn.clicked.connect(lambda: self.set_bpm(self.metro.bpm / 2))
        row2.addWidget(slow_btn)

        self.bpm_slider = QSlider(Qt.Orientation.Horizontal)
        self.bpm_slider.setRange(20, 300)
        self.bpm_slider.setValue(120)
        self.bpm_slider.setToolTip("Drag to adjust BPM")
        self.bpm_slider.valueChanged.connect(lambda v: self.set_bpm(float(v)))
        row2.addWidget(self.bpm_slider, 1)

        fast_btn = QPushButton("×2")
        fast_btn.setFixedWidth(36)
        fast_btn.setToolTip("Double tempo")
        fast_btn.clicked.connect(lambda: self.set_bpm(self.metro.bpm * 2))
        row2.addWidget(fast_btn)

        sig_label = QLabel("Time sig:")
        sig_label.setStyleSheet(f"color: {_C['text_dim']};")
        row2.addWidget(sig_label)

        self.sig_combo = QComboBox()
        self.sig_combo.addItems(["4/4", "3/4", "2/4", "6/8"])
        self.sig_combo.setFixedWidth(70)
        self.sig_combo.currentTextChanged.connect(self._on_sig_changed)
        row2.addWidget(self.sig_combo)

        self.start_btn = QPushButton("▶  Start")
        self.start_btn.setObjectName("metroStartBtn")
        self.start_btn.clicked.connect(self._on_toggle)
        row2.addWidget(self.start_btn)

        self.sync_btn = QPushButton("Sync")
        self.sync_btn.setCheckable(True)
        self.sync_btn.setEnabled(False)
        self.sync_btn.setToolTip("Auto-start metronome phase-aligned with song on Play")
        row2.addWidget(self.sync_btn)

        layout.addLayout(row2)

    # ---------------------------------------------------------------- public

    @property
    def beat_phase(self) -> float:
        return self._beat_phase

    def set_bpm(self, bpm: float):
        bpm = max(20.0, min(300.0, float(bpm)))
        self.metro.set_bpm(bpm)
        self.bpm_label.setText(f"{bpm:.1f}")
        self.bpm_slider.blockSignals(True)
        self.bpm_slider.setValue(int(round(bpm)))
        self.bpm_slider.blockSignals(False)

    def flash_beat(self, beat_num: int, n_beats: int, accent: bool):
        self.beat_indicator.flash(beat_num, n_beats, accent)

    def enable_detect(self, enabled: bool):
        self.detect_btn.setEnabled(enabled and self._detect_worker is None)

    def run_detect(self, file_path: str):
        if self._detect_worker is not None:
            return
        self.detect_btn.setEnabled(False)
        self.detect_btn.setText("Detecting…")
        self._detect_worker = BPMDetectWorker(file_path)
        self._detect_worker.bpm_detected.connect(self._on_detected)
        self._detect_worker.error_occurred.connect(self._on_detect_error)
        self._detect_worker.start()

    # ---------------------------------------------------------------- slots

    def _on_detect_clicked(self):
        self.detect_requested.emit()

    def _on_detected(self, bpm: float, phase: float):
        self._beat_phase = phase
        self.set_bpm(bpm)
        self.detect_btn.setText("Detect BPM")
        self.detect_btn.setEnabled(True)
        self.sync_btn.setEnabled(True)
        self._detect_worker = None

    def _on_detect_error(self, error: str):
        self.detect_btn.setText("Detect BPM")
        self.detect_btn.setEnabled(True)
        self._detect_worker = None
        QMessageBox.warning(self, "BPM Detection Failed", error)

    def _on_sig_changed(self, text: str):
        top = int(text.split("/")[0])
        self.metro.set_beats_per_bar(top)

    def _on_toggle(self):
        if self.metro.is_playing:
            self.metro.stop()
            self.start_btn.setText("▶  Start")
            self.beat_indicator.reset()
        else:
            self.metro.start()
            self.start_btn.setText("⏹  Stop")

    def update_start_btn(self):
        """Sync the Start/Stop button label to the current metronome state."""
        if self.metro.is_playing:
            self.start_btn.setText("⏹  Stop")
        else:
            self.start_btn.setText("▶  Start")
            self.beat_indicator.reset()

    def _on_tap(self):
        now = time.monotonic()
        self._tap_times = [t for t in self._tap_times if now - t < 3.0]
        self._tap_times.append(now)
        if len(self._tap_times) >= 2:
            intervals = np.diff(self._tap_times[-8:])
            avg = float(np.mean(intervals[-4:]))
            if avg > 0:
                self.set_bpm(60.0 / avg)


# ═══════════════════════════════════════════════════════════════ Stem widgets

class StemRow(QWidget):
    def __init__(self, name: str, player: StemPlayer, parent=None):
        super().__init__(parent)
        self.name = name
        self.player = player
        color = STEM_COLORS.get(name, _C["accent"])

        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 2)
        outer.setSpacing(3)

        # Top: label + waveform
        top = QHBoxLayout()
        top.setSpacing(8)
        top.setContentsMargins(0, 0, 0, 0)

        label = QLabel(name.capitalize())
        label.setFixedWidth(56)
        label.setStyleSheet(f"color: {color}; font-weight: bold; font-size: 13px;")
        top.addWidget(label)

        self.waveform = WaveformWidget(color)
        top.addWidget(self.waveform, 1)
        outer.addLayout(top)

        # Bottom: vol slider + M/S
        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        bottom.setContentsMargins(0, 0, 0, 0)
        bottom.addSpacing(64)

        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setValue(100)
        self.vol_slider.setEnabled(False)
        self.vol_slider.valueChanged.connect(self._vol_changed)
        bottom.addWidget(self.vol_slider, 1)

        self.vol_label = QLabel("100%")
        self.vol_label.setFixedWidth(38)
        self.vol_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.vol_label.setStyleSheet(f"color: {_C['text_dim']}; font-size: 12px;")
        bottom.addWidget(self.vol_label)

        self.mute_btn = QPushButton("M")
        self.mute_btn.setObjectName("muteBtn")
        self.mute_btn.setCheckable(True)
        self.mute_btn.setFixedSize(32, 32)
        self.mute_btn.setEnabled(False)
        self.mute_btn.setToolTip("Mute")
        self.mute_btn.toggled.connect(self._mute_toggled)
        bottom.addWidget(self.mute_btn)

        self.solo_btn = QPushButton("S")
        self.solo_btn.setObjectName("soloBtn")
        self.solo_btn.setCheckable(True)
        self.solo_btn.setFixedSize(32, 32)
        self.solo_btn.setEnabled(False)
        self.solo_btn.setToolTip("Solo")
        bottom.addWidget(self.solo_btn)
        outer.addLayout(bottom)

    def set_enabled(self, enabled: bool):
        self.vol_slider.setEnabled(enabled)
        self.mute_btn.setEnabled(enabled)
        self.solo_btn.setEnabled(enabled)

    def reset(self):
        self.vol_slider.setValue(100)
        self.mute_btn.setChecked(False)
        self.mute_btn.setStyleSheet("")
        self.solo_btn.setChecked(False)
        self.solo_btn.setStyleSheet("")
        self.set_enabled(False)
        self.waveform.clear()

    def _vol_changed(self, value: int):
        self.vol_label.setText(f"{value}%")
        self.player.set_volume(self.name, value / 100.0)

    def _mute_toggled(self, checked: bool):
        self.player.set_mute(self.name, checked)
        self.mute_btn.setStyleSheet(
            f"background-color: {_C['warning']}; border-color: {_C['warning']};"
            if checked else ""
        )


# ═══════════════════════════════════════════════════════════════ Main window

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(640, 860)
        self.setStyleSheet(STYLESHEET)

        self._file_path: Optional[str] = None
        self._output_dir = str(OUTPUT_DIR)
        self._worker: Optional[ProcessingWorker] = None
        self._stems: Dict[str, Tuple[np.ndarray, int]] = {}
        self._seeking = False

        self.player = StemPlayer()
        self.metro = Metronome()
        self._build_ui()

        self._timer = QTimer(self)
        self._timer.setInterval(50)   # 50ms — fast enough for beat flash
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ───────────────────────────────────────────────────────────── build UI

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        # Header
        header = QLabel(APP_NAME)
        header.setStyleSheet(f"font-size: 22px; font-weight: bold; color: {_C['text']};")
        layout.addWidget(header)

        sub = QLabel("Powered by Meta Demucs  •  htdemucs model")
        sub.setStyleSheet(f"font-size: 11px; color: {_C['text_dim']};")
        layout.addWidget(sub)

        # Drop zone
        self.drop_zone = DropZone()
        self.drop_zone.set_file_callback(self._on_file_selected)
        layout.addWidget(self.drop_zone)

        self._file_info = QLabel("")
        self._file_info.setStyleSheet(f"font-size: 12px; color: {_C['text_dim']};")
        layout.addWidget(self._file_info)

        # Process group
        proc_group = QGroupBox("Process")
        proc_layout = QVBoxLayout(proc_group)
        proc_layout.setSpacing(8)

        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(10)
        model_label = QLabel("Model:")
        model_label.setStyleSheet(f"color: {_C['text_dim']};")
        ctrl_row.addWidget(model_label)
        self.model_combo = QComboBox()
        self.model_combo.addItems(SUPPORTED_MODELS)
        ctrl_row.addWidget(self.model_combo)
        ctrl_row.addStretch()
        self.start_btn = QPushButton("Start Splitting")
        self.start_btn.setObjectName("startBtn")
        self.start_btn.setEnabled(False)
        self.start_btn.clicked.connect(self._on_start)
        ctrl_row.addWidget(self.start_btn)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setObjectName("cancelBtn")
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self._on_cancel)
        ctrl_row.addWidget(self.cancel_btn)
        proc_layout.addLayout(ctrl_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setVisible(False)
        proc_layout.addWidget(self.progress_bar)
        self.status_label = QLabel("")
        self.status_label.setStyleSheet(f"font-size: 12px; color: {_C['text_dim']};")
        self.status_label.setVisible(False)
        proc_layout.addWidget(self.status_label)
        layout.addWidget(proc_group)

        # Stems group
        stems_group = QGroupBox("Stems")
        stems_layout = QVBoxLayout(stems_group)
        stems_layout.setSpacing(4)

        transport = QHBoxLayout()
        transport.setSpacing(8)
        self.play_btn = QPushButton("▶")
        self.play_btn.setObjectName("playBtn")
        self.play_btn.setFixedSize(52, 36)
        self.play_btn.setEnabled(False)
        self.play_btn.setToolTip("Play / Pause")
        self.play_btn.clicked.connect(self._on_play_pause)
        transport.addWidget(self.play_btn)
        self.stop_btn = QPushButton("⏹")
        self.stop_btn.setFixedSize(36, 36)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setToolTip("Stop")
        self.stop_btn.clicked.connect(self._on_stop)
        transport.addWidget(self.stop_btn)
        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setStyleSheet(
            f"font-family: monospace; font-size: 13px; color: {_C['text_dim']};"
        )
        transport.addWidget(self.time_label)
        transport.addStretch()
        stems_layout.addLayout(transport)

        self.seek_slider = QSlider(Qt.Orientation.Horizontal)
        self.seek_slider.setRange(0, 10000)
        self.seek_slider.setEnabled(False)
        self.seek_slider.sliderPressed.connect(self._seek_start)
        self.seek_slider.sliderReleased.connect(self._seek_end)
        stems_layout.addWidget(self.seek_slider)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {_C['border']};")
        stems_layout.addWidget(sep)

        stem_order = ["vocals", "drums", "bass", "other"]
        self._stem_rows: Dict[str, StemRow] = {}
        for name in stem_order:
            row = StemRow(name, self.player)
            row.solo_btn.toggled.connect(
                lambda checked, n=name: self._on_solo_toggled(n, checked)
            )
            self._stem_rows[name] = row
            stems_layout.addWidget(row)
            if name != stem_order[-1]:
                div = QFrame()
                div.setFrameShape(QFrame.Shape.HLine)
                div.setStyleSheet(f"color: {_C['border']}; max-height: 1px;")
                stems_layout.addWidget(div)

        layout.addWidget(stems_group)

        # Metronome group
        self.metro_widget = MetronomeWidget(self.metro)
        self.metro_widget.detect_requested.connect(self._on_detect_bpm)
        layout.addWidget(self.metro_widget)

        # Output group
        out_group = QGroupBox("Output")
        out_layout = QHBoxLayout(out_group)
        out_layout.setSpacing(10)
        self.out_label = QLabel(self._output_dir)
        self.out_label.setStyleSheet(
            f"font-size: 12px; color: {_C['text_dim']}; background: {_C['surface2']};"
            "border-radius: 4px; padding: 4px 8px;"
        )
        self.out_label.setWordWrap(False)
        out_layout.addWidget(self.out_label, 1)
        change_btn = QPushButton("Change")
        change_btn.setFixedWidth(80)
        change_btn.clicked.connect(self._on_change_output)
        out_layout.addWidget(change_btn)
        self.export_btn = QPushButton("Open Folder")
        self.export_btn.setFixedWidth(100)
        self.export_btn.setEnabled(False)
        self.export_btn.clicked.connect(self._on_open_folder)
        out_layout.addWidget(self.export_btn)
        layout.addWidget(out_group)
        layout.addStretch()

    # ───────────────────────────────────────────────────────────── file

    def _on_file_selected(self, path: str):
        self._file_path = path
        self.start_btn.setEnabled(True)
        self.metro_widget.enable_detect(True)
        try:
            import soundfile as sf
            info = sf.info(path)
            self._file_info.setText(
                f"Duration: {_fmt_time(info.duration)}  •  "
                f"Sample rate: {info.samplerate} Hz  •  "
                f"Channels: {info.channels}"
            )
        except Exception:
            self._file_info.setText("")

    # ───────────────────────────────────────────────────────────── processing

    def _on_start(self):
        if not self._file_path:
            return
        self._reset_stems()
        model = self.model_combo.currentText()
        self._worker = ProcessingWorker(self._file_path, model, self._output_dir)
        self._worker.progress_updated.connect(self._on_progress)
        self._worker.processing_complete.connect(self._on_complete)
        self._worker.error_occurred.connect(self._on_error)
        self.start_btn.setEnabled(False)
        self.cancel_btn.setVisible(True)
        self.progress_bar.setVisible(True)
        self.status_label.setVisible(True)
        self.progress_bar.setValue(0)
        self._worker.start()

    def _on_cancel(self):
        if self._worker:
            self._worker.cancel()
            self._worker.wait()
        self._processing_done()
        self.status_label.setText("Cancelled.")

    @pyqtSlot(int, str)
    def _on_progress(self, pct: int, message: str):
        self.status_label.setText(message)
        if pct == -1:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(pct)

    @pyqtSlot(dict)
    def _on_complete(self, stems: dict):
        self._stems = stems
        self._processing_done()
        self.player.load_stems(stems)
        for name, row in self._stem_rows.items():
            if name in stems:
                row.set_enabled(True)
                audio, _sr = stems[name]
                row.waveform.set_audio(audio)
            else:
                row.set_enabled(False)
        self.play_btn.setEnabled(True)
        self.stop_btn.setEnabled(True)
        self.seek_slider.setEnabled(True)
        self.export_btn.setEnabled(True)

    @pyqtSlot(str)
    def _on_error(self, error: str):
        self._processing_done()
        QMessageBox.critical(self, "Processing Error", error)

    def _processing_done(self):
        self.start_btn.setEnabled(bool(self._file_path))
        self.cancel_btn.setVisible(False)
        self.progress_bar.setRange(0, 100)

    # ───────────────────────────────────────────────────────────── playback

    def _on_play_pause(self):
        if self.player.is_playing:
            self.player.pause()
            self.play_btn.setText("▶")
            if self.metro_widget.sync_btn.isChecked():
                self.metro.stop()
                self.metro_widget.update_start_btn()
        else:
            self.player.play()
            self.play_btn.setText("⏸")
            if self.metro_widget.sync_btn.isChecked():
                self._start_metro_synced(self.player.position_seconds())

    def _on_stop(self):
        self.player.stop()
        self.play_btn.setText("▶")
        self.seek_slider.setValue(0)
        dur = self.player.duration_seconds()
        self.time_label.setText(f"00:00 / {_fmt_time(dur)}")
        for row in self._stem_rows.values():
            row.waveform.set_position(0.0)
        if self.metro_widget.sync_btn.isChecked():
            self.metro.stop()
            self.metro_widget.update_start_btn()

    def _seek_start(self):
        self._seeking = True

    def _seek_end(self):
        fraction = self.seek_slider.value() / 10000.0
        self.player.seek(fraction)
        self._seeking = False
        for row in self._stem_rows.values():
            row.waveform.set_position(fraction)
        if self.metro_widget.sync_btn.isChecked() and self.player.is_playing:
            self._start_metro_synced(self.player.position_seconds())

    def _start_metro_synced(self, song_pos: float):
        """Start the metronome phase-aligned with the song's beat grid."""
        from src.audio.player import BLOCK_SIZE, PLAYBACK_SAMPLE_RATE
        # position_seconds() tracks the write-ahead buffer; subtract one block
        # so the reference matches what the user actually hears.
        heard_pos = max(0.0, song_pos - BLOCK_SIZE / PLAYBACK_SAMPLE_RATE)
        beat_phase = self.metro_widget.beat_phase
        beat_interval = 60.0 / self.metro.bpm
        cycle_pos = (heard_pos - beat_phase) % beat_interval
        initial_delay = beat_interval - cycle_pos
        if initial_delay < 0.05:
            initial_delay += beat_interval
        beat_offset = int((heard_pos - beat_phase) / beat_interval)
        self.metro.start(initial_delay=initial_delay, beat_offset=beat_offset)
        self.metro_widget.update_start_btn()

    # ───────────────────────────────────────────────────────────── timer tick

    def _tick(self):
        """50ms timer: update playback UI + poll metronome beat."""
        self._update_playback_ui()
        self._poll_metronome()

    def _update_playback_ui(self):
        if not self.player.has_stems():
            return
        if not self.player.is_playing and self.play_btn.text() == "⏸":
            self.play_btn.setText("▶")
        pos = self.player.position_seconds()
        dur = self.player.duration_seconds()
        self.time_label.setText(f"{_fmt_time(pos)} / {_fmt_time(dur)}")
        if not self._seeking and dur > 0:
            self.seek_slider.blockSignals(True)
            self.seek_slider.setValue(int(pos / dur * 10000))
            self.seek_slider.blockSignals(False)
            fraction = pos / dur
            for row in self._stem_rows.values():
                row.waveform.set_position(fraction)

    def _poll_metronome(self):
        if self.metro.beat_fired:
            self.metro.beat_fired = False
            self.metro_widget.flash_beat(
                self.metro.beat_number,
                self.metro.beats_per_bar,
                self.metro.beat_is_accent,
            )

    # ───────────────────────────────────────────────────────────── solo

    def _on_solo_toggled(self, name: str, checked: bool):
        if checked:
            for stem_name, row in self._stem_rows.items():
                if stem_name != name and row.solo_btn.isChecked():
                    row.solo_btn.blockSignals(True)
                    row.solo_btn.setChecked(False)
                    row.solo_btn.setStyleSheet("")
                    row.solo_btn.blockSignals(False)
                    self.player.set_solo(stem_name, False)
        style = (
            f"background-color: {_C['success']}; border-color: {_C['success']};"
            if checked else ""
        )
        self._stem_rows[name].solo_btn.setStyleSheet(style)
        self.player.set_solo(name, checked)

    # ───────────────────────────────────────────────────────────── BPM detect

    def _on_detect_bpm(self):
        if self._file_path:
            self.metro_widget.run_detect(self._file_path)

    # ───────────────────────────────────────────────────────────── output

    def _on_change_output(self):
        path = QFileDialog.getExistingDirectory(
            self, "Select Output Folder", self._output_dir
        )
        if path:
            self._output_dir = path
            self.out_label.setText(path)

    def _on_open_folder(self):
        import subprocess, sys
        folder = self._output_dir
        if sys.platform == "win32":
            subprocess.Popen(["explorer", folder])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])

    # ───────────────────────────────────────────────────────────── helpers

    def _reset_stems(self):
        self.player.stop()
        self.play_btn.setText("▶")
        self.play_btn.setEnabled(False)
        self.stop_btn.setEnabled(False)
        self.seek_slider.setEnabled(False)
        self.seek_slider.setValue(0)
        self.time_label.setText("00:00 / 00:00")
        self.export_btn.setEnabled(False)
        for row in self._stem_rows.values():
            row.reset()

    def closeEvent(self, event):
        self._timer.stop()
        self.player.cleanup()
        self.metro.cleanup()
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait()
        super().closeEvent(event)


# ═══════════════════════════════════════════════════════════════ Drop zone

class DropZone(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setMinimumHeight(110)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._file_callback = None
        self._apply_idle_style()

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(4)

        self._icon = QLabel("🎵")
        self._icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon.setStyleSheet("font-size: 28px; background: transparent;")

        self._title = QLabel("Drop audio file here")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title.setStyleSheet(
            f"font-size: 15px; font-weight: bold; color: {_C['text']}; background: transparent;"
        )

        self._sub = QLabel("or click to browse  •  MP3, WAV, FLAC, OGG, M4A")
        self._sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._sub.setStyleSheet(
            f"font-size: 11px; color: {_C['text_dim']}; background: transparent;"
        )

        layout.addWidget(self._icon)
        layout.addWidget(self._title)
        layout.addWidget(self._sub)

    def set_file_callback(self, cb):
        self._file_callback = cb

    def _apply_idle_style(self):
        self.setStyleSheet(
            f"QFrame {{ background-color: {_C['surface']}; border: 2px dashed {_C['border']}; border-radius: 10px; }}"
            f"QFrame:hover {{ border-color: {_C['accent']}; }}"
        )

    def _apply_hover_style(self):
        self.setStyleSheet(
            f"QFrame {{ background-color: {_C['surface']}; border: 2px dashed {_C['accent']}; border-radius: 10px; }}"
        )

    def mousePressEvent(self, event):
        formats = " ".join(f"*{ext}" for ext in SUPPORTED_FORMATS)
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Audio File", str(Path.home()), f"Audio Files ({formats})"
        )
        if path:
            self._accept_file(path)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._apply_hover_style()

    def dragLeaveEvent(self, _event):
        self._apply_idle_style()

    def dropEvent(self, event: QDropEvent):
        self._apply_idle_style()
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if Path(path).suffix.lower() in SUPPORTED_FORMATS:
                self._accept_file(path)

    def _accept_file(self, path: str):
        name = Path(path).name
        self._icon.setText("✅")
        self._title.setText(name)
        self._sub.setText("Click to change file")
        if self._file_callback:
            self._file_callback(path)
