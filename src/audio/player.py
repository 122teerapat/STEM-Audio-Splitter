import logging
import threading
from typing import Dict, Optional, Tuple

import numpy as np

try:
    import sounddevice as sd
    SOUNDDEVICE_AVAILABLE = True
except ImportError:
    SOUNDDEVICE_AVAILABLE = False

logger = logging.getLogger(__name__)

PLAYBACK_SAMPLE_RATE = 44100
BLOCK_SIZE = 4096


class StemPlayer:
    def __init__(self):
        if not SOUNDDEVICE_AVAILABLE:
            raise RuntimeError(
                "sounddevice is not installed. Run: pip install sounddevice"
            )

        self._lock = threading.Lock()
        self._stems: Dict[str, np.ndarray] = {}  # name -> [samples, 2] float32
        self._volumes: Dict[str, float] = {}
        self._muted: Dict[str, bool] = {}
        self._solo: Optional[str] = None
        self._position: int = 0
        self._playing: bool = False
        self._total_samples: int = 0
        self._stream: Optional[sd.OutputStream] = None

    def load_stems(self, stems: Dict[str, Tuple[np.ndarray, int]]):
        """Load stems: {name: (audio [channels, samples] float32, sample_rate)}"""
        self.stop()
        with self._lock:
            self._stems.clear()
            self._volumes.clear()
            self._muted.clear()
            self._solo = None

            for name, (audio, sr) in stems.items():
                audio = audio.astype(np.float32)

                if sr != PLAYBACK_SAMPLE_RATE:
                    audio = self._resample(audio, sr, PLAYBACK_SAMPLE_RATE)

                if audio.shape[0] == 1:
                    audio = np.vstack([audio, audio])
                elif audio.shape[0] > 2:
                    audio = audio[:2]

                # Store as [samples, channels] for efficient slicing in callback
                self._stems[name] = np.ascontiguousarray(audio.T)
                self._volumes[name] = 1.0
                self._muted[name] = False

            self._total_samples = max(
                (s.shape[0] for s in self._stems.values()), default=0
            )
            self._position = 0

    @staticmethod
    def _resample(audio: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
        try:
            from scipy import signal as sp
            n_out = int(audio.shape[1] * dst_sr / src_sr)
            out = np.zeros((audio.shape[0], n_out), dtype=np.float32)
            for ch in range(audio.shape[0]):
                out[ch] = sp.resample(audio[ch].astype(np.float64), n_out).astype(np.float32)
            return out
        except ImportError:
            import torch, torchaudio
            t = torchaudio.functional.resample(
                torch.from_numpy(audio), src_sr, dst_sr
            )
            return t.numpy()

    def _audio_callback(
        self, outdata: np.ndarray, frames: int, time_info, status
    ):
        with self._lock:
            if not self._playing or not self._stems:
                outdata.fill(0)
                return

            end = min(self._position + frames, self._total_samples)
            actual = end - self._position
            mixed = np.zeros((frames, 2), dtype=np.float32)

            for name, audio in self._stems.items():
                if self._muted.get(name, False):
                    continue
                if self._solo is not None and name != self._solo:
                    continue
                volume = self._volumes.get(name, 1.0)
                chunk = audio[self._position:end]
                if len(chunk) > 0:
                    mixed[:actual] += chunk * volume

            np.clip(mixed, -1.0, 1.0, out=mixed)
            outdata[:] = mixed
            self._position = end

            if self._position >= self._total_samples:
                self._playing = False
                self._position = 0

    def play(self):
        if not self._stems:
            return
        if self._stream is None or not self._stream.active:
            self._stream = sd.OutputStream(
                samplerate=PLAYBACK_SAMPLE_RATE,
                channels=2,
                dtype=np.float32,
                callback=self._audio_callback,
                blocksize=BLOCK_SIZE,
            )
            self._stream.start()
        self._playing = True

    def pause(self):
        self._playing = False

    def stop(self):
        self._playing = False
        self._position = 0
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    def seek(self, fraction: float):
        """Seek to position 0.0–1.0."""
        with self._lock:
            self._position = int(max(0.0, min(1.0, fraction)) * self._total_samples)

    def set_volume(self, name: str, volume: float):
        self._volumes[name] = max(0.0, min(1.0, volume))

    def set_mute(self, name: str, muted: bool):
        self._muted[name] = muted

    def set_solo(self, name: str, active: bool):
        with self._lock:
            self._solo = name if active else None

    @property
    def is_playing(self) -> bool:
        return self._playing

    @property
    def position(self) -> int:
        return self._position

    @property
    def total_samples(self) -> int:
        return self._total_samples

    def position_seconds(self) -> float:
        return self._position / PLAYBACK_SAMPLE_RATE

    def duration_seconds(self) -> float:
        return self._total_samples / PLAYBACK_SAMPLE_RATE

    def has_stems(self) -> bool:
        return bool(self._stems)

    def cleanup(self):
        self.stop()
