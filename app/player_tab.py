"""
Aba PLAYER — recriação da tarefa central do Media Player do Windows:
abrir um vídeo do computador e assistir (play/pause, barra de tempo, volume, tela cheia).

Diferença em relação ao original: a reprodução usa o backend FFmpeg do Qt,
então abre formatos que o player do Windows não abre sem extensões (MKV/VP9, FLV, AVI, OGV...).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from .ffmpeg_tools import fmt_tempo, probe

FILTRO_ARQUIVOS = (
    "Vídeos e áudios (*.mp4 *.m4v *.mkv *.webm *.avi *.mov *.flv *.wmv *.mpg *.mpeg "
    "*.ts *.m2ts *.3gp *.ogv *.ogg *.mp3 *.m4a *.wav *.flac *.opus *.aac *.wma);;"
    "Todos os arquivos (*.*)"
)


class TelaVideo(QVideoWidget):
    """Widget de vídeo com duplo clique / Esc para tela cheia."""

    alternar_play = Signal()

    def mouseDoubleClickEvent(self, e):
        self.setFullScreen(not self.isFullScreen())
        e.accept()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.alternar_play.emit()
        e.accept()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape and self.isFullScreen():
            self.setFullScreen(False)
        elif e.key() == Qt.Key.Key_Space:
            self.alternar_play.emit()
        else:
            super().keyPressEvent(e)


class PlayerTab(QWidget):
    arquivo_aberto = Signal(str)        # avisa o conversor qual arquivo está aberto
    pedir_conversao = Signal(str)       # botão "Converter este vídeo"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.caminho_atual: str | None = None
        self._arrastando = False

        # --- Motor de reprodução ---
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.audio.setVolume(0.8)

        self.video = TelaVideo()
        self.video.setMinimumHeight(320)
        self.video.setStyleSheet("background:#000;")
        self.player.setVideoOutput(self.video)

        # Mensagem quando não há vídeo
        self.placeholder = QLabel(
            "Arraste um vídeo para cá ou clique em  📂 Abrir arquivo\n\n"
            "MP4 • MKV • WEBM • AVI • MOV • FLV • WMV • MPG • OGV • MP3 • FLAC ..."
        )
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder.setObjectName("placeholder")

        # --- Controles ---
        st = self.style()
        self.btn_abrir = QPushButton("📂  Abrir arquivo")
        self.btn_play = QPushButton()
        self.btn_play.setIcon(st.standardIcon(QStyle.StandardPixmap.SP_MediaPlay))
        self.btn_stop = QPushButton()
        self.btn_stop.setIcon(st.standardIcon(QStyle.StandardPixmap.SP_MediaStop))
        self.btn_tela = QPushButton("⛶")
        self.btn_tela.setToolTip("Tela cheia (duplo clique no vídeo / Esc para sair)")
        self.btn_converter = QPushButton("🔄  Converter este vídeo")
        self.btn_converter.setObjectName("destaque")
        self.btn_converter.setEnabled(False)

        self.barra = QSlider(Qt.Orientation.Horizontal)
        self.barra.setRange(0, 0)
        self.lbl_tempo = QLabel("00:00 / 00:00")
        self.lbl_tempo.setMinimumWidth(110)

        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(80)
        self.volume.setMaximumWidth(120)
        self.lbl_vol = QLabel("🔊")

        self.lbl_info = QLabel("Nenhum arquivo aberto.")
        self.lbl_info.setObjectName("info")
        self.lbl_info.setWordWrap(True)

        self.lbl_erro = QLabel()
        self.lbl_erro.setObjectName("erro")
        self.lbl_erro.setWordWrap(True)
        self.lbl_erro.hide()

        # --- Layout ---
        linha_tempo = QHBoxLayout()
        linha_tempo.addWidget(self.barra, 1)
        linha_tempo.addWidget(self.lbl_tempo)

        linha_ctrl = QHBoxLayout()
        for b in (self.btn_abrir, self.btn_play, self.btn_stop):
            linha_ctrl.addWidget(b)
        linha_ctrl.addStretch(1)
        linha_ctrl.addWidget(self.btn_converter)
        linha_ctrl.addSpacing(12)
        linha_ctrl.addWidget(self.lbl_vol)
        linha_ctrl.addWidget(self.volume)
        linha_ctrl.addWidget(self.btn_tela)

        lay = QVBoxLayout(self)
        lay.addWidget(self.placeholder, 1)
        lay.addWidget(self.video, 1)
        lay.addLayout(linha_tempo)
        lay.addLayout(linha_ctrl)
        lay.addWidget(self.lbl_info)
        lay.addWidget(self.lbl_erro)
        self.video.hide()

        # --- Conexões ---
        self.btn_abrir.clicked.connect(self.escolher_arquivo)
        self.btn_play.clicked.connect(self.play_pause)
        self.video.alternar_play.connect(self.play_pause)
        self.btn_stop.clicked.connect(self.player.stop)
        self.btn_tela.clicked.connect(lambda: self.video.setFullScreen(True))
        self.btn_converter.clicked.connect(
            lambda: self.caminho_atual and self.pedir_conversao.emit(self.caminho_atual)
        )
        self.volume.valueChanged.connect(lambda v: self.audio.setVolume(v / 100))
        self.barra.sliderPressed.connect(lambda: setattr(self, "_arrastando", True))
        self.barra.sliderReleased.connect(self._soltou_barra)

        self.player.durationChanged.connect(self._duracao)
        self.player.positionChanged.connect(self._posicao)
        self.player.playbackStateChanged.connect(self._estado)
        self.player.errorOccurred.connect(self._erro)

        # Atalhos de teclado
        QShortcut(QKeySequence("Space"), self, activated=self.play_pause)
        QShortcut(QKeySequence("Right"), self, activated=lambda: self._pular(5000))
        QShortcut(QKeySequence("Left"), self, activated=lambda: self._pular(-5000))
        QShortcut(QKeySequence("Ctrl+O"), self, activated=self.escolher_arquivo)
        QShortcut(QKeySequence("F"), self, activated=lambda: self.video.setFullScreen(True))

    # ------------------------------------------------------------------
    def escolher_arquivo(self):
        caminho, _ = QFileDialog.getOpenFileName(self, "Abrir vídeo", "", FILTRO_ARQUIVOS)
        if caminho:
            self.abrir(caminho)

    def abrir(self, caminho: str):
        self.caminho_atual = caminho
        self.lbl_erro.hide()
        self.placeholder.hide()
        self.video.show()
        self.player.setSource(QUrl.fromLocalFile(caminho))
        self.player.play()

        info = probe(caminho)
        self.lbl_info.setText(f"<b>{Path(caminho).name}</b><br>{info.resumo()}")
        self.btn_converter.setEnabled(True)
        self.window().setWindowTitle(f"ReaPlayer — {Path(caminho).name}")
        self.arquivo_aberto.emit(caminho)

    def play_pause(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        elif self.caminho_atual:
            self.player.play()

    def _pular(self, ms: int):
        self.player.setPosition(max(0, self.player.position() + ms))

    def _soltou_barra(self):
        self._arrastando = False
        self.player.setPosition(self.barra.value())

    def _duracao(self, d: int):
        self.barra.setRange(0, d)
        self._atualiza_tempo(self.player.position(), d)

    def _posicao(self, p: int):
        if not self._arrastando:
            self.barra.setValue(p)
        self._atualiza_tempo(p, self.player.duration())

    def _atualiza_tempo(self, p: int, d: int):
        self.lbl_tempo.setText(f"{fmt_tempo(p / 1000)} / {fmt_tempo(d / 1000)}")

    def _estado(self, estado):
        icone = (
            QStyle.StandardPixmap.SP_MediaPause
            if estado == QMediaPlayer.PlaybackState.PlayingState
            else QStyle.StandardPixmap.SP_MediaPlay
        )
        self.btn_play.setIcon(self.style().standardIcon(icone))

    def _erro(self, _erro, mensagem: str):
        self.lbl_erro.setText(
            f"⚠ Não foi possível reproduzir: {mensagem or 'erro desconhecido'}.  "
            "Tente a aba Conversor para gerar uma cópia em MP4."
        )
        self.lbl_erro.show()

    def parar(self):
        self.player.stop()
