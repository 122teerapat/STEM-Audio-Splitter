import threading
import time
from typing import Optional, Tuple

import numpy as np

try:
    import sounddevice as sd
    _HAS_SD = True
except ImportError:
    _HAS_SD = False

METRO_SR = 44100


def _make_click(freq: float, vol: float, dur: float = 0.025) -> np.ndarray:
    """Stereo click: [samples, 2] float32."""
    t = np.linspace(0, dur, int(dur * METRO_SR), endpoint=False)
    env = np.exp(-t * 110.0)
    mono = (np.sin(2 * np.pi * freq * t) * env * vol).astype(np.float32)
    return np.column_stack([mono, mono])


_CLICK_HIGH = _make_click(1300, 0.9)   # accented downbeat
_CLICK_LOW  = _make_click(800,  0.65)  # regular beat


class BPMDetector:
    @staticmethod
    def detect(file_path: str) -> Tuple[float, float]:
        """Detect BPM and first-beat offset. Returns (bpm, beat_phase_seconds)."""
        import librosa
        import soundfile as sf
        audio, sr = sf.read(file_path, always_2d=True, dtype="float32")
        mono = audio.mean(axis=1)  # [samples, ch] → mono
        tempo, beats = librosa.beat.beat_track(y=mono, sr=sr, units="samples")
        bpm = float(np.atleast_1d(tempo)[0])
        beat_phase = float(beats[0]) / sr if len(beats) > 0 else 0.0
        return bpm, beat_phase


class Metronome:
    """Threaded metronome with per-beat GUI notification flags."""

    def __init__(self):
        self._bpm: float = 120.0
        self._beats_per_bar: int = 4
        self._playing: bool = False
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._beat_count: int = 0

        # GUI polling flags — set by metronome thread, cleared by GUI timer
        self.beat_fired: bool = False
        self.beat_is_accent: bool = False
        self.beat_number: int = 0   # 0-indexed position within bar

    # ---------------------------------------------------------------- props

    @property
    def bpm(self) -> float:
        return self._bpm

    @property
    def beats_per_bar(self) -> int:
        return self._beats_per_bar

    @property
    def is_playing(self) -> bool:
        return self._playing

    # ---------------------------------------------------------------- control

    def set_bpm(self, bpm: float):
        self._bpm = max(20.0, min(300.0, float(bpm)))

    def set_beats_per_bar(self, n: int):
        self._beats_per_bar = max(1, n)

    def start(self, initial_delay: float = 0.0, beat_offset: int = 0):
        if self._playing:
            self.stop()
        self._beat_count = beat_offset
        # Compute absolute first-beat time BEFORE thread creation so thread
        # startup latency (5-20 ms) doesn't shift the beat.
        first_beat_time = time.perf_counter() + initial_delay
        stop_event = threading.Event()
        self._stop_event = stop_event
        self._playing = True
        self._thread = threading.Thread(
            target=self._run, args=(stop_event, first_beat_time), daemon=True
        )
        self._thread.start()

    def stop(self):
        self._playing = False
        self._stop_event.set()
        self._beat_count = 0

    def cleanup(self):
        self.stop()

    # ---------------------------------------------------------------- thread

    def _run(self, stop_event: threading.Event, first_beat_time: float):
        next_beat = first_beat_time
        while not stop_event.is_set():
            delay = next_beat - time.perf_counter()
            if delay > 0:
                stop_event.wait(delay)
            if stop_event.is_set():
                break

            beat_in_bar = self._beat_count % self._beats_per_bar
            is_accent = beat_in_bar == 0
            click = _CLICK_HIGH if is_accent else _CLICK_LOW

            if _HAS_SD:
                try:
                    sd.play(click, samplerate=METRO_SR, blocking=False)
                except Exception:
                    pass

            self.beat_number = beat_in_bar
            self.beat_is_accent = is_accent
            self.beat_fired = True
            self._beat_count += 1
            next_beat += 60.0 / self._bpm
