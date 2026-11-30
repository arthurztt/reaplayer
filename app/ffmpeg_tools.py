"""
Ferramentas de FFmpeg do ReaPlayer.

- Localiza o executável do FFmpeg (vem junto com o pacote pip `imageio-ffmpeg`).
- Lê as informações de um arquivo de mídia (contêiner, codecs, resolução, duração).
- Define os "presets" de conversão e a lógica de FORMATO SUGERIDO.
- Monta a linha de comando do FFmpeg para cada preset.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------------------
# Localização do FFmpeg
# ---------------------------------------------------------------------------

_FFMPEG_CACHE: str | None = None


def get_ffmpeg() -> str:
    """Retorna o caminho do ffmpeg. Prioriza o que vem com o imageio-ffmpeg."""
    global _FFMPEG_CACHE
    if _FFMPEG_CACHE:
        return _FFMPEG_CACHE
    try:
        import imageio_ffmpeg

        _FFMPEG_CACHE = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        _FFMPEG_CACHE = shutil.which("ffmpeg") or "ffmpeg"
    return _FFMPEG_CACHE


def _run(args: list[str]) -> subprocess.CompletedProcess:
    """Executa um comando sem abrir janela de console no Windows."""
    flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=flags,
    )


_ENCODERS_CACHE: set[str] | None = None


def available_encoders() -> set[str]:
    """Lista os encoders que o FFmpeg instalado suporta (ex.: libx264, libx265)."""
    global _ENCODERS_CACHE
    if _ENCODERS_CACHE is None:
        out = _run([get_ffmpeg(), "-hide_banner", "-encoders"]).stdout
        _ENCODERS_CACHE = set(re.findall(r"^\s[VAS][\w.]{5}\s+(\S+)", out, re.M))
    return _ENCODERS_CACHE


# ---------------------------------------------------------------------------
# Leitura das informações do arquivo
# ---------------------------------------------------------------------------


@dataclass
class MediaInfo:
    path: str
    container: str = "?"
    duration: float = 0.0  # segundos
    vcodec: str | None = None
    width: int = 0
    height: int = 0
    acodec: str | None = None
    size_bytes: int = 0
    error: str | None = None

    @property
    def has_video(self) -> bool:
        return self.vcodec is not None

    @property
    def ext(self) -> str:
        return Path(self.path).suffix.lower().lstrip(".")

    def resumo(self) -> str:
        if self.error:
            return f"Não foi possível ler o arquivo: {self.error}"
        partes = [f"Contêiner: {self.ext.upper() or self.container}"]
        if self.has_video:
            partes.append(f"Vídeo: {self.vcodec.upper()} {self.width}x{self.height}")
        else:
            partes.append("Sem faixa de vídeo")
        partes.append(f"Áudio: {self.acodec.upper()}" if self.acodec else "Sem áudio")
        partes.append(f"Duração: {fmt_tempo(self.duration)}")
        partes.append(f"Tamanho: {fmt_bytes(self.size_bytes)}")
        return "   •   ".join(partes)


def probe(path: str) -> MediaInfo:
    """Lê as informações do arquivo usando a saída do `ffmpeg -i`."""
    info = MediaInfo(path=path)
    try:
        info.size_bytes = os.path.getsize(path)
    except OSError as e:
        info.error = str(e)
        return info

    out = _run([get_ffmpeg(), "-hide_banner", "-i", path]).stderr

    m = re.search(r"Input #0, ([^,]+)", out)
    if m:
        info.container = m.group(1)
    else:
        info.error = "formato não reconhecido pelo FFmpeg"
        return info

    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", out)
    if m:
        h, mi, s = m.groups()
        info.duration = int(h) * 3600 + int(mi) * 60 + float(s)

    for line in out.splitlines():
        if "Stream #" not in line:
            continue
        if " Video: " in line and info.vcodec is None:
            codec = line.split(" Video: ", 1)[1].split()[0].strip(",")
            # Capas de álbum (mjpeg/png "attached pic") não contam como vídeo
            if "attached pic" in line:
                continue
            info.vcodec = codec
            r = re.search(r"\b(\d{2,5})x(\d{2,5})\b", line)
            if r:
                info.width, info.height = int(r.group(1)), int(r.group(2))
        elif " Audio: " in line and info.acodec is None:
            info.acodec = line.split(" Audio: ", 1)[1].split()[0].strip(",")
    return info


# ---------------------------------------------------------------------------
# Presets de conversão
# ---------------------------------------------------------------------------


@dataclass
class Preset:
    key: str
    titulo: str
    descricao: str
    ext: str
    precisa: list[str] = field(default_factory=list)  # encoders necessários
    copia: bool = False  # True = só troca o contêiner (não reprocessa)
    so_audio: bool = False


PRESETS: list[Preset] = [
    Preset(
        "rapida_mp4",
        "Conversão rápida para MP4 (sem perda)",
        "Só troca o 'envelope' do arquivo. Leva segundos e mantém 100% da qualidade. "
        "Disponível quando o vídeo já está em H.264.",
        "mp4",
        copia=True,
    ),
    Preset(
        "compat",
        "Compatibilidade máxima — MP4 (H.264 + AAC)",
        "Abre no player do Windows, celular, WhatsApp, TV e navegador.",
        "mp4",
        precisa=["libx264", "aac"],
    ),
    Preset(
        "menor",
        "Menor tamanho — MP4 (H.265)",
        "Arquivo bem menor com qualidade parecida. Conversão mais lenta; "
        "alguns aparelhos antigos não abrem H.265.",
        "mp4",
        precisa=["libx265", "aac"],
    ),
    Preset(
        "web",
        "Para web — WebM (VP9 + Opus)",
        "Formato aberto usado em sites e no YouTube.",
        "webm",
        precisa=["libvpx-vp9", "libopus"],
    ),
    Preset(
        "mkv_copia",
        "Guardar em MKV (sem perda)",
        "Copia todas as faixas (vídeo, áudios, legendas) para MKV sem reprocessar.",
        "mkv",
        copia=True,
    ),
    Preset(
        "audio_mp3",
        "Só o áudio — MP3",
        "Extrai a trilha de áudio (música, aula, podcast).",
        "mp3",
        precisa=["libmp3lame"],
        so_audio=True,
    ),
    Preset(
        "audio_m4a",
        "Só o áudio — M4A (AAC)",
        "Extrai o áudio em AAC, compatível com iPhone e Windows.",
        "m4a",
        precisa=["aac"],
        so_audio=True,
    ),
]

PRESETS_POR_CHAVE = {p.key: p for p in PRESETS}

RESOLUCOES = [("Original", 0), ("1080p", 1080), ("720p", 720), ("480p", 480), ("360p", 360)]

_COMPAT_VIDEO = {"h264"}
_COMPAT_AUDIO = {"aac", "mp3", None}


def preset_disponivel(p: Preset, info: MediaInfo) -> tuple[bool, str]:
    """Diz se o preset pode ser usado para este arquivo (e o motivo, se não)."""
    faltando = [e for e in p.precisa if e not in available_encoders()]
    if faltando:
        return False, f"FFmpeg instalado não tem: {', '.join(faltando)}"
    if p.so_audio and not info.acodec:
        return False, "o arquivo não tem áudio"
    if not p.so_audio and not info.has_video:
        return False, "o arquivo não tem vídeo"
    if p.key == "rapida_mp4":
        if info.vcodec not in _COMPAT_VIDEO or info.acodec not in _COMPAT_AUDIO:
            return False, f"o vídeo está em {str(info.vcodec).upper()}, precisa recodificar"
        if info.ext in ("mp4", "m4v"):
            return False, "o arquivo já é MP4 com H.264"
    return True, ""


def sugerir(info: MediaInfo) -> tuple[str, str]:
    """
    Lógica do FORMATO SUGERIDO.
    Retorna (chave_do_preset, motivo explicado ao usuário).
    """
    if not info.has_video:
        return "audio_mp3", "O arquivo só tem áudio: MP3 toca em qualquer aparelho."

    vc = (info.vcodec or "").upper()
    ac = (info.acodec or "sem áudio").upper()

    ok, _ = preset_disponivel(PRESETS_POR_CHAVE["rapida_mp4"], info)
    if ok:
        return (
            "rapida_mp4",
            f"O vídeo já está em H.264/{ac}, só o contêiner ({info.ext.upper()}) é que "
            "atrapalha. Dá para converter em segundos e sem perder qualidade.",
        )

    if info.ext in ("mp4", "m4v") and info.vcodec == "h264":
        if info.height > 720 and preset_disponivel(PRESETS_POR_CHAVE["menor"], info)[0]:
            return (
                "menor",
                "Este arquivo já é compatível com tudo. Se a ideia é economizar espaço "
                "ou enviar, o H.265 deixa o arquivo bem menor.",
            )
        return (
            "compat",
            "Este arquivo já é compatível. Use 'Compatibilidade máxima' junto com "
            "uma resolução menor para gerar uma cópia mais leve.",
        )

    return (
        "compat",
        f"O vídeo está em {vc} dentro de {info.ext.upper()}, combinação que o player do "
        "Windows e muitos celulares não abrem. MP4 com H.264 + AAC abre em qualquer lugar.",
    )


# ---------------------------------------------------------------------------
# Montagem do comando
# ---------------------------------------------------------------------------


def pasta_saida() -> Path:
    """Vídeos\\FilesConverted (respeita pasta Vídeos redirecionada, ex. OneDrive)."""
    base: Path | None = None
    try:
        from PySide6.QtCore import QStandardPaths

        loc = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MoviesLocation)
        if loc:
            base = Path(loc)
    except Exception:
        pass
    if base is None:
        base = Path.home() / "Videos"
    pasta = base / "FilesConverted"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def caminho_unico(pasta: Path, nome: str, ext: str) -> Path:
    """Evita sobrescrever: video.mp4, video (1).mp4, video (2).mp4 ..."""
    alvo = pasta / f"{nome}.{ext}"
    n = 1
    while alvo.exists():
        alvo = pasta / f"{nome} ({n}).{ext}"
        n += 1
    return alvo


def montar_comando(preset: Preset, info: MediaInfo, altura: int, destino: Path) -> list[str]:
    """Monta a lista de argumentos do FFmpeg para o preset escolhido."""
    cmd = [get_ffmpeg(), "-hide_banner", "-y", "-i", info.path]

    # Redimensiona só se for menor que o original (nunca "aumenta" a qualidade)
    filtro = []
    if altura and not preset.copia and not preset.so_audio and altura < info.height:
        filtro = ["-vf", f"scale=-2:{altura}"]

    k = preset.key
    if k == "rapida_mp4":
        cmd += ["-map", "0:v:0", "-map", "0:a:0?", "-c", "copy", "-movflags", "+faststart"]
    elif k == "mkv_copia":
        cmd += ["-map", "0", "-c", "copy"]
    elif k == "compat":
        cmd += ["-map", "0:v:0", "-map", "0:a:0?", *filtro,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"]
    elif k == "menor":
        cmd += ["-map", "0:v:0", "-map", "0:a:0?", *filtro,
                "-c:v", "libx265", "-preset", "fast", "-crf", "28", "-tag:v", "hvc1",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"]
    elif k == "web":
        cmd += ["-map", "0:v:0", "-map", "0:a:0?", *filtro,
                "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "33", "-row-mt", "1",
                "-deadline", "good", "-cpu-used", "4", "-c:a", "libopus", "-b:a", "128k"]
    elif k == "audio_mp3":
        cmd += ["-map", "0:a:0", "-vn", "-c:a", "libmp3lame", "-q:a", "2"]
    elif k == "audio_m4a":
        cmd += ["-map", "0:a:0", "-vn", "-c:a", "aac", "-b:a", "192k"]

    # Progresso em formato de máquina, lido pela interface
    cmd += ["-progress", "pipe:1", "-nostats", str(destino)]
    return cmd


# ---------------------------------------------------------------------------
# Formatação
# ---------------------------------------------------------------------------


def fmt_tempo(seg: float) -> str:
    seg = max(0, int(seg))
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def fmt_bytes(n: float) -> str:
    for unidade in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidade == "GB":
            return f"{n:.1f} {unidade}".replace(".", ",") if unidade != "B" else f"{int(n)} B"
        n /= 1024
    return f"{n:.1f} GB"
