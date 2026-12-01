"""Modelos de dados do domínio HBI.

Representam as entidades centrais do processo de análise de editais:
cada :class:`ItemEdital` é uma linha da tabela do Termo de Referência,
e :class:`Edital` agrega os itens, os metadados e o resultado da
validação de critérios de participação.

Todos os dados são rastreáveis à origem (página do PDF) — princípio
arquitetural nº 3 do documento mestre.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from hbi.utils.text import float_para_brl

# Abaixo deste número de itens, a consistência interna não é evidência
# suficiente para declarar a extração confiável (ver ``diagnostico_extracao``).
MIN_ITENS_PARA_CONFIANCA = 3


@dataclass
class ItemEdital:
    """Uma linha da tabela de itens do Termo de Referência.

    Attributes:
        item: Número sequencial do item no edital.
        descricao: Descrição do produto conforme o edital.
        unidade: Unidade de fornecimento (ex.: ``"Cx"``, ``"uni"``).
        quantidade: Quantidade estimada.
        valor_estimado: Valor unitário estimado pelo órgão (R$).
        valor_total: Valor total estimado da linha (R$).
        pagina: Página do PDF de onde a linha foi extraída (rastreabilidade).
        lote: Número do lote, em editais organizados por lote (ex.: portal
            BLL, onde a numeração de item reinicia a cada lote). ``None``
            em editais com tabela de itens única.
        descricao_divergente: A leitura pelas bordas desenhadas da tabela
            traz outro texto para este item (descrição possivelmente
            deslocada ou invadida pelo item vizinho). Conferir no PDF.
    """

    item: int
    descricao: str
    unidade: str
    quantidade: float
    valor_estimado: float
    valor_total: float
    pagina: int
    lote: Optional[int] = None
    descricao_divergente: bool = False

    def confere_total(self, tolerancia: float = 0.5) -> bool:
        """Indica se ``quantidade * valor_estimado`` bate com ``valor_total``.

        Usado como coluna de conferência para revisão humana.
        """
        esperado = self.quantidade * self.valor_estimado
        return abs(esperado - self.valor_total) <= tolerancia


@dataclass
class CriterioValidacao:
    """Resultado da checagem de um único critério de participação.

    Attributes:
        nome: Nome legível do critério (ex.: ``"Exige AFE/ANVISA"``).
        presente: Se o critério foi detectado no texto do edital.
        impacto: ``"go"`` (favorável/atende), ``"no_go"`` (impeditivo),
            ``"atencao"`` (requer análise humana) ou ``"checklist"``
            (documento de habilitação padrão; não altera o veredito).
        evidencia: Trecho do edital que embasou a decisão (rastreabilidade).
        categoria: Agrupamento no relatório (ex.: "Regularidade Fiscal e
            Trabalhista"). Vazio para os critérios legados.
    """

    nome: str
    presente: bool
    impacto: str
    evidencia: str = ""
    categoria: str = ""


@dataclass
class ResultadoValidacao:
    """Consolidação da validação de critérios com o veredito GO/NO-GO."""

    criterios: list[CriterioValidacao] = field(default_factory=list)
    veredito: str = "revisar"  # "go", "no_go", "revisar" ou "ilegivel"
    justificativa: str = ""
    # Proporção de caracteres alfabéticos no texto lido do PDF. Um PDF cuja
    # fonte não tem mapeamento para Unicode produz texto sem nenhuma letra
    # reconhecível (só "(cid:N)" ou nada) — aqui fica o indicador que permite
    # distinguir "nenhuma exigência encontrada" de "nada foi lido".
    legibilidade: float = 1.0

    @property
    def impeditivos(self) -> list[CriterioValidacao]:
        """Critérios que, sozinhos, bloqueiam a participação."""
        return [c for c in self.criterios if c.impacto == "no_go" and c.presente]


@dataclass
class Edital:
    """Agrega os dados extraídos e validados de um edital.

    Attributes:
        origem: Caminho do PDF de origem.
        orgao: Nome do órgão/município, quando identificado.
        numero_pregao: Identificação do pregão (ex.: ``"PE 10/2026"``).
        valor_total_estimado: Valor global declarado no edital, se encontrado.
        itens: Lista de :class:`ItemEdital`.
        validacao: Resultado da validação de critérios.
    """

    origem: str
    orgao: Optional[str] = None
    numero_pregao: Optional[str] = None
    # Valor global informado no edital, usado APENAS como referência de porte
    # na triagem (modo validação, onde ainda não há itens extraídos). No modo
    # completo o número oficial é a soma dos itens (``soma_itens``), exata.
    valor_total_estimado: Optional[float] = None
    itens: list[ItemEdital] = field(default_factory=list)
    validacao: Optional[ResultadoValidacao] = None
    # Todos os valores globais declarados no texto (um edital pode trazer mais
    # de um: soma dos itens vs. verba disponível). Registrados para referência;
    # não geram mais aviso de divergência, por decisão de produto.
    valores_declarados: list[float] = field(default_factory=list)
    # Diagnóstico do join de descritivos técnicos (ver ``spec_extractor``).
    # Vazio em editais cuja tabela já traz a descrição completa.
    diagnostico_descritivos: dict = field(default_factory=dict)
    # Informações gerais do certame (sessão, validade da proposta, participação
    # local/regional, contatos, portal) — ver ``modules/info_edital``.
    info: dict = field(default_factory=dict)
    # OCR: páginas lidas por reconhecimento de caracteres (1 = primeira) e
    # páginas que pediam OCR mas ficaram sem (Tesseract indisponível).
    paginas_ocr: list[int] = field(default_factory=list)
    paginas_sem_ocr: list[int] = field(default_factory=list)
    paginas_ocr_inteiras: list[int] = field(default_factory=list)
    # Leitura só de itens e quantidades (opção do usuário, tabela sem preço)
    somente_quantidades: bool = False
    coluna_quantidade: str = ""
    # Análise completa sem itens, mas com tabela só de quantidades: quantos
    # itens a opção "Só itens e quantidades" leria (sugestão ao usuário).
    sugestao_quantidades: int = 0

    @property
    def itens_ocr(self) -> list:
        pags = set(self.paginas_ocr)
        return [i for i in self.itens if i.pagina in pags]

    @property
    def lido_por_ocr(self) -> bool:
        """OCR que afeta a análise: itens lidos de imagem ou páginas inteiras
        trocadas (texto do edital, critérios). Uma capa ou um quadro
        orçamentário em imagem, sem itens, não conta."""
        return bool(self.itens_ocr or self.paginas_ocr_inteiras)

    @property
    def soma_itens(self) -> float:
        """Soma dos ``valor_total`` de todos os itens extraídos."""
        return sum(i.valor_total for i in self.itens)

    @property
    def sequencia_completa(self) -> bool:
        """Indica se os itens formam a sequência 1..N sem lacunas."""
        nums = sorted(i.item for i in self.itens)
        return nums == list(range(1, len(nums) + 1)) if nums else False

    def diagnostico_extracao(self) -> dict:
        """Diagnóstico do gate de extração: confiabilidade dos dados.

        Baseia-se na evidência interna dos próprios itens — a consistência
        (qtd × valor unitário == valor total) e a completude da sequência
        (1..N sem lacunas). O valor global declarado no edital NÃO é usado
        como referência: editais frequentemente declaram valores que divergem
        entre si (soma dos itens vs. verba disponível), então ele não é uma
        âncora confiável. A soma dos itens extraídos é o número oficial.
        """
        total = len(self.itens)
        consistentes = sum(1 for i in self.itens if i.confere_total())
        pct = (consistentes / total * 100) if total else 0.0

        diag = {
            "itens": total,
            "sequencia_completa": self.sequencia_completa,
            "soma_itens": self.soma_itens,
            "linhas_consistentes": consistentes,
            "consistencia_pct": pct,
        }

        # Com pouquíssimos itens a evidência interna é fraca demais: uma tabela
        # com 1 item satisfaz "sequência completa" e "100% consistente"
        # trivialmente, mesmo que a extração tenha perdido todo o resto.
        if total < MIN_ITENS_PARA_CONFIANCA:
            diag["gate"] = "REVISAR"
            diag["motivo_gate"] = (
                f"poucos itens extraídos ({total}) — extração possivelmente "
                "incompleta"
            )
        elif pct >= 98 and self.sequencia_completa:
            diag["gate"] = "CONFIAVEL"
            diag["motivo_gate"] = "consistência interna alta e sequência completa"
        else:
            diag["gate"] = "REVISAR"
            diag["motivo_gate"] = "consistência interna baixa ou sequência incompleta"

        # Checagem adicional, independente da evidência interna: a soma pode
        # fechar consigo mesma e ainda assim estar incompleta, quando um
        # grupo inteiro de itens (um lote, uma seção) ficou de fora — a
        # consistência interna não enxerga o que não foi lido (visto no Fundo
        # Estadual de Saúde do PR, PE 107/2026: 7 de 9 lotes, contas corretas,
        # 32% do valor faltando). Isso não troca o número oficial
        # (``soma_itens`` continua sendo a soma dos itens extraídos, por
        # definição) nem usa o declarado como referência de valor — só rebaixa
        # a confiança quando a diferença é grande demais para ser a divergência
        # normal entre valores que o mesmo edital às vezes declara.
        # Usa só o valor ÚNICO já escolhido (``valor_total_estimado``), com
        # preferência por contexto de "...estimado da contratação" — não a
        # lista completa de valores declarados, que costuma trazer ruído sem
        # relação com o total (ex.: o teto de R$ 80.000,00 da exclusividade
        # ME/EPP da Lei Complementar 123, capturado como "valor até R$
        # 80.000,00... exclusiva"). Comparar contra esse ruído dispararia
        # alarme falso em qualquer lote pequeno que custe menos que o teto.
        diag["valor_declarado_diverge"] = False
        if self.somente_quantidades:
            # Sem preço não há conta para conferir: a única prova é a
            # sequência. Nunca CONFIAVEL; quantidades vazias/zero apontadas.
            sem_qtd = [i.item for i in self.itens if not i.quantidade]
            diag["linhas_consistentes"] = 0
            diag["consistencia_pct"] = 0.0
            diag["sem_preco"] = True
            diag["itens_sem_quantidade"] = sem_qtd
            diag["gate"] = "REVISAR"
            partes = [f"leitura só de itens e quantidades (sem preço por item, opção do "
                      f"usuário); conferência automática só pela sequência"]
            partes.append("sequência completa" if self.sequencia_completa
                          else "SEQUÊNCIA INCOMPLETA — itens podem ter ficado de fora")
            if sem_qtd:
                partes.append(f"{len(sem_qtd)} item(ns) sem quantidade ou com 0: "
                              f"{_faixas_de_paginas(sem_qtd)}")
            if total == 0:
                partes = ["nenhuma tabela com Item, Descrição e Quantidade encontrada "
                          "(a leitura só de quantidades exige tabela com bordas desenhadas)"]
            diag["motivo_gate"] = "; ".join(partes)
            diag["a_conferir"] = _a_conferir(diag, self)
            return diag
        d = self.valor_total_estimado
        if d and self.soma_itens and self.soma_itens < d * 0.97:
            diag["valor_declarado_diverge"] = True
            diag["valor_declarado_referencia"] = d
            if diag["gate"] == "CONFIAVEL":
                diag["gate"] = "REVISAR"
            diag["motivo_gate"] = (
                f"{diag['motivo_gate']}; a soma dos itens "
                f"(R$ {float_para_brl(self.soma_itens)}) fica abaixo do valor "
                f"que o edital declara (R$ {float_para_brl(d)}) — confira se "
                "algum item, lote ou seção ficou de fora da extração"
            )
        # Segunda opinião das bordas desenhadas: as contas fecham com a
        # descrição errada quando a leitura por texto desloca os textos de um
        # item para o outro (Ponta Grossa PE 171/2026 TR antes da 1.1.1:
        # 100% das contas certas, todas as descrições no item errado).
        divergentes = [i.item for i in self.itens if i.descricao_divergente]
        diag["descricoes_divergentes"] = divergentes
        if divergentes:
            diag["gate"] = "REVISAR"
            diag["motivo_gate"] = (
                f"descrições de {len(divergentes)} item(ns) diferem da leitura pelas bordas "
                f"da tabela (itens {_faixas_de_paginas(divergentes)}) — podem estar "
                f"deslocadas ou misturadas com o item vizinho; conferir no PDF; "
                f"{diag['motivo_gate']}"
            )
        # OCR troca caracteres parecidos (8/B, 0/O, vírgula/ponto): mesmo com
        # as contas fechando, um número lido errado pode fechar por acaso e a
        # descrição não tem conferência automática. Nunca CONFIAVEL.
        itens_ocr = self.itens_ocr
        if itens_ocr:
            diag["gate"] = "REVISAR"
            diag["motivo_gate"] = (
                f"{len(itens_ocr)} de {total} itens lidos por OCR (páginas "
                f"{_faixas_de_paginas(self.paginas_ocr)}) — conferir item a item no PDF; "
                f"{diag['motivo_gate']}"
            )
        if self.paginas_sem_ocr:
            diag["gate"] = "REVISAR"
            diag["motivo_gate"] = (
                f"páginas {_faixas_de_paginas(self.paginas_sem_ocr)} são imagem ou têm "
                "fonte ilegível e não puderam ser lidas (OCR indisponível); "
                f"{diag['motivo_gate']}"
            )
        diag["a_conferir"] = _a_conferir(diag, self)
        return diag


def _a_conferir(diag: dict, edital) -> list[str]:
    """O que o usuário deve conferir na leitura dos itens, em frases diretas.

    É o que aparece na tela e no relatório no lugar do rótulo do gate
    (CONFIAVEL/REVISAR), que ficava ao lado do veredito GO/REVISAR e
    confundia. O gate continua calculado (testes, logs, regressão); só
    deixou de ser mostrado. OCR e páginas sem leitura têm alerta próprio.
    """
    pontos = []
    total = diag["itens"]
    if total == 0:
        return pontos
    div = diag.get("descricoes_divergentes") or []
    if div:
        pontos.append(
            f"Descrições de {len(div)} item(ns) não batem com a leitura pelas bordas da tabela "
            f"(itens {_faixas_de_paginas(div)}): podem estar deslocadas ou misturadas com o "
            "item vizinho. Estão marcadas \"CONFERIR DESCRIÇÃO\" na planilha.")
    if total < MIN_ITENS_PARA_CONFIANCA:
        pontos.append(f"Só {total} item(ns) encontrado(s): a leitura pode estar incompleta.")
    if not diag["sequencia_completa"]:
        pontos.append("A numeração dos itens tem lacunas: algum item pode ter ficado de fora "
                      "(veja \"Números ausentes\" no relatório).")
    if diag.get("sem_preco"):
        sem_qtd = diag.get("itens_sem_quantidade") or []
        if sem_qtd:
            pontos.append(f"{len(sem_qtd)} item(ns) sem quantidade ou com 0: "
                          f"{_faixas_de_paginas(sem_qtd)}.")
        return pontos
    erradas = total - diag["linhas_consistentes"]
    if erradas:
        pontos.append(f"{erradas} item(ns) com quantidade × valor unitário diferente do total: "
                      "marcados \"REVISAR\" na planilha.")
    if diag.get("valor_declarado_diverge"):
        pontos.append(
            f"A soma dos itens (R$ {float_para_brl(diag['soma_itens'])}) fica abaixo do valor "
            f"que o edital declara (R$ {float_para_brl(diag['valor_declarado_referencia'])}): "
            "algum item, lote ou seção pode ter ficado de fora.")
    return pontos


def _faixas_de_paginas(pags: list[int]) -> str:
    """[30, 31, 32, 33, 40] -> '30-33, 40'."""
    out, ini, ant = [], None, None
    for p in sorted(pags):
        if ini is None:
            ini = ant = p
        elif p == ant + 1:
            ant = p
        else:
            out.append(f"{ini}-{ant}" if ant > ini else str(ini))
            ini = ant = p
    if ini is not None:
        out.append(f"{ini}-{ant}" if ant > ini else str(ini))
    return ", ".join(out)
