"""Serviço de orquestração do pipeline HBI (fluxo TO-BE).

Encadeia os módulos independentes na ordem do fluxo desejado:

    seleção do PDF -> leitura -> validação -> extração -> organização
    -> preenchimento -> (revisão humana)

A revisão humana permanece fora do pipeline automatizado, por design.
"""
from __future__ import annotations

from pathlib import Path

from hbi.config import settings
from hbi.models.edital import Edital
from hbi.modules import info_edital, ocr
from hbi.modules import (
    edital_validator, excel_exporter, spec_extractor, table_extractor,
)
from hbi.modules.pdf_reader import PdfReader
from hbi.utils.logger import get_logger

log = get_logger(__name__)

# Páginas iniciais que concentram as regras de participação do edital.
# A validação de critérios varre o documento inteiro: os documentos de
# habilitação (regularidade fiscal, econômico-financeira, declarações) costumam
# ficar no meio ou no fim do edital, não no preâmbulo. Ler só as primeiras
# páginas gerava falsos "ausente". None = sem limite.
PAGINAS_VALIDACAO = None


def processar_edital(
    caminho_pdf: str | Path,
    destino_xlsx: str | Path | None = None,
    nome_original: str | None = None,
    somente_quantidades: bool = False,
) -> Edital:
    """Executa o pipeline completo para um edital em PDF.

    ``somente_quantidades``: opção marcada pelo usuário para editais cuja
    tabela não traz preço por item — lê só item, descrição, unidade (se
    houver) e a quantidade "a ser contratada". Não é tentada sozinha.

    Args:
        caminho_pdf: Caminho do edital.
        destino_xlsx: Caminho de saída da planilha. Se ``None``, grava em
            ``data/output/<nome_do_pdf>.xlsx``.

    Returns:
        O :class:`Edital` populado (itens + validação), já exportado.
    """
    caminho_pdf = Path(caminho_pdf)
    log.info("Processando edital: %s", caminho_pdf.name)

    # 0) Páginas escaneadas ou com fonte ilegível: OCR numa cópia de trabalho.
    #    Daqui em diante tudo lê ``lido`` (o próprio original, se nada mudou).
    r_ocr = ocr.preparar(caminho_pdf, _pasta_trabalho(destino_xlsx))
    lido = r_ocr.caminho

    with PdfReader(lido) as leitor:
        # 1) Validação de critérios (usa apenas as páginas iniciais).
        texto_ini = leitor.texto_rapido(limite_paginas=PAGINAS_VALIDACAO)
        metadados = edital_validator.detectar_metadados(texto_ini)
        validacao = edital_validator.validar(texto_ini)
        info = info_edital.extrair_informacoes(
            texto_ini, nome_original or caminho_pdf.name, metadados["orgao"],
            metadados["numero_pregao"])

        # 2) Extração da tabela de itens (varre o documento inteiro; as
        #    âncoras numéricas se autoidentificam, sem depender de páginas fixas).
        coluna_qtd = ""
        sugestao_qtd = 0
        if somente_quantidades:
            from hbi.modules.cell_extractor import extrair_quantidades

            itens, orfas_qtd, coluna_qtd = extrair_quantidades(lido)
            from hbi.modules import unidades

            unidades.corrigir(itens)          # "EMBALAGE M" -> "EMBALAGEM"
        else:
            itens, extras_grade = table_extractor.melhor_extracao(leitor, lido)
            if itens:
                from hbi.modules import unidades

                n_und = unidades.completar_de_outra_tabela(itens, lido)
                if n_und:
                    log.info("Unidades completadas por outra tabela do edital "
                             "(mesmo item e mesma quantidade): %d itens.", n_und)
            if not itens:
                # Só uma SUGESTÃO para o usuário: nada é lido sem ele pedir.
                from hbi.modules.cell_extractor import extrair_quantidades, sequencia_ok

                try:
                    sug, _, _ = extrair_quantidades(lido)
                    sugestao_qtd = len(sug) if len(sug) >= 3 and sequencia_ok(sug) else 0
                except Exception:  # noqa: BLE001
                    sugestao_qtd = 0

        # 3) Descritivos técnicos completos, quando o edital os mantém em
        #    seção separada da tabela (padrão SESA/Curitiba). O join usa lote
        #    ou número do item, conforme a indexação do próprio documento.
        tipo_chave, descritivos = spec_extractor.extrair_descritivos(texto_ini)
        diag_descritivos = spec_extractor.aplicar_descritivos(
            itens, tipo_chave, descritivos
        )

    edital = Edital(
        origem=str(caminho_pdf),
        orgao=metadados["orgao"],
        numero_pregao=metadados["numero_pregao"],
        valor_total_estimado=metadados["valor_total_estimado"],
        valores_declarados=metadados.get("valores_declarados", []),
        itens=itens,
        validacao=validacao,
        info=info,
        paginas_ocr=r_ocr.paginas,
        paginas_ocr_inteiras=r_ocr.inteiras,
        paginas_sem_ocr=[p for p in r_ocr.precisava if p not in r_ocr.paginas],
        somente_quantidades=somente_quantidades,
        coluna_quantidade=coluna_qtd,
        sugestao_quantidades=sugestao_qtd,
    )
    edital.diagnostico_descritivos = diag_descritivos

    # 4) Preenchimento da planilha padrão.
    if destino_xlsx is None:
        destino_xlsx = settings.OUTPUT_DIR / (caminho_pdf.stem + ".xlsx")
    excel_exporter.exportar(edital, destino_xlsx)

    return edital


def validar_edital(caminho_pdf: str | Path, nome_original: str | None = None) -> Edital:
    """Executa **apenas** a validação de critérios (GO/NO-GO), sem extrair
    itens nem gerar planilha.

    Útil para uma triagem rápida: decidir se vale a pena seguir com a
    análise completa do edital.

    Args:
        caminho_pdf: Caminho do edital.

    Returns:
        Um :class:`Edital` preenchido apenas com metadados e validação
        (``itens`` vazio).
    """
    caminho_pdf = Path(caminho_pdf)
    log.info("Validando edital (somente critérios): %s", caminho_pdf.name)

    r_ocr = ocr.preparar(caminho_pdf, _pasta_trabalho(None))

    with PdfReader(r_ocr.caminho) as leitor:
        texto_ini = leitor.texto_rapido(limite_paginas=PAGINAS_VALIDACAO)
        metadados = edital_validator.detectar_metadados(texto_ini)
        validacao = edital_validator.validar(texto_ini)
        info = info_edital.extrair_informacoes(
            texto_ini, nome_original or caminho_pdf.name, metadados["orgao"],
            metadados["numero_pregao"])

    return Edital(
        origem=str(caminho_pdf),
        orgao=metadados["orgao"],
        numero_pregao=metadados["numero_pregao"],
        valor_total_estimado=metadados["valor_total_estimado"],
        valores_declarados=metadados.get("valores_declarados", []),
        itens=[],
        validacao=validacao,
        info=info,
        paginas_ocr=r_ocr.paginas,
        paginas_ocr_inteiras=r_ocr.inteiras,
        paginas_sem_ocr=[p for p in r_ocr.precisava if p not in r_ocr.paginas],
    )


def _pasta_trabalho(destino_xlsx) -> Path | None:
    """Onde guardar o PDF com OCR: ao lado da saída, ou na pasta temporária."""
    if destino_xlsx is not None:
        return Path(destino_xlsx).parent
    return None
