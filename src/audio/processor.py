import logging
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import soundfile as sf
import torch
import torchaudio
from PyQt6.QtCore import QThread, pyqtSignal

logger = logging.getLogger(__name__)


def _load_audio(path: str):
    """Load audio via soundfile (supports MP3/WAV/FLAC/OGG), returns (tensor [ch, samples], sr)."""
    data, sr = sf.read(path, always_2d=True, dtype="float32")
    # data: [samples, channels] → tensor [channels, samples]
    return torch.from_numpy(data.T.copy()), sr



class ProcessingWorker(QThread):
    progress_updated = pyqtSignal(int, str)   # percent (-1 = indeterminate), message
    processing_complete = pyqtSignal(dict)    # {stem_name: (audio [ch, samples], sr)}
    error_occurred = pyqtSignal(str)

    def __init__(self, file_path: str, model_name: str, output_dir: str):
        super().__init__()
        self.file_path = file_path
        self.model_name = model_name
        self.output_dir = Path(output_dir)
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            self._process()
        except MemoryError:
            self.error_occurred.emit("Out of memory. Try a shorter audio file.")
        except Exception as e:
            logger.exception("Processing failed")
            self.error_occurred.emit(str(e))

    def _process(self):
        from demucs.apply import apply_model
        from demucs.pretrained import get_model

        self.progress_updated.emit(5, "Loading model (first run downloads ~80MB)...")
        device = "cuda" if torch.cuda.is_available() else "cpu"
        model = get_model(self.model_name)
        model.to(device)
        model.eval()

        if self._cancelled:
            return

        self.progress_updated.emit(20, "Loading audio file...")
        wav, sr = _load_audio(self.file_path)

        if sr != model.samplerate:
            wav = torchaudio.functional.resample(wav, sr, model.samplerate)

        if wav.shape[0] == 1:
            wav = wav.repeat(2, 1)
        elif wav.shape[0] > 2:
            wav = wav[:2]

        wav = wav.to(device)

        if self._cancelled:
            return

        self.progress_updated.emit(-1, f"Separating stems on {device.upper()} (this may take a while)...")

        with torch.no_grad():
            sources = apply_model(
                model,
                wav.unsqueeze(0),
                device=device,
                progress=False,
                num_workers=0,
            )

        sources = sources.squeeze(0).cpu().numpy()  # [stems, channels, samples]

        if self._cancelled:
            return

        self.progress_updated.emit(80, "Saving stems to disk...")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        stem_base = Path(self.file_path).stem
        result: Dict[str, Tuple[np.ndarray, int]] = {}

        for i, stem_name in enumerate(model.sources):
            audio = sources[i]  # [channels, samples]
            result[stem_name] = (audio, model.samplerate)

            out_path = self.output_dir / f"{stem_base}_{stem_name}.wav"
            sf.write(str(out_path), audio.T, model.samplerate)

            pct = 80 + int((i + 1) / len(model.sources) * 18)
            self.progress_updated.emit(pct, f"Saved {stem_name}.wav")

        self.progress_updated.emit(100, f"Done! Stems saved to: {self.output_dir}")
        self.processing_complete.emit(result)
