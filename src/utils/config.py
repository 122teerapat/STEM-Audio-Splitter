from pathlib import Path

APP_NAME = "STEM Audio Splitter"
APP_VERSION = "1.0.0"

DEFAULT_MODEL = "htdemucs"
SUPPORTED_MODELS = ["htdemucs", "htdemucs_ft", "mdx_extra"]
SUPPORTED_FORMATS = [".mp3", ".wav", ".flac", ".ogg", ".m4a"]

PLAYBACK_SAMPLE_RATE = 44100
AUDIO_BLOCK_SIZE = 4096

OUTPUT_DIR = Path.home() / "Music" / "STEM Splits"

STEM_ICONS = {
    "vocals": "Vocals",
    "drums": "Drums",
    "bass": "Bass",
    "other": "Other",
}

STEM_COLORS = {
    "vocals": "#a78bfa",
    "drums": "#f87171",
    "bass": "#60a5fa",
    "other": "#4ade80",
}

COLORS = {
    "bg": "#1e1e1e",
    "surface": "#2d2d2d",
    "surface2": "#3a3a3a",
    "accent": "#7c3aed",
    "accent_hover": "#9d5cf6",
    "text": "#ffffff",
    "text_dim": "#a0a0a0",
    "success": "#16a34a",
    "warning": "#d97706",
    "error": "#dc2626",
    "border": "#404040",
}
