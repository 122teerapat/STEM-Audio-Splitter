# claude.md - STEM Audio Splitter GUI

## Project Overview
Build a desktop GUI application that uses the **Demucs** AI model to split audio files into individual STEM tracks (Vocals, Drums, Bass, Other).

**Target**: Functional MVP in one session with PyQt6 GUI + Demucs backend

---

## Core Requirements

### Must-Have Features
1. ✅ File input (drag-drop MP3/WAV support)
2. ✅ Audio separation using Demucs model
3. ✅ Individual stem playback with volume control
4. ✅ Save separated stems to output folder
5. ✅ Progress indicator during processing
6. ✅ Error handling & user feedback

### Nice-to-Have (Phase 2)
- [ ] Batch processing
- [ ] Real-time waveform visualization
- [ ] Advanced export options
- [ ] Processing history

---

## Technology Choices

### GUI Framework: PyQt6
**Why**: Native look, feature-rich, good audio widget ecosystem
```
Alternative: PySimpleGUI (simpler), Tkinter (built-in, basic)
```

### Audio Separation: Demucs
**Why**: State-of-the-art quality, Meta research, easy API
```
Model: demucs_extra (high quality)
Alternative: spleeter (Spotify), UMX (faster)
```

### Audio Playback: pygame or simpleaudio
**Why**: Simple, cross-platform, minimal setup
```
Alternative: pyaudio + scipy
```

---

## Project Structure

```
stem-audio-splitter/
├── main.py                    # Entry point
├── requirements.txt           # Dependencies
├── README.md                  # User guide
├── src/
│   ├── gui/
│   │   ├── __init__.py
│   │   └── main_window.py    # PyQt6 main GUI
│   ├── audio/
│   │   ├── __init__.py
│   │   ├── processor.py      # Demucs wrapper
│   │   └── player.py         # Audio playback
│   └── utils/
│       ├── __init__.py
│       └── config.py         # Settings
├── tests/
│   └── test_processor.py
├── assets/
│   └── sample_audio.mp3      # Test file
└── outputs/                   # Generated stems (gitignore)
```

---

## Dependencies

### Required
```
torch>=2.0.0              # Deep learning
torchaudio>=2.0.0         # Audio utilities
demucs>=4.0.0             # Source separation
PyQt6>=6.4.0              # GUI
librosa>=0.10.0           # Audio analysis
numpy>=1.21.0             # Numerical ops
```

### Optional
```
soundfile>=0.12.0         # WAV/FLAC support
pydub>=0.25.0             # Audio conversion
pygame>=2.1.0             # Alternative audio playback
```

**Installation**:
```bash
pip install torch torchaudio demucs PyQt6 librosa numpy soundfile
```

---

## Implementation Phases

### Phase 1: Backend (Audio Processing)
**File**: `src/audio/processor.py`

```python
# Key functions:
- load_audio(path) → audio tensor
- process_stems(audio) → (vocals, drums, bass, other)
- save_stems(stems, output_dir) → None
```

**Requirements**:
- Load Demucs model on first run (auto-download weights)
- Support MP3, WAV, FLAC, OGG
- Handle variable sample rates
- Show progress (with callback function)
- GPU fallback to CPU

---

### Phase 2: GUI (Main Window)
**File**: `src/gui/main_window.py`

**Key Components**:
1. **File Input Widget**
   - Drag-and-drop target
   - File browser button
   - File info display

2. **Processing Panel**
   - Start/Stop buttons
   - Progress bar
   - Status messages
   - Model selector dropdown

3. **Playback Panel**
   - 4 stems as individual buttons/sliders
   - Play/pause/stop
   - Volume sliders per stem
   - Solo/mute buttons

4. **Output Management**
   - Output folder selector
   - Export button
   - File listing

**GUI Layout** (Suggested):
```
┌─────────────────────────────────────────┐
│  STEM Audio Splitter                    │
├─────────────────────────────────────────┤
│  [Drop file here] [Browse...]           │
│  File: sample.mp3 (Duration: 3:45)      │
├─────────────────────────────────────────┤
│  [Start Splitting] [⏸ Pause] [⏹ Cancel]│
│  Progress: ████████░░░░░░ 60%           │
│  Status: Processing drums...             │
├─────────────────────────────────────────┤
│  🎤 Vocals    [▶] Vol: ████░░ [M] [S]  │
│  🥁 Drums     [▶] Vol: ████░░ [M] [S]  │
│  🎸 Bass      [▶] Vol: ████░░ [M] [S]  │
│  🎹 Other     [▶] Vol: ████░░ [M] [S]  │
├─────────────────────────────────────────┤
│  Output: /path/to/output [Change]       │
│                            [Export All]  │
└─────────────────────────────────────────┘
```

---

### Phase 3: Audio Playback
**File**: `src/audio/player.py`

```python
# Simple pygame-based player:
- play_audio(stem_data, sample_rate)
- pause()
- stop()
- set_volume(level)
```

**Simplified Approach**:
- Use pygame.mixer for simplicity
- Only allow one stem playing at a time (MVP)
- Phase 2: Add multi-track mixing

---

### Phase 4: Integration & Polish
- Connect all modules
- Error handling & validation
- Logging
- Packaging with PyInstaller

---

## Claude Code Implementation Guide

### Step 1: Start with Backend
```bash
# Create structure and processor.py first
# Test with sample audio before GUI
```

**What Claude Code should do**:
1. Create `requirements.txt` with all dependencies
2. Write `src/audio/processor.py` with Demucs integration
3. Test with a sample MP3 file
4. Implement progress callback

### Step 2: Build GUI Skeleton
Create `src/gui/main_window.py`:
1. Basic PyQt6 window with central widget
2. File drop zone (QDropZone or custom)
3. Button layout for start/stop
4. Progress bar
5. Status label

### Step 3: Wire Up Processing
- Connect GUI buttons to processor functions
- Use QThread to avoid freezing UI
- Emit signals for progress updates
- Display completion message

### Step 4: Add Playback
- Load processed stems into memory
- Create simple player with volume sliders
- Connect to PyQt6 buttons

### Step 5: Final Polish
- Icons and styling
- Error dialogs
- File naming conventions
- Output folder management

---

## Key Implementation Details

### Threading (Critical!)
```python
# Main GUI must run on QThread to prevent freezing
# Processing should run in QThread.start()
# Emit signals: progress_updated, processing_complete, error_occurred
```

### Audio File Handling
```python
# Demucs expects:
# - Audio as torch.Tensor (shape: [channels, samples])
# - Sample rate: typically 16000 Hz (resample if needed)
# - Mono or stereo (supports both)
```

### Error Handling
```python
# Must catch:
- FileNotFoundError (invalid input)
- OutOfMemoryError (large files)
- RuntimeError (model loading failures)
- UnicodeError (path issues on Windows)
```

### Performance Optimization
```python
# GPU check on startup
# Model caching (don't reload each time)
# Optional: Chunked processing for large files
# Optional: Audio normalization pre/post processing
```

---

## Testing Strategy

### Unit Tests (test_processor.py)
```python
def test_load_audio()
def test_demucs_inference()
def test_stem_saving()
def test_audio_normalization()
```

### Manual Testing
1. Test with different audio formats (mp3, wav, flac)
2. Test with 10s, 1min, 5min+ files
3. Test GPU/CPU fallback
4. Test invalid files
5. Test drag-and-drop on different OS

---

## Deployment

### Windows/macOS/Linux
```bash
pip install pyinstaller
pyinstaller --onefile --add-data "src:src" main.py
# Creates: dist/main.exe (or .app on macOS)
```

### Optional: Create Installer
Use NSIS (Windows) or InstallBuilder for distribution

---

## Potential Challenges & Solutions

| Issue | Solution |
|-------|----------|
| Demucs model too large | Download on first run, cache locally, show progress |
| PyTorch installation slow | Pre-build wheels, provide standalone binary |
| GUI freezes during processing | Use QThread, emit signals, never block main thread |
| Audio playback out of sync | Use pygame.mixer with proper buffer management |
| Large file processing | Implement chunked processing or streaming |
| Memory spikes | Limit batch size, clear intermediate tensors |

---

## Success Criteria

✅ **MVP Complete When**:
- [x] Drag-drop audio file works
- [x] Demucs processes file → 4 stems
- [x] Stems playable with volume control
- [x] Save stems to output folder
- [x] Progress bar shows processing status
- [x] Error messages displayed to user
- [x] No UI freezing during processing
- [x] Runs on Windows/macOS/Linux (tested)

---

## Session Goals

### For Claude Code Session 1 (2-3 hours):
1. Setup project structure & requirements.txt
2. Build working Demucs processor backend
3. Create PyQt6 GUI skeleton with file input
4. Wire up file → processing → output
5. Add progress bar and status messages
6. Test with sample audio file

### For Session 2 (1-2 hours):
1. Implement audio playback module
2. Add stem player controls (volume, solo, mute)
3. Polish UI styling
4. Error handling & edge cases
5. Create simple README with usage instructions

### For Session 3 (Optional):
1. Batch processing
2. PyInstaller packaging
3. Additional model options
4. Advanced audio features

---

## Files to Create in Order

1. ✅ `requirements.txt` - All dependencies
2. ✅ `src/__init__.py` - Package marker
3. ✅ `src/audio/__init__.py`
4. ✅ `src/audio/processor.py` - Core Demucs wrapper
5. ✅ `src/gui/__init__.py`
6. ✅ `src/gui/main_window.py` - Main PyQt6 GUI
7. ✅ `src/audio/player.py` - Playback logic
8. ✅ `main.py` - Entry point
9. ✅ `README.md` - User documentation

---

## Code Style & Standards

- Python 3.8+ syntax
- Type hints for all functions
- Docstrings for all classes/methods
- Error handling with try/except
- Logging instead of print()
- Constants in UPPERCASE
- PEP 8 compliant formatting

---

## References & Resources

**Documentation**:
- Demucs: https://github.com/facebookresearch/demucs
- PyQt6: https://doc.qt.io/qt-6/
- PyTorch: https://pytorch.org/docs/stable/index.html
- Librosa: https://librosa.org/doc/latest/

**Audio Processing**:
- Sample Rate Conversions: https://librosa.org/doc/main/generated/librosa.resample.html
- Tensor Operations: https://pytorch.org/docs/stable/tensors.html

**Examples**:
- Demucs CLI: `demucs --help`
- PyQt6 Threading: Qt documentation

---

## Questions for Claude Code?

Before implementing, clarify:
1. **GUI Style**: Modern (dark theme) or simple (light theme)?
2. **Audio Quality**: Prioritize speed or quality?
3. **Batch Processing**: Needed for MVP or Phase 2?
4. **Visualization**: Show waveforms or simple interface?
5. **Model Choice**: Use demucs_extra (best) or demucs_base (faster)?

---

## Let's Build! 🚀

Start with `requirements.txt` and `src/audio/processor.py`.
Create minimal Demucs processing pipeline, test locally, then build GUI around it.

