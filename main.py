"""
ReaPlayer — recriação do Media Player do Windows com conversor de mídia integrado.
Atividade Subjetiva — Engenharia de Inteligência Artificial — UniAteneu.

Executar:  python main.py  [arquivo_opcional]
"""

import os
import sys

# Garante o backend FFmpeg do Qt Multimedia (é o que permite abrir MKV, FLV, AVI, OGV...)
os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QFrame, QMainWindow, QScrollArea, QTabWidget  # noqa: E402

from app.converter_tab import ConverterTab  # noqa: E402
from app.player_tab import PlayerTab  # noqa: E402

ESTILO = """
QWidget { background: #14121f; color: #e8e6f3; font-family: 'Segoe UI', sans-serif; font-size: 10pt; }
QTabWidget::pane { border: 1px solid #2c2843; border-radius: 8px; top: -1px; }
QTabBar::tab { background: #1d1a2e; padding: 9px 22px; margin-right: 4px;
               border-top-left-radius: 8px; border-top-right-radius: 8px; color: #a9a4c7; }
QTabBar::tab:selected { background: #2c2843; color: #ffffff; font-weight: bold; }
QPushButton { background: #2c2843; border: 1px solid #3d3760; border-radius: 6px; padding: 7px 14px; }
QPushButton:hover { background: #3d3760; }
QPushButton:disabled { color: #5d5878; background: #1d1a2e; }
QPushButton#destaque { background: #13b5a6; color: #0b1a19; font-weight: bold; border: none; }
QPushButton#destaque:hover { background: #1fd3c2; }
QPushButton#destaque:disabled { background: #24524e; color: #5f8f8a; }
QSlider::groove:horizontal { height: 6px; background: #2c2843; border-radius: 3px; }
QSlider::sub-page:horizontal { background: #13b5a6; border-radius: 3px; }
QSlider::handle:horizontal { background: #ffffff; width: 14px; margin: -5px 0; border-radius: 7px; }
QGroupBox { border: 1px solid #2c2843; border-radius: 8px; margin-top: 14px; padding: 10px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; color: #13b5a6; font-weight: bold; }
QLabel#info, QLabel#desc { color: #a9a4c7; }
QLabel#desc { font-size: 9pt; margin-left: 24px; }
QLabel#sugestao { background: #1f3b38; color: #c7fff8; border-radius: 6px; padding: 8px; }
QLabel#erro { background: #4a1f2a; color: #ffd6de; border-radius: 6px; padding: 8px; }
QLabel#placeholder { color: #6f6a91; font-size: 13pt; border: 2px dashed #2c2843; border-radius: 12px; }
QProgressBar { background: #1d1a2e; border: 1px solid #2c2843; border-radius: 6px; text-align: center; height: 18px; }
QProgressBar::chunk { background: #13b5a6; border-radius: 6px; }
QPlainTextEdit, QComboBox { background: #0e0c17; border: 1px solid #2c2843; border-radius: 6px; }
QRadioButton { padding: 3px 0; }
QRadioButton:disabled { color: #5d5878; }
QRadioButton::indicator { width: 14px; height: 14px; border-radius: 8px; border: 2px solid #6f6a91; background: #0e0c17; }
QRadioButton::indicator:checked { border: 2px solid #13b5a6; background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5, stop:0 #13b5a6, stop:0.55 #13b5a6, stop:0.6 #0e0c17); }
QRadioButton::indicator:disabled { border-color: #3d3760; }
QScrollArea { border: none; }
"""


class JanelaPrincipal(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ReaPlayer")
        self.resize(1000, 720)
        self.setAcceptDrops(True)

        self.abas = QTabWidget()
        self.player = PlayerTab()
        self.conversor = ConverterTab()
        self.abas.addTab(self.player, "▶  Player")
        rolagem = QScrollArea()  # conversor rola em telas pequenas
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setWidget(self.conversor)
        self.rolagem_conversor = rolagem
        self.abas.addTab(rolagem, "🔄  Conversor")
        self.setCentralWidget(self.abas)

        # Integração entre as duas abas
        self.player.arquivo_aberto.connect(self.conversor.carregar)
        self.player.pedir_conversao.connect(self._ir_para_conversor)
        self.conversor.tocar_arquivo.connect(self._tocar)

    def _ir_para_conversor(self, caminho: str):
        self.player.player.pause()
        self.conversor.carregar(caminho)
        self.abas.setCurrentWidget(self.rolagem_conversor)

    def _tocar(self, caminho: str):
        self.abas.setCurrentWidget(self.player)
        self.player.abrir(caminho)

    # Arrastar e soltar arquivos na janela
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if not urls:
            return
        if self.abas.currentWidget() is self.rolagem_conversor:
            self.conversor.carregar(urls[0])
        else:
            self.player.abrir(urls[0])

    def closeEvent(self, e):
        self.conversor.cancelar()
        self.player.parar()
        super().closeEvent(e)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ReaPlayer")
    app.setStyleSheet(ESTILO)
    janela = JanelaPrincipal()
    janela.show()
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        janela.player.abrir(sys.argv[1])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
