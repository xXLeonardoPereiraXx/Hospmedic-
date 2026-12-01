"""1.1.5 — o mesmo texto não é lido duas vezes, e um PDF trocado é relido."""
import os
import time

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from hbi.modules import pdf_reader
from hbi.modules.pdf_reader import PdfReader, textos_pypdf
from hbi.modules.table_extractor import _coletar_linhas


def _pdf(caminho, textos):
    c = canvas.Canvas(str(caminho), pagesize=A4)
    for t in textos:
        c.drawString(72, 700, t)
        c.showPage()
    c.save()


def test_texto_e_lido_uma_vez_por_arquivo(tmp_path, monkeypatch):
    f = tmp_path / "edital.pdf"
    _pdf(f, ["Pagina um", "Pagina dois"])
    assert [t.strip() for t in textos_pypdf(f)] == ["Pagina um", "Pagina dois"]

    import pypdf
    def proibido(*a, **k):
        raise AssertionError("releu o PDF")
    monkeypatch.setattr(pypdf, "PdfReader", proibido)
    assert [t.strip() for t in textos_pypdf(f)] == ["Pagina um", "Pagina dois"]


def test_pdf_trocado_com_o_mesmo_nome_e_relido(tmp_path):
    # na pasta de trabalho o arquivo sempre se chama edital.pdf
    f = tmp_path / "edital.pdf"
    _pdf(f, ["Primeiro edital"])
    assert "Primeiro" in textos_pypdf(f)[0]
    time.sleep(0.01)
    _pdf(f, ["Segundo edital com outro texto"])
    os.utime(f, ns=(time.time_ns(), time.time_ns()))
    assert "Segundo" in textos_pypdf(f)[0]


def test_linhas_da_pagina_ficam_na_memoria_do_leitor(tmp_path, monkeypatch):
    f = tmp_path / "e.pdf"
    _pdf(f, ["1 Seringa 10 ml UN 10 2,00 20,00", "2 Agulha 25x7 UN 5 1,00 5,00"])
    with PdfReader(f) as r:
        primeira = _coletar_linhas(r, 0, None)
        monkeypatch.setattr(pdf_reader, "sem_marca_dagua",
                            lambda p: (_ for _ in ()).throw(AssertionError("releu a página")))
        assert _coletar_linhas(r, 0, None) == primeira
        assert _coletar_linhas(r, 1, None) == [l for l in primeira if l[1] == 2]
