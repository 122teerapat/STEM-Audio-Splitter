import logging
import sys

from PyQt6.QtWidgets import QApplication

from src.gui.main_window import MainWindow

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(name)s  %(levelname)s  %(message)s",
)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("STEM Audio Splitter")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
