# Gera o HBI.exe num Windows do GitHub, sem precisar de Python na sua máquina.
# Roda sozinho a cada envio (push) para o branch main. Para rodar à mão:
# aba "Actions" > clicar em "Gerar HBI.exe" na lista da esquerda > "Run workflow".
# ("Re-run" numa execução antiga refaz o código ANTIGO dela: não use para versão nova.)
# O resultado (HBI-<versão>-windows, ex.: HBI-1.1.6-windows) fica para download no fim da execução.
name: Gerar HBI.exe
on:
  workflow_dispatch:
  push:
    branches: [main]
    tags: ["v*"]
jobs:
  windows:
    runs-on: windows-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Tesseract (OCR) com português
        shell: pwsh
        run: |
          choco install tesseract -y --no-progress
          $tess = "C:\Program Files\Tesseract-OCR"
          if (-not (Test-Path "$tess\tesseract.exe")) { throw "Tesseract não instalou" }
          Invoke-WebRequest -Uri "https://github.com/tesseract-ocr/tessdata_fast/raw/main/por.traineddata" -OutFile "$tess\tessdata\por.traineddata"
          & "$tess\tesseract.exe" --list-langs
      - name: Dependências
        run: pip install -r requirements.txt pyinstaller pytest
      - name: Testes
        run: python -m pytest -q tests
      - name: Compilar
        run: pyinstaller --noconfirm hbi.spec
      - name: Testar o .exe (sobe, responde e encerra)
        shell: pwsh
        run: |
          $env:HBI_SEM_NAVEGADOR = "1"
          $p = Start-Process -FilePath "dist\HBI\HBI.exe" -PassThru -WindowStyle Hidden
          Start-Sleep -Seconds 20
          $r = Invoke-WebRequest -Uri "http://127.0.0.1:8765/health" -UseBasicParsing
          if ($r.StatusCode -ne 200) { throw "HBI.exe não respondeu" }
          $esperada = python -c "import hbi; print(hbi.__version__)"
          if ($r.Content -notmatch $esperada) { throw "O .exe informa outra versão: $($r.Content) (esperada $esperada)" }
          $i = Invoke-WebRequest -Uri "http://127.0.0.1:8765/" -UseBasicParsing
          if ($i.Content -notmatch "Analisar edital") { throw "Tela inicial não abriu" }
          Stop-Process -Id $p.Id -Force
      - name: Testar o OCR embutido no .exe
        shell: pwsh
        run: |
          $t = Get-ChildItem -Path dist\HBI -Recurse -Filter tesseract.exe | Select-Object -First 1
          if (-not $t) { throw "tesseract.exe não foi embutido no HBI" }
          $env:TESSDATA_PREFIX = Join-Path $t.DirectoryName "tessdata"
          $langs = & $t.FullName --list-langs 2>&1 | Out-String
          if ($langs -notmatch "por") { throw "OCR sem português: $langs" }
          python -c "from PIL import Image, ImageDraw, ImageFont; i=Image.new('L',(1400,160),255); ImageDraw.Draw(i).text((20,40),'Seringa descartavel 150,00',fill=0,font=ImageFont.truetype('arial.ttf',60)); i.save('ocr_teste.png')"
          $out = & $t.FullName ocr_teste.png stdout -l por --psm 6 -c tessedit_create_tsv=1 2>&1 | Out-String
          if ($out -notmatch "Seringa") { throw "OCR embutido não leu a imagem de teste: $out" }
          Write-Host "OCR embutido OK: $($t.FullName)"
      - name: Versão (para o nome do download)
        shell: pwsh
        run: echo "HBI_VERSAO=$(python -c 'import hbi; print(hbi.__version__)')" >> $env:GITHUB_ENV
      # O GitHub já entrega o resultado compactado: enviar a pasta direto
      # evita um zip dentro de outro zip no download.
      - uses: actions/upload-artifact@v4
        with:
          name: HBI-${{ env.HBI_VERSAO }}-windows
          path: dist/HBI/
