"""HospMedic Bid Intelligence (HBI).

Automação da análise inicial de editais públicos para comercialização de
produtos hospitalares: leitura do PDF, validação de critérios de
participação (GO/NO-GO), extração dos itens e preenchimento da planilha
padrão da HospMedic, mantendo a revisão humana como etapa final.
"""

# Versão do HBI: o único lugar a mudar a cada entrega. Aparece na tela, no
# relatório, no espelho, na planilha, na janela do HBI.exe e no nome do zip.
# Histórico: 1.0.1 = antiga v20 · 1.0.2 = antiga v24 · 1.0.3 = antiga v25 · 1.0.4 · 1.0.5 · 1.1.0 · 1.1.1 · 1.1.2 · 1.1.3 · 1.1.4 · 1.1.5 · 1.1.6.
__version__ = "1.1.6"
