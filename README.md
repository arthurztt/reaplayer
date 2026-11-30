# ReaPlayer

Recriação do **Media Player do Windows** com **conversor de mídia integrado**.
Atividade Subjetiva — *Recriação e melhoria de uma aplicação* — Engenharia de Inteligência Artificial — UniAteneu (2026).

## O que o programa faz

| Aba | Função | Relação com o original |
|---|---|---|
| ▶ **Player** | Abrir um vídeo/áudio do computador e assistir: play/pause, barra de tempo, volume, tela cheia, arrastar e soltar | **Tarefa recriada** do Media Player do Windows |
| 🔄 **Conversor** | Converter o arquivo para outro formato, com **formato sugerido** automático, e salvar em `Vídeos\FilesConverted` | **Melhoria**: o original não converte arquivos |

Diferenciais:

- **Suporte a vários formatos:** MP4, MKV, WebM, AVI, MOV, FLV, WMV, MPG, OGV, MP3, FLAC... A reprodução usa o backend FFmpeg do Qt, então não depende das extensões de codec da Microsoft Store.
- **Formato sugerido:** o programa lê os codecs do arquivo e marca a melhor opção, explicando o motivo.
- **Conversão rápida sem perda:** se o vídeo já está em H.264, o programa só troca o contêiner (ex.: MKV → MP4) em segundos, sem perder qualidade.
- **Troca de qualidade:** permite reduzir a resolução para 1080p, 720p, 480p ou 360p.
- **Histórico:** cada conversão é registrada em `Vídeos\FilesConverted\historico_conversoes.csv` com tempo e tamanhos. Esse histórico é usado como evidência nos testes.

## Como executar (Windows)

Requisito: **Python 3.10 ou mais novo** ([python.org](https://www.python.org/downloads/)). Na instalação, marque *"Add Python to PATH"*.

**Jeito fácil:** dê dois cliques em `executar.bat`. Na primeira vez ele cria o ambiente e instala as dependências, o que leva cerca de 1 minuto.

**Pelo terminal:**

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

O FFmpeg vem junto com o pacote `imageio-ffmpeg`, então não é preciso baixar nada à parte.

### Vídeos de teste

```bash
python tools/gerar_videos_teste.py
```

Gera 11 arquivos de 15 segundos em formatos diferentes na pasta `videos_teste/`, além de uma planilha `resultados_testes.csv` para anotar os resultados.

## Estrutura

```
ReaPlayer/
├── main.py                  # janela principal, abas e tema visual
├── app/
│   ├── player_tab.py        # aba Player (tarefa recriada)
│   ├── converter_tab.py     # aba Conversor (melhoria)
│   └── ffmpeg_tools.py      # leitura de codecs, formato sugerido, comandos FFmpeg
├── tools/
│   └── gerar_videos_teste.py
├── docs/
│   └── ROTEIRO_TESTES_E_REA.md
├── executar.bat
└── requirements.txt
```

## Tecnologias e créditos

- [Python](https://www.python.org/)
- [PySide6 / Qt for Python](https://doc.qt.io/qtforpython-6/): interface e reprodução (Qt Multimedia com backend FFmpeg). Licença LGPL.
- [FFmpeg](https://ffmpeg.org/) via [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg): conversão.
- [REA — Reverse Engineer Anything](https://github.com/morluto/rea): análise do comportamento do player original.

## Autores

Junior · Arthur · Guilherme · Vicente · Yarlei · Bruno. Orientação: Prof. Me. Wagner Luiz Alexandre Rodrigues.
