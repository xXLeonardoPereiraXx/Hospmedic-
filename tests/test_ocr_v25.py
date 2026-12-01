"""OCR: detecção das páginas, correção de números e avisos."""
import shutil

import pytest
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from hbi.models.edital import Edital, ItemEdital, _faixas_de_paginas
from hbi.modules import ocr


def test_numeros_corrigidos_so_sem_ambiguidade():
    assert ocr.corrigir_numero("6.7500") == "6,7500"
    assert ocr.corrigir_numero("596.00") == "596,00"
    assert ocr.corrigir_numero("6.,1900") == "6,1900"
    assert ocr.corrigir_numero("1.500") == "1.500"          # milhar: fica
    assert ocr.corrigir_numero("4.699,58") == "4.699,58"
    assert ocr.corrigir_numero("UN") == "UN"
    assert ocr.corrigir_numero("5,12]".strip("|[]¦")) == "5,12"


def test_fonte_embaralhada_e_ilegivel():
    lixo = ('DEDrH~NFvB"BFvF@E"NB"qH@B"CD"@rM"R"xrHyAz"CF@A"{rDFAI"EFuFr@CB"@B"{ErFuB" ' * 6)
    assert ocr.texto_ilegivel(lixo)
    normal = ("O objeto desta licitação é a aquisição de materiais hospitalares para a "
              "Secretaria Municipal de Saúde, conforme especificações do Termo de Referência. " * 3)
    assert not ocr.texto_ilegivel(normal)
    assert ocr.texto_ilegivel("(cid:1)(cid:2)(cid:3)" * 40)


def test_pdf_com_texto_nao_pede_ocr(tmp_path):
    f = tmp_path / "normal.pdf"
    c = canvas.Canvas(str(f), pagesize=A4)
    c.drawString(40, 800, "1 SERINGA 10 ML UN 100 1,50 150,00")
    c.showPage(); c.save()
    assert ocr.paginas_para_ocr(f) == []
    assert ocr.preparar(f).caminho == f


def _imagem_com_texto(tmp_path):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("L", (1700, 700), 255)
    d = ImageDraw.Draw(img)
    try:
        fonte = ImageFont.truetype("DejaVuSans.ttf", 34)
    except OSError:
        pytest.skip("fonte DejaVuSans indisponível")
    linhas = ["1 100,000 UN Seringa descartável 10 ml luer lock 1,5000 150,00",
              "2 10,000 CX Agulha hipodérmica 25 x 7 caixa com 100 8,0000 80,00",
              "3 1.000 PCT Gaze estéril 13 fios 7,5 x 7,5 cm 0,5000 500,00"]
    for k, l in enumerate(linhas):
        d.text((30, 60 + 110 * k), l, fill=0, font=fonte)
    p = tmp_path / "tabela.png"
    img.save(p)
    return p


@pytest.mark.skipif(not ocr.disponivel(), reason="Tesseract (por) não instalado")
def test_tabela_escaneada_vira_texto(tmp_path):
    f = tmp_path / "escaneado.pdf"
    c = canvas.Canvas(str(f), pagesize=A4)
    c.setFont("Helvetica", 10)
    c.drawString(40, 800, "ANEXO I - TERMO DE REFERÊNCIA - Especificação dos produtos")
    c.drawString(40, 785, "Os itens abaixo seguem a tabela em anexo, conforme o processo.")
    c.drawImage(str(_imagem_com_texto(tmp_path)), 30, 450, width=540, height=222)
    c.showPage(); c.save()
    assert ocr.paginas_para_ocr(f) == [1]
    r = ocr.preparar(f, tmp_path)
    assert r.paginas == [1] and r.inteiras == []           # só a região da imagem
    import pdfplumber
    with pdfplumber.open(str(r.caminho)) as pdf:
        texto = pdf.pages[0].extract_text()
    assert "ANEXO I" in texto                              # texto original preservado
    assert "Seringa" in texto and "150,00" in texto and "500,00" in texto


def test_gate_nunca_confiavel_com_itens_de_ocr():
    itens = [ItemEdital(item=k, descricao="X", unidade="UN", quantidade=1, valor_estimado=10,
                        valor_total=10, pagina=5) for k in range(1, 6)]
    e = Edital(origem="x.pdf", itens=itens)
    assert e.diagnostico_extracao()["gate"] == "CONFIAVEL"
    e.paginas_ocr = [5]
    d = e.diagnostico_extracao()
    assert d["gate"] == "REVISAR" and "OCR" in d["motivo_gate"]
    assert e.lido_por_ocr


def test_ocr_em_capa_sem_itens_nao_dispara_alerta_forte():
    itens = [ItemEdital(item=1, descricao="X", unidade="UN", quantidade=1, valor_estimado=10,
                        valor_total=10, pagina=20)]
    e = Edital(origem="x.pdf", itens=itens, paginas_ocr=[1])
    assert not e.lido_por_ocr


def test_faixas_de_paginas():
    assert _faixas_de_paginas([30, 31, 32, 33, 40, 42, 43]) == "30-33, 40, 42-43"
