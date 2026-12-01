# HBI.exe — como gerar, distribuir e usar

O HBI.exe é o mesmo HBI do navegador, rodando no próprio computador:
velocidade total da máquina (segundos, não minutos), funciona sem internet,
os editais não saem da empresa e o histórico fica guardado de verdade.

## Gerar o .exe (escolha um jeito)

**A) Pelo GitHub, sem instalar nada (recomendado)**
1. Envie esta versão para o branch `main` do repositório (commit + push).
2. O build começa sozinho. Acompanhe na aba **Actions**: aparece uma execução
   nova, com a data de hoje e o commit que você acabou de enviar.
3. Em ~6 minutos, abra essa execução e baixe **HBI-<versão>-windows** (ex.: HBI-1.1.6-windows) em "Artifacts".
   Se o número não for o da versão que você enviou, o código novo não subiu.
   O GitHub instala o OCR (Tesseract com português), roda os testes, compila,
   abre o .exe para conferir que ele responde e confere que o OCR foi embutido.

Para rodar à mão: aba **Actions** > clique em **Gerar HBI.exe** na lista da
esquerda > botão **Run workflow** (só aparece depois de selecionar o workflow).

**Não use "Re-run all jobs"** numa execução antiga para gerar uma versão nova:
ele refaz o código antigo daquela execução (o commit dela), não o atual.

**B) No seu Windows**
1. Instale o Python 3.12 (python.org), marcando *"Add python.exe to PATH"*.
2. Para o OCR: instale o Tesseract (instalador "UB Mannheim", pasta padrão
   `C:\Program Files\Tesseract-OCR`) e copie o arquivo `por.traineddata`
   (github.com/tesseract-ocr/tessdata_fast) para a pasta `tessdata` dele.
   Sem isso o .exe é gerado do mesmo jeito, mas sem OCR (o .bat avisa).
3. Dê dois cliques em `gerar_exe.bat`.
4. Resultado: `dist\HBI\HBI.exe` e `dist\HBI-<versão>-windows.zip`.

## Como saber qual versão está rodando
A versão aparece no topo, ao lado de "HBI". Antes de testar uma versão nova, feche todo HBI aberto (janela preta e, no
Gerenciador de Tarefas, qualquer HBI.exe) e descompacte o zip novo numa pasta
nova. Se um HBI antigo ainda estiver aberto, o .exe novo só reabre o
navegador no antigo.

## Distribuir
Envie o `HBI-<versão>-windows.zip`. Quem recebe descompacta numa pasta (por exemplo,
`Documentos\HBI`) e cria um atalho do `HBI.exe` na área de trabalho.
O .exe precisa ficar junto da pasta `_internal`: não mova o .exe sozinho.

## Usar
- Dois cliques no **HBI.exe**: abre uma janela preta e, em seguida, o
  navegador já na tela do HBI, sem login.
- **A janela preta é o HBI rodando: fechá-la encerra o programa.**
- Abrir o HBI.exe de novo com ele aberto só traz o navegador de volta.

## Avisos esperados na primeira vez
- **"O Windows protegeu o computador" (SmartScreen):** acontece com todo
  programa sem assinatura digital. Clique em *Mais informações* >
  *Executar assim mesmo*. Para eliminar o aviso, é preciso comprar um
  certificado de assinatura de código.
- **Antivírus:** alguns antivírus desconfiam de programas feitos com
  PyInstaller. Se bloquear, libere a pasta do HBI.

## Onde ficam os dados
`%LOCALAPPDATA%\HBI` (cole na barra do Explorer para abrir): histórico
(`hbi.db`), arquivos de cada análise (`resultados`) e logs.
Atualizar o HBI = substituir a pasta do programa; os dados continuam.
Desinstalar = apagar a pasta do programa e, se quiser, a de dados.
