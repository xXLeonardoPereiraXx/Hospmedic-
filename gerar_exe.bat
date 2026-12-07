@echo off
REM Gera o HBI.exe neste computador (Windows, com Python 3.10+ instalado).
REM Resultado: dist\HBI\HBI.exe  e  dist\HBI-<versao>-windows.zip  (para distribuir)
cd /d "%~dp0"
echo == Criando ambiente isolado para a compilacao ==
python -m venv .venv-exe || goto erro
call .venv-exe\Scripts\activate.bat
python -m pip install --upgrade pip >nul
pip install -r requirements.txt pyinstaller pytest || goto erro
if not exist "C:\Program Files\Tesseract-OCR\tessdata\por.traineddata" (
  echo.
  echo AVISO: Tesseract com portugues nao encontrado em "C:\Program Files\Tesseract-OCR".
  echo O HBI.exe sera gerado SEM OCR. Para incluir: instale o Tesseract ^(UB Mannheim^)
  echo e copie por.traineddata para a pasta tessdata. Detalhes em COMO_GERAR_O_EXE.md.
  echo.
)
echo == Testes ==
python -m pytest -q tests || goto erro
echo == Compilando ==
pyinstaller --noconfirm hbi.spec || goto erro
for /f %%v in ('python -c "import hbi; print(hbi.__version__)"') do set HBI_VERSAO=%%v
powershell -NoProfile -Command "Compress-Archive -Path dist\HBI -DestinationPath dist\HBI-%HBI_VERSAO%-windows.zip -Force" || goto erro
echo.
echo Pronto!  HBI v%HBI_VERSAO%  Programa: dist\HBI\HBI.exe   Pacote: dist\HBI-%HBI_VERSAO%-windows.zip
pause
exit /b 0
:erro
echo.
echo Falhou. Veja a mensagem acima.
pause
exit /b 1
