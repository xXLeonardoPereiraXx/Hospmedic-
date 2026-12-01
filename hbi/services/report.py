"""Serviço de relatório: resumo textual da validação e da extração.

Gera um relatório legível (para console e/ou arquivo) que apoia a etapa de
revisão humana, destacando o veredito GO/NO-GO e os pontos de atenção.
"""
from __future__ import annotations

from pathlib import Path

from hbi import __version__

from hbi.models.edital import Edital
from hbi.utils.text import float_para_brl

_SIMBOLO = {"go": "[GO]", "no_go": "[NO-GO]", "revisar": "[REVISAR]",
            "ilegivel": "[ILEGÍVEL]", "atencao": "!", }



def _bloco_informacoes(edital: Edital) -> list[str]:
    """Sessão, validade, participação local/regional, contatos e portal."""
    i = getattr(edital, "info", None) or {}
    if not i:
        return []
    s, v, l = i.get("sessao") or {}, i.get("validade") or {}, i.get("local_regional") or {}
    c, po, o = i.get("contatos") or {}, i.get("portal") or {}, i.get("origem") or {}
    out = ["", "── Informações gerais " + "─" * 46]
    out.append(f"  Origem             : {o.get('orgao') or '(não identificado)'}"
               f"{' - ' + o['uf'] if o.get('uf') else ''}")
    out.append(f"  Sessão pública     : {s.get('data_sessao', '(não identificada)')}"
               f"{' às ' + s['hora_sessao'] if s.get('hora_sessao') else ''}")
    out.append(f"  Portal de disputa  : {po.get('portal', '(não identificado)')}")
    out.append(f"  Validade proposta  : "
               f"{str(v['validade_proposta_dias']) + ' dias' if v.get('validade_proposta_dias') else '(não identificada)'}")
    if l.get("local_regional"):
        out.append(f"  Local/regional     : SIM — {l.get('tipo')}")
        out.append(f"        └ evidência: {l.get('evidencia', '')[:150]}")
    else:
        out.append("  Local/regional     : não identificado no edital")
    out.append(f"  E-mails do órgão   : {', '.join(c.get('emails') or []) or '(não identificados)'}")
    out.append(f"  Telefones          : {', '.join(c.get('telefones') or []) or '(não identificados)'}")
    if c.get("pregoeiro"):
        out.append(f"  Pregoeiro(a)       : {c['pregoeiro']}")
    for d in i.get("divergencias") or []:
        out.append(f"  ⚠ Conferir: {d}")
    return out


def _bloco_ocr(edital: Edital) -> list[str]:
    """Aviso de OCR em destaque, logo no topo do relatório."""
    from hbi.models.edital import _faixas_de_paginas
    from hbi.modules.ocr import AVISO_LONGO

    out: list[str] = []
    if getattr(edital, "paginas_ocr", None) and not edital.lido_por_ocr:
        out += ["", f"Nota: as páginas {_faixas_de_paginas(edital.paginas_ocr)} têm imagens com "
                "texto, lidas por OCR; nenhum item veio delas."]
    if getattr(edital, "paginas_ocr", None) and edital.lido_por_ocr:
        out += ["", "!" * 68,
                f"!!  ATENÇÃO: EDITAL LIDO POR OCR — páginas "
                f"{_faixas_de_paginas(edital.paginas_ocr)}",
                "!" * 68]
        out += ["  " + l for l in _quebrar(AVISO_LONGO, 64)]
        itens_ocr = edital.itens_ocr
        if itens_ocr:
            out.append(f"  Itens vindos dessas páginas: {len(itens_ocr)} de {len(edital.itens)}"
                       " (coluna Confere = \"CONFERIR (OCR)\" na planilha).")
        out.append("!" * 68)
    if getattr(edital, "paginas_sem_ocr", None):
        out += ["", "!" * 68,
                f"!!  PÁGINAS NÃO LIDAS: {_faixas_de_paginas(edital.paginas_sem_ocr)}",
                "  Estão como imagem ou com fonte ilegível e o OCR não está",
                "  disponível neste computador. Itens e exigências dessas",
                "  páginas podem estar faltando na análise.",
                "!" * 68]
    return out


def _numeros_ausentes(edital: Edital) -> str:
    """'1-7, 45, 50-51' — buracos na numeração (só sem reinício por lote)."""
    from hbi.models.edital import _faixas_de_paginas

    nums = [i.item for i in edital.itens]
    if not nums or any(b < a for a, b in zip(nums, nums[1:])):
        return ""
    falt = sorted(set(range(1, max(nums) + 1)) - set(nums))
    return _faixas_de_paginas(falt) if falt else ""


def _quebrar(texto: str, largura: int) -> list[str]:
    linhas, atual = [], ""
    for palavra in texto.split():
        if len(atual) + len(palavra) + 1 > largura:
            linhas.append(atual)
            atual = palavra
        else:
            atual = f"{atual} {palavra}".strip()
    if atual:
        linhas.append(atual)
    return linhas


def montar_relatorio(edital: Edital) -> str:
    """Monta o relatório textual completo do edital processado."""
    linhas: list[str] = []
    add = linhas.append

    add("=" * 68)
    add(f"HBI v{__version__} — Relatório de Análise de Edital")
    add("=" * 68)
    linhas.extend(_bloco_ocr(edital))
    add(f"Origem        : {Path(edital.origem).name}")
    add(f"Órgão         : {edital.orgao or '(não identificado)'}")
    add(f"Pregão        : {edital.numero_pregao or '(não identificado)'}")
    linhas.extend(_bloco_informacoes(edital))
    add(f"Itens         : {len(edital.itens)}")
    if getattr(edital, "sugestao_quantidades", 0):
        add(f"  >> Nenhum item com preço, mas há uma tabela com {edital.sugestao_quantidades} itens "
            "só com quantidades.")
        add("     Se o edital não traz preço por item, analise de novo com a opção")
        add("     \"Só itens e quantidades\".")
    # No modo completo o valor oficial é a SOMA DOS ITENS extraídos — número
    # exato e derivado dos dados reais da tabela. Editais costumam declarar
    # valores globais que divergem entre si (soma dos itens vs. verba
    # disponível); esses não são usados aqui para evitar ruído.
    if getattr(edital, "somente_quantidades", False):
        add("Valor total   : (sem preço por item no edital — leitura só de quantidades)")
        if edital.valor_total_estimado:
            add(f"Valor global declarado no edital: R$ "
                f"{float_para_brl(edital.valor_total_estimado)} (só referência)")
    else:
        add(f"Valor total   : R$ {float_para_brl(edital.soma_itens)}  "
            f"(soma dos {len(edital.itens)} itens)")

    # --- Leitura dos itens: fatos e o que conferir (o rótulo do gate,
    #     CONFIAVEL/REVISAR, não é mais mostrado — confundia com o veredito) ---
    diag = edital.diagnostico_extracao()
    add("")
    add("LEITURA DOS ITENS")
    if diag.get("a_conferir"):
        add("  Conferir:")
        for p in diag["a_conferir"]:
            add(f"   - {p}")
    add(f"  Sequência 1..N completa : {'sim' if diag['sequencia_completa'] else 'NÃO'}")
    faltam = _numeros_ausentes(edital)
    if faltam:
        add(f"  Números ausentes        : {faltam}")
    if diag.get("sem_preco"):
        add("")
        add("LEITURA SÓ DE QUANTIDADES (opção marcada pelo usuário)")
        add(f"  Coluna de quantidade usada : \"{edital.coluna_quantidade or '(não identificada)'}\"")
        add("  Sem preço por item não há a conta qtd × unitário = total: confira no")
        add("  PDF se a coluna de quantidade é a certa e se as descrições estão completas.")
        if diag.get("itens_sem_quantidade"):
            from hbi.models.edital import _faixas_de_paginas
            add(f"  Itens sem quantidade ou com 0 : "
                f"{_faixas_de_paginas(diag['itens_sem_quantidade'])}")
    else:
        add(f"  Linhas consistentes     : {diag['linhas_consistentes']}/{diag['itens']}"
            f" ({diag['consistencia_pct']:.1f}%)")

    # --- Join de descritivos técnicos (editais com descrição em seção à parte) ---
    dd = getattr(edital, "diagnostico_descritivos", None) or {}
    if dd.get("tipo_chave"):
        add("")
        add(f"DESCRITIVOS   : {dd['descritivos']} blocos indexados por "
            f"{dd['tipo_chave']}; {dd['itens_enriquecidos']} itens enriquecidos")
        if dd.get("itens_sem_descritivo"):
            add(f"  Itens sem descritivo : {dd['itens_sem_descritivo'][:15]}")
        if dd.get("descritivos_orfaos"):
            add(f"  Descritivos órfãos   : {dd['descritivos_orfaos'][:15]}")

    # Veredito.
    if edital.validacao is not None:
        v = edital.validacao
        add("")
        add(f"VEREDITO      : {_SIMBOLO.get(v.veredito, v.veredito.upper())} "
            f"{v.veredito.upper()}")
        add(f"Justificativa : {v.justificativa}")
        add("")
        add("Critérios avaliados:")
        for c in v.criterios:
            marca = "x" if c.presente else " "
            add(f"  [{marca}] ({c.impacto:7}) {c.nome}")
            if c.presente and c.evidencia:
                add(f"        └ evidência: …{c.evidencia}…")

    # Itens que falharam na conferência automática.
    suspeitos = [i for i in edital.itens if not i.confere_total()]
    add("")
    if getattr(edital, "somente_quantidades", False):
        add("Conferência qtd × valor = total: não se aplica (edital sem preço por item).")
    elif suspeitos:
        add(f"Itens a revisar (qtd × valor ≠ total): {len(suspeitos)}")
        for i in suspeitos[:15]:
            add(f"  - item {i.item}: q={i.quantidade} × {float_para_brl(i.valor_estimado)}"
                f" ≠ {float_para_brl(i.valor_total)}")
    else:
        add("Todos os itens passaram na conferência automática (qtd × valor = total).")

    # Unidades vazias ou fora da whitelist: conferir no edital.
    from hbi.modules import unidades
    sem_unidade = unidades.suspeitas(edital.itens)
    if sem_unidade:
        mostra = ", ".join(str(n) for n in sem_unidade[:20])
        mais = f" (+{len(sem_unidade) - 20})" if len(sem_unidade) > 20 else ""
        add(f"Unidades a conferir (vazias ou fora da lista): {len(sem_unidade)} itens — {mostra}{mais}")

    add("=" * 68)
    return "\n".join(linhas)


def salvar_relatorio(edital: Edital, destino: str | Path) -> Path:
    """Salva o relatório textual em ``destino`` e retorna o caminho."""
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(montar_relatorio(edital), encoding="utf-8")
    return destino


def montar_relatorio_validacao(edital: Edital) -> str:
    """Relatório enxuto: apenas metadados e a validação GO/NO-GO.

    Usado no modo "somente validação", quando não há extração de itens.
    """
    linhas: list[str] = []
    add = linhas.append

    add("=" * 68)
    add(f"HBI v{__version__} — Validação de Critérios (GO/NO-GO)")
    add("=" * 68)
    linhas.extend(_bloco_ocr(edital))
    add(f"Origem        : {Path(edital.origem).name}")
    add(f"Órgão         : {edital.orgao or '(não identificado)'}")
    add(f"Pregão        : {edital.numero_pregao or '(não identificado)'}")
    linhas.extend(_bloco_informacoes(edital))
    if edital.valor_total_estimado is not None:
        # Na triagem não há extração de itens, então mostramos o valor
        # informado no edital apenas como referência de PORTE (ordem de
        # grandeza para decidir se vale participar). Não é tratado como
        # verdade absoluta — o valor exato sai da soma dos itens no modo
        # completo. Editais podem declarar mais de um valor global; usamos
        # o primeiro/mais específico só para dimensionar.
        add(f"Valor de referência : R$ {float_para_brl(edital.valor_total_estimado)} "
            f"(estimativa de porte, informada no edital)")

    if edital.validacao is not None:
        v = edital.validacao
        add("")
        add(f"VEREDITO      : {_SIMBOLO.get(v.veredito, v.veredito.upper())} "
            f"{v.veredito.upper()}")
        add(f"Justificativa : {v.justificativa}")

        _adicionar_criterios_por_categoria(add, v.criterios)

    add("=" * 68)
    return "\n".join(linhas)


def _adicionar_criterios_por_categoria(add, criterios) -> None:
    """Escreve os critérios agrupados por categoria, em formato de checklist.

    Os critérios de decisão (impacto go/atenção/no_go) aparecem primeiro, com
    a evidência textual; os documentos de habilitação ('checklist') vêm em
    seguida, agrupados pelas seções do Espelho de Documentos, mostrando
    presença/ausência e um total por seção.
    """
    from hbi.config.criterios_espelho import CATEGORIAS

    # agrupa preservando a ordem de CATEGORIAS
    por_cat: dict[str, list] = {cat: [] for cat in CATEGORIAS}
    for c in criterios:
        por_cat.setdefault(c.categoria or "Outros", []).append(c)

    for categoria in por_cat:
        itens = por_cat[categoria]
        if not itens:
            continue
        presentes = sum(1 for c in itens if c.presente)
        add("")
        add(f"── {categoria}  ({presentes}/{len(itens)}) "
            + "─" * max(0, 48 - len(categoria)))
        for c in itens:
            marca = "X" if c.presente else " "
            add(f"  [{marca}] {c.nome}")
            # evidência só para os critérios de decisão presentes (mantém o
            # checklist de habilitação enxuto e legível)
            if c.presente and c.evidencia and c.impacto in ("go", "atencao", "no_go"):
                add(f"        └ evidência: …{c.evidencia}…")


def salvar_relatorio_validacao(edital: Edital, destino: str | Path) -> Path:
    """Salva o relatório enxuto de validação em ``destino``."""
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(montar_relatorio_validacao(edital), encoding="utf-8")
    return destino
