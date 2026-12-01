"""OCR das páginas sem texto legível (Tesseract, português).

Quando entra: só nas páginas que precisam, decididas uma a uma —

* página com texto em fonte sem mapeamento (o PDF devolve "(cid:12)" no
  lugar das letras: São José dos Pinhais 212);
* página em que uma imagem grande (40%+ da página) quase não tem texto por
  cima: tabela ou página escaneada colada no PDF (Pinhalão 62).

Como entra: cada uma dessas páginas é renderizada (300 dpi) e passada ao
Tesseract, que devolve a mesma página com uma camada de texto invisível na
posição de cada palavra. As páginas são trocadas num PDF de trabalho e o
resto da ferramenta lê esse PDF como leria qualquer outro: âncoras,
conferência qtd × unitário = total, critérios, informações gerais.

O que NÃO faz: não decide nada sozinho. Edital lido por OCR sai sempre
marcado (gate REVISAR, avisos no relatório, no espelho e na planilha),
porque o OCR troca caracteres parecidos (8/B, 0/O, 1/l, vírgula/ponto).

Sem o Tesseract instalado (ou sem o português), nada muda: o edital é lido
como antes e o relatório avisa que o OCR não estava disponível.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from hbi.utils.logger import get_logger

log = get_logger(__name__)

DPI = 300
_CID = re.compile(r"\(cid:\d+\)")


@dataclass
class ResultadoOCR:
    """O que o OCR fez num edital (vai para relatório, espelho e planilha)."""
    caminho: Path                       # PDF a ler (o original, se nada mudou)
    paginas: list[int] = field(default_factory=list)   # páginas lidas por OCR (1 = primeira)
    inteiras: list[int] = field(default_factory=list)  # dessas, as trocadas por inteiro
    disponivel: bool = True             # Tesseract encontrado?
    precisava: list[int] = field(default_factory=list)  # páginas que pediam OCR

    @property
    def aplicado(self) -> bool:
        return bool(self.paginas)

    @property
    def faltou(self) -> bool:
        """Havia páginas para OCR, mas o Tesseract não estava disponível."""
        return bool(self.precisava) and not self.paginas


# --------------------------------------------------------------- Tesseract
def _executavel() -> tuple[str | None, str | None]:
    """(caminho do tesseract, pasta tessdata) — embutido no .exe ou instalado."""
    candidatos: list[Path] = []
    base = getattr(sys, "_MEIPASS", None)          # dentro do HBI.exe
    if base:
        candidatos.append(Path(base) / "tesseract")
    if os.environ.get("HBI_TESSERACT"):
        candidatos.append(Path(os.environ["HBI_TESSERACT"]))
    candidatos += [Path(r"C:\Program Files\Tesseract-OCR"),
                   Path(r"C:\Program Files (x86)\Tesseract-OCR")]
    for pasta in candidatos:
        if pasta.is_file():
            pasta = pasta.parent
        for nome in ("tesseract.exe", "tesseract"):
            exe = pasta / nome
            if exe.is_file():
                tess = pasta / "tessdata"
                return str(exe), str(tess) if tess.is_dir() else None
    no_path = shutil.which("tesseract")
    return (no_path, None) if no_path else (None, None)


def _ambiente(tessdata: str | None) -> dict:
    env = dict(os.environ, OMP_THREAD_LIMIT="1")
    if tessdata:
        env["TESSDATA_PREFIX"] = tessdata
    return env


def disponivel() -> bool:
    """Tesseract com o idioma português instalado?"""
    exe, tessdata = _executavel()
    if not exe:
        return False
    try:
        r = subprocess.run([exe, "--list-langs"], capture_output=True, text=True,
                           timeout=20, env=_ambiente(tessdata), **_sem_janela())
    except (OSError, subprocess.SubprocessError):
        return False
    return "por" in (r.stdout + r.stderr).split()


def _sem_janela() -> dict:
    """No Windows, não abre uma janela preta a cada página."""
    if sys.platform == "win32":
        return {"creationflags": 0x08000000}  # CREATE_NO_WINDOW
    return {}


# --------------------------------------------------------------- detecção
def medidas_texto(texto: str) -> tuple[int, float, float]:
    """(nº de palavras, fração de palavras com caixa trocada no meio, fração de símbolos).

    Fonte sem mapeamento troca cada letra por outro caractere: o texto sai
    com palavras como "qDCFCB" e "DEDrH~NFvB" (minúscula seguida de maiúscula
    no meio da palavra) e muita pontuação no lugar dos espaços. Em texto
    normal as duas coisas são raras (sublinhados de formulário não contam).
    """
    palavras = re.findall(r"[^\W\d_]+", texto)
    sem_espaco = re.sub(r"[\s_]", "", texto)
    simbolos = sum(1 for c in sem_espaco if not c.isalnum() and c not in ".,;:-/()%$ºª°")
    trocadas = sum(1 for w in palavras if re.search(r"[a-zà-ú][A-ZÀ-Ú]", w))
    return (len(palavras), trocadas / max(1, len(palavras)), simbolos / max(1, len(sem_espaco)))


def texto_ilegivel(texto: str) -> bool:
    """Fonte sem mapeamento: '(cid:12)' ou letras trocadas no lugar do texto."""
    if _CID.search(texto):
        limpo = _CID.sub("", texto)
        if len(_CID.findall(texto)) > sum(c.isalpha() for c in limpo):
            return True
        texto = limpo
    n, trocadas, simbolos = medidas_texto(texto)
    return n >= 30 and trocadas >= 0.15 and simbolos >= 0.15


@dataclass
class Plano:
    """O que fazer em cada página: trocar a página inteira (fonte ilegível ou
    página toda escaneada) ou acrescentar o texto de regiões de imagem."""
    paginas: list[int] = field(default_factory=list)              # troca inteira
    regioes: dict[int, list[tuple]] = field(default_factory=dict)  # pág -> [(x0,top,x1,bottom)]

    @property
    def todas(self) -> list[int]:
        return sorted(set(self.paginas) | set(self.regioes))


def _assinatura(im, p) -> tuple:
    """Imagem que se repete em muitas páginas (timbre, logo) não é conteúdo."""
    return (round(im["x0"] / 5), round(im["top"] / 5), round(im["x1"] / 5), round(im["bottom"] / 5),
            round(p.width), round(p.height))


def planejar(caminho) -> Plano:
    """Decide, página a página, onde o OCR é necessário."""
    import pdfplumber
    from collections import Counter

    plano = Plano()
    with pdfplumber.open(str(caminho)) as pdf:
        n = len(pdf.pages)
        repetidas = Counter()
        for p in pdf.pages:
            for a in {_assinatura(im, p) for im in p.images}:
                repetidas[a] += 1
        for i, p in enumerate(pdf.pages, 1):
            try:
                texto = p.extract_text() or ""
                if texto_ilegivel(texto):
                    plano.paginas.append(i)
                    continue
                area = p.width * p.height
                palavras = None
                regioes = []
                for im in p.images:
                    if n >= 4 and repetidas[_assinatura(im, p)] >= max(3, n * 0.3):
                        continue
                    x0, x1 = max(im["x0"], 0), min(im["x1"], p.width)
                    y0, y1 = max(im["top"], 0), min(im["bottom"], p.height)
                    if y1 <= 0.18 * p.height or y0 >= 0.82 * p.height:
                        continue                 # timbre de cabeçalho ou rodapé
                    if x1 - x0 < 0.3 * p.width or (x1 - x0) * (y1 - y0) < 0.04 * area:
                        continue                 # ícone, carimbo, assinatura
                    if palavras is None:
                        palavras = p.extract_words()
                    por_cima = sum(1 for w in palavras
                                   if x0 <= (w["x0"] + w["x1"]) / 2 <= x1
                                   and y0 <= (w["top"] + w["bottom"]) / 2 <= y1)
                    if por_cima < 5:             # imagem sem texto por cima
                        regioes.append((x0, y0, x1, y1))
                if not regioes:
                    continue
                coberta = sum((b[2] - b[0]) * (b[3] - b[1]) for b in regioes) / area
                if len(texto.strip()) < 40 or (coberta >= 0.6 and len(palavras or []) < 40):
                    plano.paginas.append(i)      # página praticamente toda escaneada
                else:
                    plano.regioes[i] = regioes
            finally:
                p.flush_cache()
    return plano


def paginas_para_ocr(caminho) -> list[int]:
    """Páginas (1 = primeira) que precisam de OCR."""
    return planejar(caminho).todas


# --------------------------------------------------------------- execução
def _renderizar(caminho, n: int):
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(str(caminho))
    try:
        pagina = doc[n - 1]
        larg, alt = pagina.get_size()
        img = pagina.render(scale=DPI / 72).to_pil().convert("L")
    finally:
        doc.close()
    return img, larg, alt


# Correções seguras de número lido por OCR (só onde não há ambiguidade):
# "6.7500" e "596.00" são decimais (milhar sempre tem 3 dígitos depois do
# ponto); "6.,1900" e "6,.19" são vírgula com sujeira. "1.500" fica como está.
_DEC_PONTO = re.compile(r"^(R\$)?(\d{1,3}(?:\.\d{3})*|\d+)\.(\d{2}|\d{4})$")
_SUJEIRA = re.compile(r"^(R\$)?(\d[\d.]*)[.,]{2,}(\d{2,4})$")


def corrigir_numero(tok: str) -> str:
    m = _SUJEIRA.match(tok)
    if m:
        return f"{m.group(1) or ''}{m.group(2)},{m.group(3)}"
    m = _DEC_PONTO.match(tok)
    if m:
        return f"{m.group(1) or ''}{m.group(2)},{m.group(3)}"
    return tok


def _tesseract_tsv(exe, tessdata, imagem, pasta: Path, nome: str, psm: str) -> list[list[str]]:
    png = pasta / f"{nome}.png"
    imagem.save(png, dpi=(DPI, DPI))
    try:
        # "-c tessedit_create_tsv=1" em vez do atalho "tsv": o atalho depende do
        # arquivo tessdata/configs/tsv, que nem toda instalação traz.
        r = subprocess.run([exe, str(png), "stdout", "-l", "por", "--dpi", str(DPI),
                            "--psm", psm, "-c", "tessedit_create_tsv=1"],
                           check=True, capture_output=True, timeout=300,
                           env=_ambiente(tessdata), **_sem_janela())
    finally:
        png.unlink(missing_ok=True)
    palavras, linhas = [], {}
    for linha in r.stdout.decode("utf-8", "replace").splitlines()[1:]:
        campos = linha.split("\t")
        if len(campos) < 12:
            continue
        chave = tuple(campos[1:5])                 # página, bloco, parágrafo, linha
        if campos[0] == "4":
            linhas[chave] = tuple(int(v) for v in campos[6:10])
        elif campos[0] == "5" and campos[11].strip():
            palavras.append(campos + [chave])
    # cada palavra leva a caixa da sua linha (topo e altura comuns)
    for campos in palavras:
        campos.append(linhas.get(campos[12]))
    return palavras


def _escrever(c, palavras, x0: float, y0: float, alt: float) -> None:
    """Escreve as palavras do Tesseract, invisíveis, na posição de cada uma.

    Cada palavra leva um espaço depois (sem ele os leitores de PDF colam as
    palavras vizinhas). Números passam por ``corrigir_numero``.
    """
    k = DPI / 72
    for campos in palavras:
        if float(campos[10]) < 30:
            continue
        left, top, w, h = (int(v) for v in campos[6:10])
        if campos[13]:
            # Todas as palavras da linha na mesma base e no mesmo tamanho: com
            # a altura de cada palavra, linhas vizinhas se sobrepõem e o leitor
            # embaralha as letras das duas ("A C u a t p o...").
            _, top, _, h = campos[13]
        # Linhas verticais da tabela viram "|", "[" ou "]" (soltos ou colados:
        # "|largura", "5,12]"). Não aparecem em texto de edital: saem.
        texto = corrigir_numero(campos[11].strip().strip("|[]¦"))
        if not texto:
            continue
        altura = max(h / k, 4)
        largura = max(w / k, 1)
        tam = altura * 0.6
        t = c.beginText()
        t.setTextRenderMode(3)                    # invisível, como o Tesseract faz
        t.setFont("Helvetica", tam)
        natural = c.stringWidth(texto, "Helvetica", tam) or 1
        t.setHorizScale(100 * largura / natural)
        t.setTextOrigin(x0 + left / k, alt - (y0 + top / k) - altura * 0.7)
        t.textOut(texto)
        t.setHorizScale(100)
        t.textOut(" ")
        c.drawText(t)


def _ocr_pagina(caminho, n: int, pasta: Path, exe: str, tessdata: str | None) -> Path:
    """Página inteira: a imagem da página com o texto lido por cima (o texto
    original da página, ilegível, é descartado)."""
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas as rl_canvas

    img, larg, alt = _renderizar(caminho, n)
    palavras = _tesseract_tsv(exe, tessdata, img, pasta, f"p{n:04d}", "3")
    destino = pasta / f"p{n:04d}.pdf"
    c = rl_canvas.Canvas(str(destino), pagesize=(larg, alt))
    c.drawImage(ImageReader(img.convert("RGB")), 0, 0, width=larg, height=alt)
    _escrever(c, palavras, 0, 0, alt)
    c.showPage()
    c.save()
    return destino


def _ocr_regioes(caminho, n: int, regioes, pasta: Path, exe: str,
                 tessdata: str | None) -> Path:
    """Regiões de imagem: PDF de 1 página só com o texto lido, invisível, na
    posição de cada palavra — para sobrepor à página original."""
    from reportlab.pdfgen import canvas as rl_canvas

    img, larg, alt = _renderizar(caminho, n)
    k = DPI / 72
    destino = pasta / f"r{n:04d}.pdf"
    c = rl_canvas.Canvas(str(destino), pagesize=(larg, alt))
    for j, (x0, y0, x1, y1) in enumerate(regioes):
        recorte = img.crop((int(x0 * k), int(y0 * k), int(x1 * k), int(y1 * k)))
        palavras = _tesseract_tsv(exe, tessdata, recorte, pasta, f"r{n:04d}_{j}", "6")
        confs = [float(cp[10]) for cp in palavras]
        # Foto, gráfico ou carimbo: o Tesseract devolve pouca coisa, com
        # confiança baixa. Essa região não é texto e fica como estava.
        if len(palavras) < 15 or sum(confs) / len(confs) < 60:
            log.info("Página %d: região de imagem sem texto legível, ignorada.", n)
            continue
        _escrever(c, palavras, x0, y0, alt)
    c.showPage()
    c.save()
    return destino


def preparar(caminho, pasta_trabalho=None) -> ResultadoOCR:
    """Devolve o PDF a ser lido: o original, ou uma cópia com OCR onde
    precisa. Nunca altera o arquivo original."""
    from pypdf import PdfReader, PdfWriter

    from hbi.utils import cancelamento

    caminho = Path(caminho)
    plano = planejar(caminho)
    precisa = plano.todas
    if not precisa:
        return ResultadoOCR(caminho=caminho)
    exe, tessdata = _executavel()
    if not exe or not disponivel():
        log.warning("Páginas %s precisam de OCR, mas o Tesseract (português) não "
                    "está disponível.", precisa)
        return ResultadoOCR(caminho=caminho, disponivel=False, precisava=precisa)

    pasta = Path(tempfile.mkdtemp(prefix="hbi_ocr_", dir=pasta_trabalho))
    log.info("OCR: páginas inteiras %s; regiões de imagem nas páginas %s",
             plano.paginas, sorted(plano.regioes))
    trabalhadores = max(1, min(4, (os.cpu_count() or 2) - 1))
    with ThreadPoolExecutor(trabalhadores) as ex:
        futuros = {n: ex.submit(_ocr_pagina, caminho, n, pasta, exe, tessdata)
                   for n in plano.paginas}
        futuros.update({n: ex.submit(_ocr_regioes, caminho, n, reg, pasta, exe, tessdata)
                        for n, reg in plano.regioes.items()})
        lidas = {}
        for n, fut in futuros.items():
            cancelamento.checar()
            try:
                lidas[n] = fut.result()
            except Exception as exc:  # noqa: BLE001 — página fica como estava
                log.warning("OCR falhou na página %d (%s).", n, exc)

    # regiões que não renderam texto nenhum não contam como página lida
    for n in [n for n in lidas if n in plano.regioes]:
        if not (PdfReader(str(lidas[n])).pages[0].extract_text() or "").strip():
            del lidas[n]
    if not lidas:
        return ResultadoOCR(caminho=caminho, precisava=[])
    original = PdfReader(str(caminho))
    w = PdfWriter()
    for i, pagina in enumerate(original.pages, 1):
        if i in lidas and i in plano.paginas:
            w.add_page(PdfReader(str(lidas[i])).pages[0])
        elif i in lidas:
            nova = w.add_page(pagina)
            nova.merge_page(PdfReader(str(lidas[i])).pages[0])
        else:
            w.add_page(pagina)
    destino = pasta / (caminho.stem[:80] + "_ocr.pdf")
    with open(destino, "wb") as fh:
        w.write(fh)
    log.info("OCR concluído: %d de %d página(s).", len(lidas), len(precisa))
    return ResultadoOCR(caminho=destino, paginas=sorted(lidas), precisava=precisa,
                        inteiras=sorted(n for n in lidas if n in plano.paginas))


AVISO_CURTO = ("EDITAL LIDO POR OCR (imagem convertida em texto): confira item a item "
               "quantidade, valores e descrição no PDF original.")
AVISO_LONGO = (
    "Parte deste edital estava como imagem (ou com fonte ilegível) e foi lida por "
    "reconhecimento de caracteres (OCR). O OCR pode trocar caracteres parecidos — "
    "8 e B, 0 e O, 1 e l, vírgula e ponto — e errar números, unidades e palavras. "
    "Os resultados abaixo são um ponto de partida: confira item a item no PDF "
    "original, principalmente quantidades e valores, antes de usar na proposta."
)
