# Roteiro de testes e análise com o REA

## Parte 1: Análise do player original (seção 2.1 do relatório)

Objetivo: registrar **evidências** do que o Media Player do Windows faz e do que ele não faz.

### 1.1 Formatos que o player declara aceitar

Abra o **PowerShell** e rode:

```powershell
# Pacotes do player (Media Player = Microsoft.ZuneMusic; Filmes e TV = Microsoft.ZuneVideo)
Get-AppxPackage *Zune* | Select-Object Name, Version, InstallLocation

# Extensões de arquivo declaradas no manifesto do Media Player
$pkg = Get-AppxPackage Microsoft.ZuneMusic
Select-String -Path (Join-Path $pkg.InstallLocation "AppxManifest.xml") -Pattern "FileType>" |
    ForEach-Object { $_.Line.Trim() }

# Extensões de codec instaladas à parte (HEVC, VP9, AV1, WebM...)
Get-AppxPackage *Extension* | Select-Object Name, Version
```

Tire print dos resultados. A segunda lista mostra um ponto importante para o relatório: parte do suporte a formatos do player **depende de extensões separadas** da Microsoft Store.

### 1.2 REA

1. Instale o REA conforme o README oficial (github.com/morluto/rea): `npx rea-agents setup`. Rode o comando a partir de uma pasta fora do projeto e aprove o plano.
2. Peça ao agente (Claude/IA) que use o REA para analisar o Media Player. Exemplos de pedido:
   - "Use o REA para inspecionar o pacote Microsoft.ZuneMusic e listar quais formatos de arquivo ele associa e quais componentes de decodificação ele usa."
   - "Use o REA para registrar o que acontece em tempo de execução quando o player tenta abrir um arquivo FLV."
3. **Anote no relatório tudo o que o REA retornou, inclusive as limitações.** A pasta `WindowsApps` é protegida, a análise nativa exige Ghidra/IDA instalado etc. O professor pede para documentar as dificuldades.

## Parte 2: Testes comparativos (seção 3 do relatório)

Use os arquivos de `videos_teste/`. Para gerá-los: `python tools/gerar_videos_teste.py`.

### Teste A: suporte a formatos

Para **cada arquivo**:

1. Clique com o botão direito → *Abrir com* → **Media Player** → print (tocou? deu erro? anote o código do erro).
2. Abra o mesmo arquivo no **ReaPlayer** → print.
3. Preencha `videos_teste/resultados_testes.csv`.

**Resultado esperado:** os dois players abrem o `01_controle`. O ReaPlayer abre todos.

### Teste B: conversor + formato sugerido

1. No ReaPlayer, abra `03_vp9_opus.mkv` (ou o arquivo que falhou no Media Player) → **Converter este vídeo**.
2. Print da sugestão (⭐) e do motivo.
3. Converta com a opção sugerida → print com tempo e tamanho.
4. Abra o MP4 gerado em `Vídeos\FilesConverted` **no Media Player do Windows**. Ele deve tocar. Tire print.

### Teste C: conversão rápida sem perda

Abra `02_h264_aac.mkv`. A sugestão deve ser **Conversão rápida (sem perda)**. Converta e compare o tempo com o Teste B: aqui são segundos ou menos, contra alguns segundos lá.

### Teste D: troca de qualidade

Abra `10_full_hd_h264.mp4` → Compatibilidade máxima → **480p** → converter. Compare o tamanho antes e depois.

### Teste E: contagem de passos (simplificação)

| Para converter um vídeo... | Passos |
|---|---|
| Sem o ReaPlayer | Abrir navegador → procurar conversor online → enviar arquivo → escolher formato → esperar → baixar → localizar arquivo |
| Com o ReaPlayer | Clicar em "Converter este vídeo" → (opção sugerida já marcada) → "Converter" |

Os números de tempo e tamanho ficam salvos automaticamente em `Vídeos\FilesConverted\historico_conversoes.csv`.
