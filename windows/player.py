import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit
from PySide6.QtCore import Qt, QUrl, QTimer
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox
from PySide6.QtWebEngineWidgets import QWebEngineView

ROOT = Path(__file__).resolve().parent

def place(window, screen):
    window.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
    window.winId()
    window.windowHandle().setScreen(screen)
    window.setGeometry(screen.geometry())
    window.showFullScreen()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--identify", action="store_true")
    parser.add_argument("--config", type=Path, default=ROOT / "player.json")
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName("Painel Mega IP")
    screens = {screen.name(): screen for screen in app.screens()}
    if len(screens) != len(app.screens()):
        QMessageBox.critical(None, "Painel Mega IP", "Nomes de monitores duplicados. Verifique a topologia Windows.")
        return 1
    windows = []
    if args.identify:
        for name, screen in screens.items():
            label = QLabel(f"{name}\n{screen.geometry().width()} × {screen.geometry().height()} (lógico)\nESC para sair")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet("background:#101411;color:#4ae17f;font-size:48px;font-weight:bold")
            QShortcut(QKeySequence("Esc"), label, activated=app.quit)
            windows.append(label)
            place(label, screen)
    else:
        try:
            config = json.loads(args.config.read_text(encoding="utf-8-sig"))
            server = config["server"].rstrip("/")
            url = urlsplit(server)
            if url.scheme not in ("http", "https") or not url.netloc or url.path or url.query or url.fragment or url.username:
                raise ValueError("Servidor deve ser uma URL HTTP(S) sem caminho.")
            mapping = config["monitors"]
            if not isinstance(mapping, dict) or len(mapping) != 13 or any(type(p) is not int for p in mapping.values()) or set(mapping.values()) != set(range(1, 14)):
                raise ValueError("Mapeie exatamente os 13 painéis, sem duplicatas.")
            missing = set(mapping) - set(screens)
            if missing:
                raise ValueError("Saídas ausentes: " + ", ".join(sorted(missing)) + ". Use o modo Identify.")
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            QMessageBox.critical(None, "Painel Mega IP", str(exc))
            return 1
        for name, panel in mapping.items():
            screen = screens[name]
            view = QWebEngineView()
            view.page().setBackgroundColor(Qt.GlobalColor.black)
            view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
            view.setWindowTitle(f"Mega IP - Painel {panel:02}")
            QShortcut(QKeySequence("Esc"), view, activated=app.quit)
            target = QUrl(f"{server}/display/{panel}")
            retry = QTimer(view)
            retry.setSingleShot(True)
            retry.setInterval(5000)
            retry.timeout.connect(lambda v=view, u=target: v.load(u))
            view.loadFinished.connect(lambda ok, t=retry: t.stop() if ok else t.start())
            view.page().renderProcessTerminated.connect(lambda status, code, t=retry: t.start())
            windows.append(view)
            place(view, screen)
            view.load(target)
    # A mudança física requer nova identificação em vez de exibir dados na tela errada.
    def changed(*_):
        app.quit()
    app.screenAdded.connect(changed)
    app.screenRemoved.connect(changed)
    return app.exec()

if __name__ == "__main__":
    sys.exit(main())
