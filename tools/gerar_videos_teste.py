"""
Gera os vídeos usados nos TESTES do relatório (seção 3 - Resultados).

Cada arquivo tem 15 segundos, imagem de teste com cronômetro e um tom de áudio.
A ideia é abrir CADA arquivo no player do Windows e no ReaPlayer e anotar o resultado.

Executar (dentro da pasta do projeto):   python tools/gerar_videos_teste.py
Saída: pasta  videos_teste/
"""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.ffmpeg_tools import available_encoders, get_ffmpeg  # noqa: E402

SAIDA = Path(__file__).resolve().parent.parent / "videos_teste"
DUR = "15"

# (arquivo, resolução, args de vídeo, args de áudio, encoders necessários, observação)
CASOS = [
    ("01_controle_h264_aac.mp4", "1280x720",
     ["-c:v", "libx264", "-pix_fmt", "yuv420p"], ["-c:a", "aac"], ["libx264"],
     "Controle: os dois players devem abrir"),
    ("02_h264_aac.mkv", "1280x720",
     ["-c:v", "libx264", "-pix_fmt", "yuv420p"], ["-c:a", "aac"], ["libx264"],
     "MKV com H.264 (teste da conversão rápida sem perda)"),
    ("03_vp9_opus.mkv", "1280x720",
     ["-c:v", "libvpx-vp9", "-b:v", "1M", "-deadline", "realtime", "-cpu-used", "8"],
     ["-c:a", "libopus"], ["libvpx-vp9", "libopus"], "MKV com VP9 + Opus"),
    ("04_hevc_aac.mp4", "1280x720",
     ["-c:v", "libx265", "-pix_fmt", "yuv420p", "-tag:v", "hvc1", "-preset", "ultrafast"],
     ["-c:a", "aac"], ["libx265"], "H.265 (no Windows exige extensão HEVC da Store)"),
    ("05_flv1_mp3.flv", "640x360",
     ["-c:v", "flv"], ["-c:a", "libmp3lame", "-ar", "44100"], ["libmp3lame"],
     "FLV antigo (Flash Video)"),
    ("06_mpeg4_mp3.avi", "640x360",
     ["-c:v", "mpeg4", "-vtag", "XVID", "-q:v", "5"], ["-c:a", "libmp3lame"], ["libmp3lame"],
     "AVI estilo XviD"),
    ("07_theora_vorbis.ogv", "640x360",
     ["-c:v", "libtheora", "-q:v", "6"], ["-c:a", "libvorbis"], ["libtheora", "libvorbis"],
     "OGV (Theora + Vorbis)"),
    ("08_vp8_vorbis.webm", "640x360",
     ["-c:v", "libvpx", "-b:v", "1M"], ["-c:a", "libvorbis"], ["libvpx", "libvorbis"],
     "WebM antigo (VP8)"),
    ("09_mpeg2_mp2.mpg", "720x480",
     ["-c:v", "mpeg2video", "-q:v", "4"], ["-c:a", "mp2"], [],
     "MPEG-2 (estilo DVD)"),
    ("10_full_hd_h264.mp4", "1920x1080",
     ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast"], ["-c:a", "aac"],
     ["libx264"], "1080p para testar a redução de qualidade (1080p -> 480p)"),
    ("11_so_audio.flac", None, [], ["-c:a", "flac"], [], "Áudio FLAC (teste 'só áudio')"),
]


def main():
    SAIDA.mkdir(exist_ok=True)
    ff = get_ffmpeg()
    enc = available_encoders()
    print(f"FFmpeg: {ff}\nSaída: {SAIDA}\n")
    gerados = []
    for nome, res, vargs, aargs, precisa, obs in CASOS:
        faltando = [e for e in precisa if e not in enc]
        if faltando:
            print(f"  [pulado] {nome}  (FFmpeg sem: {', '.join(faltando)})")
            continue
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-y"]
        if res:
            cmd += ["-f", "lavfi", "-i", f"testsrc2=size={res}:rate=30:duration={DUR}"]
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={DUR}"]
        cmd += vargs + aargs + ["-shortest", str(SAIDA / nome)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode == 0:
            print(f"  [ok]     {nome:28s} {obs}")
            gerados.append((nome, obs))
        else:
            print(f"  [erro]   {nome}: {r.stderr.strip()[:200]}")

    # Planilha em branco para anotar os resultados dos testes
    planilha = SAIDA / "resultados_testes.csv"
    with open(planilha, "w", encoding="utf-8-sig") as f:
        f.write("arquivo;descricao;resultado_esperado;player_do_windows;reaplayer;observacoes\n")
        for nome, obs in gerados:
            f.write(f"{nome};{obs};Abrir e reproduzir com som;;;\n")
    print(f"\nPlanilha para anotar os testes: {planilha}")


if __name__ == "__main__":
    main()
