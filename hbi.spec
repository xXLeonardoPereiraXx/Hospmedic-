# -*- mode: python ; coding: utf-8 -*-
# Receita do PyInstaller para o HBI.exe (gerar com:  pyinstaller --noconfirm hbi.spec)
#
# Gera uma PASTA dist/HBI com o HBI.exe dentro (modo "onedir"): abre bem mais
# rápido que um .exe único, que se descompacta inteiro a cada execução.
import glob
import os

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

datas = [
    ("webapp/templates", "webapp/templates"),
    ("webapp/static", "webapp/static"),
    ("data/Modelo_de_Planilha_de_Licitacao.xlsx", "data"),
]
datas += collect_data_files("pdfminer")    # tabelas de codificação de fontes dos PDFs
datas += collect_data_files("reportlab")   # métricas de fonte usadas no espelho em PDF

datas += collect_data_files("pypdfium2_raw")  # renderização das páginas para o OCR

# --- OCR: Tesseract embutido (pasta _internal/tesseract) ---------------------
# Procura em HBI_TESSERACT_DIR ou na instalação padrão do Windows. Só entra o
# idioma português (por.traineddata). Sem o Tesseract, o HBI.exe é gerado do
# mesmo jeito e avisa, no relatório, as páginas que não pôde ler.
binaries = collect_dynamic_libs("pypdfium2_raw")
tess = os.environ.get("HBI_TESSERACT_DIR", r"C:\Program Files\Tesseract-OCR")
if os.path.isfile(os.path.join(tess, "tesseract.exe")) and \
        os.path.isfile(os.path.join(tess, "tessdata", "por.traineddata")):
    for arq in glob.glob(os.path.join(tess, "*.exe")) + glob.glob(os.path.join(tess, "*.dll")):
        if os.path.basename(arq).lower().startswith(("unins", "tesseract-uninstall")):
            continue
        datas.append((arq, "tesseract"))
    datas.append((os.path.join(tess, "tessdata", "por.traineddata"), "tesseract/tessdata"))
    for cfg in glob.glob(os.path.join(tess, "tessdata", "configs", "*")):
        datas.append((cfg, "tesseract/tessdata/configs"))
    print(f"[hbi.spec] Tesseract embutido de {tess}")
else:
    print("[hbi.spec] AVISO: Tesseract com português não encontrado - HBI.exe SEM OCR")

hidden = collect_submodules("hbi") + collect_submodules("webapp")

a = Analysis(
    ["hbi_desktop.py"],
    pathex=["."],
    datas=datas,
    binaries=binaries,
    hiddenimports=hidden,
    # nada disso é usado pelo HBI: fica de fora para o pacote ficar menor
    excludes=["pandas", "numpy", "matplotlib", "scipy", "tkinter", "IPython",
              "pytest", "gunicorn", "PyQt5", "PySide6"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="HBI",
    console=True,          # a janela mostra que o HBI está aberto; fechá-la encerra
    icon="webapp/static/hbi.ico",
)
coll = COLLECT(exe, a.binaries, a.datas, name="HBI")
