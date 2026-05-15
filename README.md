# STEM Audio Splitter

A desktop app that uses Meta's **Demucs** AI model to separate any song into individual stem tracks — Vocals, Drums, Bass, and Other instruments.

![Python](https://img.shields.io/badge/Python-3.8+-blue) ![PyQt6](https://img.shields.io/badge/GUI-PyQt6-green) ![Demucs](https://img.shields.io/badge/AI-Demucs_htdemucs-purple)

---

## Features

- **Drag & drop** MP3, WAV, FLAC, OGG, or M4A files
- **AI stem separation** via Meta's `htdemucs` model (GPU accelerated if available)
- **Multi-track mixer** — independent volume, mute, and solo per stem
- **Per-stem waveform display** with live playhead
- **Metronome** with BPM auto-detection, tap tempo, and phase-aligned sync to playback
- Dark theme UI

---

## Requirements

- Python 3.8+
- CUDA-capable GPU (optional — CPU fallback works, but is slower)

---

## Installation

```bash
# 1. Clone the repo
git clone https://github.com/jjsochue/STEM-Audio-Splitter.git
cd STEM-Audio-Splitter

# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate  # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt
```

> **Note:** PyTorch with CUDA support requires a separate install step on some systems.
> See [pytorch.org/get-started](https://pytorch.org/get-started/locally/) if you want GPU acceleration.

The Demucs model weights (~80 MB) are downloaded automatically on first run.

---

## Usage

```bash
python main.py
```

1. **Drop a file** onto the drop zone (or click to browse)
2. Click **Start Splitting** — processing takes 30 s to 2 min depending on hardware
3. Use the **stem controls** to play, mute, solo, or adjust volume per track
4. Click **Open Folder** to access the saved stem files

### Metronome

- **Detect BPM** — auto-detects tempo from the loaded file
- **Tap Tempo** — click repeatedly to set BPM manually
- **Sync** — when checked, the metronome auto-starts phase-aligned with the song every time you press Play

---

## Project Structure

```
STEM-Audio-Splitter/
├── main.py                  # Entry point
├── requirements.txt
├── src/
│   ├── audio/
│   │   ├── processor.py     # Demucs wrapper (QThread)
│   │   ├── player.py        # Multi-track sounddevice mixer
│   │   └── metronome.py     # Threaded metronome + BPM detection
│   ├── gui/
│   │   └── main_window.py   # PyQt6 main window
│   └── utils/
│       └── config.py        # Colors, constants
└── outputs/                 # Separated stems saved here
```

---

## Output

Stems are saved to `~/Music/STEM Splits/<song name>/` by default. You can change the output folder from the app's Output section.

Each stem is saved as a WAV file:

```
vocals.wav
drums.wav
bass.wav
other.wav
```

---

## License

MIT
