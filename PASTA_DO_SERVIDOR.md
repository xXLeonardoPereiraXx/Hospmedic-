# HBI — Pasta do servidor (passo a passo para a equipe e o TI)

## Para o TI (uma vez)
1. Crie uma pasta compartilhada no servidor, por exemplo
   `\\servidor\Licitacoes\HBI`.
2. Dê permissão de **leitura e gravação** para os usuários que usam o HBI.
   Cada colaborador cria e usa só a subpasta com o próprio nome; para que
   todos vejam o trabalho de todos, basta todos terem leitura na pasta
   inteira.
3. Não é preciso instalar nada no servidor.

## Para cada colaborador (uma vez por computador)
1. Abra o HBI e clique na **engrenagem** (Configurações), no topo, ao lado do seu nome.
2. Na seção "Pasta do servidor", cole o caminho, de preferência o de rede
   (ex.: `\\servidor\Licitacoes\HBI`). Unidade mapeada (ex.: `Z:\HBI`)
   também funciona, mas às vezes não aparece para o programa.
3. Confira o seu nome (vira o nome da sua pasta) e clique em **Testar e
   salvar**. Se aparecer erro, o caminho está errado, a rede não está
   conectada ou falta permissão.

## No dia a dia
- Cada análise fica no seu computador (histórico) e numa pasta no servidor:
  `\\servidor\Licitacoes\HBI\<Seu nome>\2026-11\2026-11-25 09h15 - <edital>\`
- `\\servidor\Licitacoes\HBI\<Seu nome>\indice.csv` lista todas as suas
  análises (abre no Excel).
- Se o servidor estiver fora do ar, a análise fica no computador; depois,
  abra-a pelo histórico e clique em **Copiar de novo para o servidor**.
- Para desligar a cópia, apague o caminho na tela e salve.
