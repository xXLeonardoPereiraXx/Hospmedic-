# Versões do HBI

A partir de 24/11/2026 o HBI usa versões no formato **MAIOR.MENOR.CORREÇÃO**
(ex.: 1.0.3). A versão fica em `hbi/__init__.py` e aparece na tela, no
relatório, no espelho, na planilha e no nome do download.

Regra para as próximas: correções e melhorias que não mudam o jeito de usar
sobem o último número (1.0.4); recurso novo visível ao cliente sobe o do meio
(1.1.0); mudança que quebra o uso anterior sobe o primeiro (2.0.0).

| Versão | Nome antigo | Data | Principal mudança | Detalhes |
|---|---|---|---|---|
| 1.1.6 | — | 01/12/2026 | Logo/HBI clicável para o início; só "HBI" + versão no topo; área de envio deixa claro que aceita vários PDFs | CHANGELOG_1.1.6.md |
| 1.1.5 | — | 30/11/2026 | Editais grandes até 3,5× mais rápidos; engrenagem de Configurações; tema claro/escuro; faixa da análise em andamento | CHANGELOG_1.1.5.md |
| 1.1.4 | — | 30/11/2026 | Unidade do rótulo "Unid. Padrão" (UEL), de outra tabela do edital e herdada pelas cotas reservadas (Quitandinha); réguas de cabeçalho/rodapé e cabeçalhos repetidos na leitura pelas bordas | CHANGELOG_1.1.4.md |
| 1.1.3 | — | 27/11/2026 | Tabela de itens repetida por inteiro no documento (TR + estudo técnico): usa uma cópia | CHANGELOG_1.1.3.md |
| 1.1.2 | — | 27/11/2026 | Descrições deslocadas viram "conferir"; falsos positivos de ME/EPP, lote e local/regional; sem o rótulo CONFIAVEL/REVISAR na tela | CHANGELOG_1.1.2.md |
| 1.1.1 | — | 27/11/2026 | Moldura da página não é mais confundida com a tabela (Ponta Grossa 171/2026) | CHANGELOG_1.1.1.md |
| 1.1.0 | — | 25/11/2026 | Pasta do servidor: cópia de cada análise para a pasta do colaborador na rede; tela de envio mais limpa | CHANGELOG_1.1.0.md |
| 1.0.5 | — | 24/11/2026 | Leitura por células: quebra de página, marca d'água, salto de numeração (Cincatarina, Iguaraçu) | CHANGELOG_1.0.5.md |
| 1.0.4 | — | 24/11/2026 | Modo "Só itens e quantidades" (edital sem preço) + correções de veredito e valor | CHANGELOG_1.0.4.md |
| 1.0.3 | v25 | 23-24/11/2026 | OCR integrado + indicador de versão | CHANGELOG_1.0.3.md |
| 1.0.2 | v24 | 16/11/2026 | Leitura pelas células desenhadas + whitelist de unidades (inclui v23: logo e condições comerciais) | CHANGELOG_v24.md, CHANGELOG_v23.md |
| 1.0.1 | v20 | 11/2026 | Versão de teste entregue ao cliente (HBI.exe) | CHANGELOG_v20.md |

Versões intermediárias de desenvolvimento (v17 a v22) ficam nos arquivos
CHANGELOG_vNN.md.
