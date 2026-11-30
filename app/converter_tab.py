"""
Aba CONVERSOR — o diferencial do ReaPlayer.

O usuário escolhe um OBJETIVO (compatibilidade, menor tamanho, só áudio...) e
o programa marca o FORMATO SUGERIDO com base nos codecs do arquivo.
A conversão roda em segundo plano (QProcess + FFmpeg), com barra de progresso e
botão de cancelar. O resultado vai para  Vídeos\\FilesConverted  e cada conversão
fica registrada em  historico_conversoes.csv  (usado como evidência nos testes).
"""

from __future__ import annotations

import csv
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QProcess, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from .ffmpeg_tools import (
    PRESETS,
    RESOLUCOES,
    MediaInfo,
    caminho_unico,
    fmt_bytes,
    fmt_tempo,
    montar_comando,
    pasta_saida,
    preset_disponivel,
    probe,
    sugerir,
)
from .player_tab import FILTRO_ARQUIVOS


class ConverterTab(QWidget):
    tocar_arquivo = Signal(str)  # "Tocar no ReaPlayer" depois de converter

    def __init__(self, parent=None):
        super().__init__(parent)
        self.info: MediaInfo | None = None
        self.proc: QProcess | None = None
        self.destino: Path | None = None
        self.ultimo_convertido: Path | None = None
        self.inicio = 0.0
        self.preset_atual = None
        self._cancelado = False

        # --- 1. Arquivo de origem ---
        box_origem = QGroupBox("1. Arquivo de origem")
        self.lbl_arquivo = QLabel("Nenhum arquivo selecionado.")
        self.lbl_arquivo.setWordWrap(True)
        self.lbl_detalhes = QLabel("")
        self.lbl_detalhes.setObjectName("info")
        self.lbl_detalhes.setWordWrap(True)
        self.btn_escolher = QPushButton("📂  Escolher arquivo")
        lo = QVBoxLayout(box_origem)
        linha = QHBoxLayout()
        linha.addWidget(self.lbl_arquivo, 1)
        linha.addWidget(self.btn_escolher)
        lo.addLayout(linha)
        lo.addWidget(self.lbl_detalhes)

        # --- 2. Objetivo / formato ---
        box_formato = QGroupBox("2. Para que você quer o arquivo?")
        self.box_formato = box_formato
        self.lbl_sugestao = QLabel("")
        self.lbl_sugestao.setObjectName("sugestao")
        self.lbl_sugestao.setWordWrap(True)
        self.lbl_sugestao.hide()
        lf = QVBoxLayout(box_formato)
        lf.addWidget(self.lbl_sugestao)
        self.grupo = QButtonGroup(self)
        self.radios: dict[str, QRadioButton] = {}
        self.descs: dict[str, QLabel] = {}
        for p in PRESETS:
            rb = QRadioButton(p.titulo)
            rb.setEnabled(False)
            desc = QLabel(p.descricao)
            desc.setObjectName("desc")
            desc.setWordWrap(True)
            self.grupo.addButton(rb)
            self.radios[p.key] = rb
            self.descs[p.key] = desc
            lf.addWidget(rb)
            lf.addWidget(desc)
            rb.toggled.connect(self._atualiza_resolucao)

        linha_res = QHBoxLayout()
        linha_res.addWidget(QLabel("Qualidade (resolução):"))
        self.cmb_res = QComboBox()
        for nome, _ in RESOLUCOES:
            self.cmb_res.addItem(nome)
        linha_res.addWidget(self.cmb_res)
        self.lbl_res_aviso = QLabel("")
        self.lbl_res_aviso.setObjectName("desc")
        linha_res.addWidget(self.lbl_res_aviso, 1)
        lf.addLayout(linha_res)

        # --- 3. Converter ---
        box_conv = QGroupBox("3. Converter")
        self.lbl_destino = QLabel(f"Destino: {pasta_saida()}")
        self.lbl_destino.setObjectName("desc")
        self.btn_converter = QPushButton("🔄  Converter")
        self.btn_converter.setObjectName("destaque")
        self.btn_converter.setEnabled(False)
        self.btn_cancelar = QPushButton("✖  Cancelar")
        self.btn_cancelar.setEnabled(False)
        self.btn_pasta = QPushButton("📁  Abrir pasta FilesConverted")
        self.btn_tocar = QPushButton("▶  Tocar no ReaPlayer")
        self.btn_tocar.setEnabled(False)
        self.barra = QProgressBar()
        self.barra.setRange(0, 100)
        self.barra.setValue(0)
        self.lbl_status = QLabel("")
        self.lbl_status.setWordWrap(True)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(110)
        self.log.setPlaceholderText("Registro da conversão (comando e mensagens do FFmpeg)")

        lc = QVBoxLayout(box_conv)
        lc.addWidget(self.lbl_destino)
        linha_b = QHBoxLayout()
        for b in (self.btn_converter, self.btn_cancelar, self.btn_pasta, self.btn_tocar):
            linha_b.addWidget(b)
        linha_b.addStretch(1)
        lc.addLayout(linha_b)
        lc.addWidget(self.barra)
        lc.addWidget(self.lbl_status)
        lc.addWidget(self.log)

        lay = QVBoxLayout(self)
        lay.addWidget(box_origem)
        lay.addWidget(box_formato)
        lay.addWidget(box_conv)
        lay.addStretch(1)

        self.btn_escolher.clicked.connect(self._escolher)
        self.btn_converter.clicked.connect(self.converter)
        self.btn_cancelar.clicked.connect(self.cancelar)
        self.btn_pasta.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(pasta_saida())))
        )
        self.btn_tocar.clicked.connect(
            lambda: self.ultimo_convertido and self.tocar_arquivo.emit(str(self.ultimo_convertido))
        )

    # ------------------------------------------------------------------
    def _escolher(self):
        caminho, _ = QFileDialog.getOpenFileName(self, "Escolher arquivo", "", FILTRO_ARQUIVOS)
        if caminho:
            self.carregar(caminho)

    def carregar(self, caminho: str):
        """Lê o arquivo, habilita os presets possíveis e marca o sugerido."""
        if self.proc is not None:
            return  # não troca de arquivo no meio de uma conversão
        self.info = probe(caminho)
        self.lbl_arquivo.setText(f"<b>{Path(caminho).name}</b>")
        self.lbl_detalhes.setText(self.info.resumo())
        self.barra.setValue(0)
        self.lbl_status.setText("")

        if self.info.error:
            for rb in self.radios.values():
                rb.setEnabled(False)
            self.lbl_sugestao.hide()
            self.btn_converter.setEnabled(False)
            return

        chave_sugerida, motivo = sugerir(self.info)
        for p in PRESETS:
            ok, porque = preset_disponivel(p, self.info)
            rb = self.radios[p.key]
            rb.setEnabled(ok)
            titulo = p.titulo + ("   ⭐ SUGERIDO" if p.key == chave_sugerida else "")
            rb.setText(titulo if ok else f"{p.titulo}   (indisponível: {porque})")
        self.radios[chave_sugerida].setChecked(True)
        self.lbl_sugestao.setText(f"⭐ Sugestão: {motivo}")
        self.lbl_sugestao.show()
        self.cmb_res.setCurrentIndex(0)
        self.btn_converter.setEnabled(True)
        self._atualiza_resolucao()

    def _preset_marcado(self):
        for p in PRESETS:
            if self.radios[p.key].isChecked():
                return p
        return None

    def _atualiza_resolucao(self, *_):
        p = self._preset_marcado()
        pode = bool(p and not p.copia and not p.so_audio)
        self.cmb_res.setEnabled(pode)
        if p and p.copia:
            self.lbl_res_aviso.setText("Conversão sem perda mantém a resolução original.")
        elif p and p.so_audio:
            self.lbl_res_aviso.setText("Não se aplica a áudio.")
        elif self.info and self.info.height:
            self.lbl_res_aviso.setText(f"Original: {self.info.height}p. Só reduz, nunca aumenta.")
        else:
            self.lbl_res_aviso.setText("")

    # ------------------------------------------------------------------
    def converter(self):
        p = self._preset_marcado()
        if not self.info or not p:
            return
        altura = RESOLUCOES[self.cmb_res.currentIndex()][1] if self.cmb_res.isEnabled() else 0
        if altura and altura >= self.info.height:
            altura = 0

        sufixo = p.key + (f"_{altura}p" if altura else "")
        self.destino = caminho_unico(pasta_saida(), f"{Path(self.info.path).stem}_{sufixo}", p.ext)
        cmd = montar_comando(p, self.info, altura, self.destino)
        self.preset_atual = (p, altura)

        self.log.clear()
        self.log.appendPlainText("$ " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
        self.barra.setValue(0)
        self.lbl_status.setText(f"Convertendo para {self.destino.name} ...")

        self.proc = QProcess(self)
        self.proc.setProgram(cmd[0])
        self.proc.setArguments(cmd[1:])
        self.proc.readyReadStandardOutput.connect(self._progresso)
        self.proc.readyReadStandardError.connect(self._stderr)
        self.proc.finished.connect(self._terminou)
        self.proc.errorOccurred.connect(self._falha_processo)
        self.inicio = time.perf_counter()
        self._set_ocupado(True)
        self.proc.start()

    def cancelar(self):
        if self.proc:
            self._cancelado = True
            self.proc.kill()

    def _set_ocupado(self, ocupado: bool):
        self.btn_converter.setEnabled(not ocupado)
        self.btn_cancelar.setEnabled(ocupado)
        self.btn_escolher.setEnabled(not ocupado)
        self.box_formato.setEnabled(not ocupado)
        if not ocupado:
            self._cancelado = False

    def _progresso(self):
        dados = bytes(self.proc.readAllStandardOutput()).decode(errors="replace")
        for linha in dados.splitlines():
            if linha.startswith(("out_time_us=", "out_time_ms=")):
                try:
                    us = int(linha.split("=", 1)[1])
                except ValueError:
                    continue
                if self.info and self.info.duration > 0:
                    pct = min(99, int(us / 1_000_000 / self.info.duration * 100))
                    self.barra.setValue(max(self.barra.value(), pct))

    def _stderr(self):
        texto = bytes(self.proc.readAllStandardError()).decode(errors="replace").strip()
        if texto:
            self.log.appendPlainText(texto)

    def _falha_processo(self, erro):
        if erro == QProcess.ProcessError.FailedToStart:
            self.lbl_status.setText("❌ Não foi possível iniciar o FFmpeg.")
            self.proc = None
            self._set_ocupado(False)

    def _terminou(self, codigo: int, _status):
        decorrido = time.perf_counter() - self.inicio
        cancelado = self._cancelado
        self.proc = None
        self._set_ocupado(False)

        if cancelado or codigo != 0:
            if self.destino and self.destino.exists():
                try:
                    self.destino.unlink()  # remove arquivo pela metade
                except OSError:
                    pass
            self.barra.setValue(0)
            self.lbl_status.setText(
                "Conversão cancelada." if cancelado
                else "❌ A conversão falhou. Veja o registro abaixo."
            )
            self._registrar("cancelada" if cancelado else "erro", decorrido, 0)
            return

        tam_novo = self.destino.stat().st_size
        tam_orig = self.info.size_bytes
        variacao = (tam_novo - tam_orig) / tam_orig * 100 if tam_orig else 0
        self.barra.setValue(100)
        self.ultimo_convertido = self.destino
        self.btn_tocar.setEnabled(True)
        self.lbl_status.setText(
            f"✅ Concluído em {decorrido:.1f} s  •  {fmt_bytes(tam_orig)} → {fmt_bytes(tam_novo)} "
            f"({variacao:+.0f}%)  •  salvo em {self.destino}".replace(".", ",", 1)
        )
        self._registrar("ok", decorrido, tam_novo)

    def _registrar(self, resultado: str, segundos: float, tam_novo: int):
        """Grava cada conversão em FilesConverted/historico_conversoes.csv."""
        arq = pasta_saida() / "historico_conversoes.csv"
        novo = not arq.exists()
        p, altura = self.preset_atual
        try:
            with open(arq, "a", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                if novo:
                    w.writerow(["data_hora", "arquivo_origem", "formato_origem", "codec_video",
                                "codec_audio", "objetivo", "resolucao", "arquivo_saida",
                                "resultado", "tempo_s", "tamanho_origem", "tamanho_saida"])
                w.writerow([
                    datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                    Path(self.info.path).name, self.info.ext, self.info.vcodec or "-",
                    self.info.acodec or "-", p.titulo, f"{altura}p" if altura else "original",
                    self.destino.name if self.destino else "-", resultado,
                    f"{segundos:.1f}".replace(".", ","),
                    fmt_bytes(self.info.size_bytes), fmt_bytes(tam_novo) if tam_novo else "-",
                ])
        except OSError:
            pass  # o histórico é um extra, não pode derrubar a conversão
