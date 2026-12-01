"""Módulo ``edital_validator``: validação de critérios de participação.

Aplica o catálogo de critérios de ``config/criterios_espelho.py`` sobre o
texto do edital e produz um veredito **GO / NO-GO / REVISAR**, com a
evidência textual de cada critério (rastreabilidade). Os critérios derivam do
"Espelho de Documentos de Licitação Hospitalar" — os documentos e exigências
que definem se a HospMedic consegue participar de um certame.

Filosofia (documento mestre): o sistema sinaliza; a decisão final é humana.
Por isso o veredito padrão para exigências detectadas é *revisar*, e não uma
recusa automática.
"""
from __future__ import annotations

import re

from hbi.config import criterios_espelho, settings
from hbi.models.edital import CriterioValidacao, ResultadoValidacao
from hbi.utils.logger import get_logger
from hbi.utils.text import normalizar_espacos

log = get_logger(__name__)


def _evidencia(texto: str, match: re.Match) -> str:
    """Retorna um trecho curto ao redor do match, para rastreabilidade."""
    ini = max(0, match.start() - 40)
    fim = min(len(texto), match.end() + 40)
    return normalizar_espacos(texto[ini:fim])


# Detecta rótulos de resumo do edital respondidos com "NÃO". Muitos editais
# trazem um quadro-resumo ("EXCLUSIVO ME/EPP/EQUIPARADAS: NÃO"), onde o termo
# aparece mas a resposta o nega. A janela cobre o rótulo até o ':' e a resposta
# logo depois, tolerando o restante do rótulo entre o match e os dois-pontos.
_NEGACAO_APOS_ROTULO = re.compile(
    r"[^\n:]{0,30}:\s*n[ãa]o\b", re.IGNORECASE
)


def _negado_como_resposta(texto: str, match: re.Match) -> bool:
    """True se o match for um rótulo de resumo respondido com "NÃO".

    Ex.: ``"EXCLUSIVO ME/EPP/EQUIPARADAS:\\nNÃO"`` — o termo existe, mas a
    resposta nega. A checagem parte do fim do match e admite alguns caracteres
    do próprio rótulo (ex.: ``/EQUIPARADAS``) antes do ``:`` e do ``NÃO``.
    """
    trecho = texto[match.end(): match.end() + 40]
    return bool(_NEGACAO_APOS_ROTULO.match(trecho))


def resposta_exclusiva_me_epp(texto: str) -> tuple[bool | None, str]:
    """Lê a resposta do quadro-resumo sobre licitação exclusiva ME/EPP.

    Muitos editais trazem um quadro ("Licitação Exclusiva ME/EPP: Sim/Não").
    Detectar exclusividade por texto corrido é enganoso — a palavra aparece em
    muitos contextos, inclusive negada. Esta função procura o rótulo e lê o
    Sim/Não associado, que é a fonte autoritativa.

    Returns:
        (True, evidência)  se o quadro responde "Sim";
        (False, evidência) se responde "Não";
        (None, "")         se não há quadro-resumo identificável (aí o critério
                           fica a cargo da varredura por variantes).
    """
    # Formato A — rótulo seguido diretamente do valor:
    #   "EXCLUSIVO ME/EPP/EQUIPARADAS: NÃO"
    #   ou, sem dois-pontos, como célula de tabela (Itaipulândia):
    #   "EXCLUSIVO ME/EPP/EQUIPARADAS  NÃO    PREFERÊNCIA ..."
    # Sem dois-pontos o valor precisa FECHAR a célula (quebra de linha ou
    # vários espaços): "item exclusivo ME/EPP não poderá..." é frase, não
    # resposta do quadro.
    a = re.search(
        r"exclusiv[oa]\s+me\s*/?\s*epp[^\n:]{0,15}"
        r"(?::\s*\n?\s*(sim|n[ãa]o)\b|\s+(sim|n[ãa]o)(?=\s{2,}|\s*\n|\s*$))",
        texto,
        re.IGNORECASE,
    )
    if a:
        valor = a.group(1) or a.group(2)
        return valor.lower().startswith("s"), _evidencia(texto, a)

    # Formato B — quadro de 4 colunas achatado pelo PDF, onde "Licitação
    # Exclusiva" é a 1ª coluna e o 1º "Sim/Não" da linha de valores é a
    # resposta dela: "Licitação Exclusiva Cota reservada ... \n Sim Sim ...".
    b = re.search(
        r"licita[çc][ãa]o exclusiva[^\n]{0,80}\n[^\n]{0,40}\n\s*(sim|n[ãa]o)\b",
        texto,
        re.IGNORECASE,
    )
    if b:
        return b.group(1).lower().startswith("s"), _evidencia(texto, b)

    # Formato C — caixas de marcar (☒ = marcada, ☐ = desmarcada):
    #   "Edital Exclusivo ME/EPP? \n☒ Sim ☐ Não"
    # A caixa marcada decide a resposta; qual das duas vem primeiro no texto
    # não importa, então as posições de "☒" são comparadas às de "Sim"/"Não".
    c = re.search(
        r"exclusiv[oa]\s+me\s*/?\s*epp\s*\?\s*\n?\s*"
        r"([☒☐])\s*sim\s+([☒☐])\s*n[ãa]o",
        texto, re.IGNORECASE,
    )
    if c:
        return c.group(1) == "☒", _evidencia(texto, c)

    return None, ""


def resposta_cota_reservada_me_epp(texto: str) -> tuple[bool | None, str]:
    """Lê a resposta do quadro-resumo sobre reserva de cota ME/EPP.

    Mesmo raciocínio de :func:`resposta_exclusiva_me_epp`: quando o edital
    traz um campo de resumo dedicado, ele é a fonte autoritativa — e é comum
    o mesmo quadro trazer "Exclusivo ME/EPP?" e "Reserva de cota ME/EPP?"
    lado a lado, cada um com sua própria caixa marcada.
    """
    a = re.search(
        r"reserva\s+de\s+cota\s+me\s*/?\s*epp[^\n:]{0,15}"
        r"(?::\s*\n?\s*(sim|n[ãa]o)\b|\s+(sim|n[ãa]o)(?=\s{2,}|\s*\n|\s*$))",
        texto, re.IGNORECASE,
    )
    if a:
        valor = a.group(1) or a.group(2)
        return valor.lower().startswith("s"), _evidencia(texto, a)

    c = re.search(
        r"reserva\s+de\s+cota\s+me\s*/?\s*epp\s*\?\s*\n?\s*"
        r"([☒☐])\s*sim\s+([☒☐])\s*n[ãa]o",
        texto, re.IGNORECASE,
    )
    if c:
        return c.group(1) == "☒", _evidencia(texto, c)

    return None, ""


def _primeira_variante(texto: str, variantes: list[str]) -> re.Match | None:
    """Procura, em ordem, cada variante/sinônimo e devolve o primeiro match.

    Basta uma variante casar para o critério ser considerado presente. As
    variantes são testadas na ordem em que aparecem no catálogo (da mais
    específica para a mais genérica, por convenção). Um match que seja um
    rótulo de resumo respondido com "NÃO" é ignorado (segue procurando).
    """
    for padrao in variantes:
        for m in re.finditer(padrao, texto, re.IGNORECASE):
            if _negado_como_resposta(texto, m):
                continue  # "campo: NÃO" — não conta como presente
            return m
    return None


_LIMIAR_LEGIBILIDADE = 0.15


def _legibilidade(texto: str) -> float:
    """Fração de caracteres alfabéticos no texto (ignorando espaços).

    PDFs com fonte sem mapeamento Unicode (comum em arquivos passados por
    certas ferramentas de conversão) produzem extração sem nenhuma letra
    reconhecível. Mesmo editais com muita tabela numérica passam de 50%;
    abaixo de 15% é sinal de que o PDF não tem texto legível, não de que o
    conteúdo é "só números".
    """
    amostra = texto[:30000]  # a legibilidade não varia por seção do documento
    sem_espaco = re.sub(r"\s", "", amostra)
    if not sem_espaco:
        return 0.0
    return sum(c.isalpha() for c in sem_espaco) / len(sem_espaco)


# Um edital completo traz dezenas de exigências (habilitação, declarações,
# julgamento). Com menos que isto encontrado, o arquivo é parcial: nunca GO.
MIN_CRITERIOS_PARA_GO = 8


def validar(texto_edital: str) -> ResultadoValidacao:
    """Avalia os critérios de participação e devolve o veredito.

    Args:
        texto_edital: Texto integral (ou das primeiras páginas) do edital.

    Returns:
        :class:`ResultadoValidacao` com todos os critérios e o veredito.
    """
    legibilidade = _legibilidade(texto_edital)
    if legibilidade < _LIMIAR_LEGIBILIDADE:
        # Sem texto legível não há o que avaliar: um veredito GO aqui seria
        # "nenhuma exigência encontrada" por não ter lido nada, não porque o
        # edital é favorável. Devolve-se um veredito próprio, sem rodar a
        # varredura de critérios (que só daria falsos "não encontrado").
        return ResultadoValidacao(
            criterios=[],
            veredito="ilegivel",
            justificativa=(
                "O texto deste PDF não pôde ser lido (apenas "
                f"{legibilidade:.0%} de caracteres reconhecíveis — a fonte do "
                "arquivo provavelmente não tem mapeamento para texto). "
                "Nenhum critério foi avaliado; este edital precisa ser lido "
                "por outro meio (nova exportação do PDF ou OCR) antes de "
                "qualquer decisão de participação."
            ),
            legibilidade=legibilidade,
        )


    # O quadro-resumo (quando existe) é a fonte autoritativa para a
    # exclusividade ME/EPP e para a cota reservada; tem prioridade sobre a
    # varredura por texto.
    resumo_exclusiva, ev_exclusiva = resposta_exclusiva_me_epp(texto_edital)
    resumo_cota, ev_cota = resposta_cota_reservada_me_epp(texto_edital)

    criterios: list[CriterioValidacao] = []
    for _id, nome, categoria, variantes, impacto in criterios_espelho.CRITERIOS:
        if _id == "exclusiva_me_epp" and resumo_exclusiva is not None:
            criterios.append(
                CriterioValidacao(
                    nome=nome,
                    presente=resumo_exclusiva,
                    impacto=impacto,
                    evidencia=ev_exclusiva,
                    categoria=categoria,
                )
            )
            continue
        if _id == "cota_reservada" and resumo_cota is not None:
            criterios.append(
                CriterioValidacao(
                    nome=nome,
                    presente=resumo_cota,
                    impacto=impacto,
                    evidencia=ev_cota,
                    categoria=categoria,
                )
            )
            continue

        # Cada critério casa se QUALQUER uma de suas variantes/sinônimos
        # aparecer no texto — é isso que torna a busca robusta a diferenças
        # de redação entre editais.
        m = _primeira_variante(texto_edital, variantes)
        criterios.append(
            CriterioValidacao(
                nome=nome,
                presente=bool(m),
                impacto=impacto,
                evidencia=_evidencia(texto_edital, m) if m else "",
                categoria=categoria,
            )
        )

    # O veredito considera apenas os critérios de DECISÃO; os documentos de
    # habilitação ('checklist') compõem a lista de conferência, mas não
    # transformam sozinhos um edital em NO-GO.
    impeditivos = [c for c in criterios if c.impacto == "no_go" and c.presente]
    atencoes = [c for c in criterios if c.impacto == "atencao" and c.presente]

    if impeditivos:
        veredito = "no_go"
        justificativa = "Critério(s) impeditivo(s): " + ", ".join(
            c.nome for c in impeditivos
        )
    elif atencoes:
        veredito = "revisar"
        justificativa = (
            "Sem impeditivo automático, mas há exigências que precisam de "
            "conferência documental: " + ", ".join(c.nome for c in atencoes)
        )
    elif sum(1 for c in criterios if c.presente) < MIN_CRITERIOS_PARA_GO:
        # Quase nada do edital foi encontrado: o arquivo provavelmente não é o
        # edital completo (só o ETP, o termo de referência ou um anexo). "Não
        # achei exigência" não é o mesmo que "não há exigência": nunca GO.
        veredito = "revisar"
        achados = sum(1 for c in criterios if c.presente)
        justificativa = (
            f"Só {achados} de {len(criterios)} critérios foram encontrados no texto: o "
            "arquivo pode não ser o edital completo (ex.: só o Estudo Técnico Preliminar "
            "ou o Termo de Referência). Confira se há outro arquivo com o edital e suas "
            "exigências de habilitação antes de decidir."
        )
    else:
        veredito = "go"
        justificativa = "Nenhuma exigência crítica detectada no texto analisado."

    resultado = ResultadoValidacao(
        criterios=criterios, veredito=veredito, justificativa=justificativa,
        legibilidade=legibilidade,
    )
    log.info("Validação: veredito=%s (%d critérios)", veredito, len(criterios))
    return resultado


# --- Extração de metadados do edital ----------------------------------------

def detectar_metadados(texto_edital: str) -> dict:
    """Extrai metadados básicos (órgão, número do pregão, valor global).

    Retorna um dicionário com chaves ``orgao``, ``numero_pregao`` e
    ``valor_total_estimado`` (qualquer uma pode ser ``None``).
    """
    dados: dict[str, object] = {
        "orgao": None,
        "numero_pregao": None,
        "valor_total_estimado": None,
        "valores_declarados": [],
    }

    # O nome do órgão vem logo após "MUNICÍPIO DE"/"PREFEITURA MUNICIPAL DE".
    # Captura palavras em maiúsculas até encontrar um delimitador comum
    # (ESTADO, PARANÁ, quebra de linha, CNPJ...), evitando engolir o cabeçalho
    # inteiro quando o extrator junta tudo numa linha só.
    m_orgao = re.search(
        r"(?:MUNIC[ÍI]PIO|PREFEITURA MUNICIPAL)\s+DE\s+"
        r"([A-ZÀ-Ú][A-ZÀ-Ú]*(?:\s+(?!ESTADO|PARAN[ÁA]|PA[ÇC]O|CNPJ|RUA|AV|"
        r"CEP|FONE|EDITAL|PREG[ÃA]O|PROCESSO|SECRETARIA|ESTADO)[A-ZÀ-Ú]{2,})*)",
        texto_edital,
    )
    if m_orgao:
        dados["orgao"] = normalizar_espacos(m_orgao.group(1)).title()

    # "EDITAL DE PREGÃO Nº 050/2026 — REGISTRO DE PREÇOS Nº 032/2026": o
    # número que vem COLADO em "PREGÃO" é o do pregão; o padrão longo, que
    # aceita "REGISTRO DE PREÇOS" no meio, só entra se este não existir.
    m_preg = re.search(
        r"PREG[ÃA]O\s*(?:\(?ELETR[ÔO]NICO\)?)?\s*(?:\(?SRP\)?)?\s*N[º°o.]*\s*(\d+/\d{4})",
        texto_edital, re.IGNORECASE,
    ) or re.search(
        r"PREG[ÃA]O\s*(?:\(?ELETR[ÔO]NICO\)?)?"
        r"(?:[\s\S]{0,50}?(?:REGISTRO|PRE[ÇC]OS|SRP))?"
        r"[\s\S]{0,15}?N[º°]?\s*([\d]+/\d{4})",
        texto_edital,
        re.IGNORECASE,
    )
    if m_preg:
        dados["numero_pregao"] = "PE " + m_preg.group(1)

    # Número malformado no próprio edital ("R$1.053,946,03") não é lido: cortá-lo
    # em "1.053,94" mostraria um valor errado como se fosse certo.
    # Aceita as várias formas de declarar o valor global do certame, na mesma
    # linha: "valor máximo estimado", "preço máximo global estimado",
    # "valor total estimado"... e o R$ com ou sem espaço antes do número.
    # Um mesmo edital pode declarar mais de um valor (e eles nem sempre
    # concordam), então todos são coletados.
    from hbi.utils.text import brl_para_float

    candidatos: list[tuple[str, float]] = []
    for m in re.finditer(
        r"((?:valor|pre[çc]o)[^\n]{0,60}?estimad[oa][^\n]{0,60}?)R\$\s*([\d.]+,\d{2})(?![\d,])",
        texto_edital,
        re.IGNORECASE,
    ):
        candidatos.append((m.group(1).lower(), brl_para_float(m.group(2))))

    # Fallback: alguns editais trazem só "Valor: R$ ..." ou "Valor máximo da
    # licitação: R$ ..." no resumo, sem a palavra "estimado".
    if not candidatos:
        for m in re.finditer(
            r"(valor[^\n]{0,40}?)R\$\s*([\d.]+,\d{2})(?![\d,])",
            texto_edital,
            re.IGNORECASE,
        ):
            candidatos.append((m.group(1).lower(), brl_para_float(m.group(2))))

    if candidatos:
        # Preferência pelo rótulo mais específico da tabela de itens
        # ("valor total estimado da contratação"); na ausência dele, o
        # primeiro valor encontrado.
        escolhido = next(
            (v for ctx, v in candidatos if "contrata" in ctx),
            candidatos[0][1],
        )
        dados["valor_total_estimado"] = escolhido
        vistos: list[float] = []
        for _, v in candidatos:
            if v not in vistos:
                vistos.append(v)
        dados["valores_declarados"] = vistos

    return dados
