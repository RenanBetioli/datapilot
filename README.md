# DataPilot — beta de investigação offline

![DataPilot: pergunta fechada, plano com SQL revisável, aprovação explícita, dados sintéticos e decomposição em pontos percentuais; IA opcional experimental fora dos cálculos](docs/overview.svg)

**Beta experimental:** análise determinística de dados sintéticos, não um agente de investigação geral. A integração opcional com o Hermes não foi validada ponta a ponta com o provedor real e pode não funcionar. Não use com dados reais nem em produção.

O SQLite é criado em memória a cada consulta; não lê arquivos nem bancos externos. Os dados, planos e cálculos estão em `datapilot.py`. A IA opcional só é acionada por um botão separado, conforme descrito abaixo.

## Executar

Python 3 com SQLite da biblioteca padrão. No diretório do projeto, execute `python3 server.py` e abra `http://127.0.0.1:8765`. Selecione uma pergunta, crie o plano, confira SQL e parâmetros e aprove. Ctrl+C encerra. Porta fixa. Não exponha na rede.

O parser aceita construções fechadas como “Como variou a conversão por segmento no cenário queda?” e “Comparar taxa de conversão por canais no cenário mix?”. Aceita canal/segmento no singular ou plural, acentos opcionais, e as perguntas legadas `Compare mobile`, `Compare desktop`, `Compare segmentos`. Se o cenário não for especificado, é `queda`. Datas, filtros adicionais, receita e perguntas causais são recusados, não ignorados. Não há compreensão geral de linguagem natural.

## Dados e investigação

Dois cenários fixos, cada um com janeiro a junho de 2025, dois segmentos (mobile/desktop) e dois canais (organico/pago), com milhares de visitas por mês. O cenário `queda` altera a taxa de mobile; `mix` mantém as taxas dos segmentos, mas muda sua participação. São números agregados artificiais, não pessoas ou observações reais. Os mesmos registros suportam análise por canal e por segmento; não há filtro cruzado na interface.

A tabela mostra todos os meses. A comparação usa o primeiro e o último, sem inferir tendência ou significância. A taxa é conversões/visitas. Todas as variações exibidas são em pontos percentuais (pp); o total é o total do **universo filtrado** pelo plano, não necessariamente do cenário inteiro.

Para cada grupo i, `w0,w1` são suas frações das visitas totais e `r0,r1` suas taxas no primeiro e último mês. A decomposição simétrica é:

- efeito de taxa = `(r1-r0)*(w1+w0)/2`;
- efeito de composição = `(w1-w0)*(r1+r0)/2`;
- contribuição = soma dos dois efeitos; somando contribuições dos grupos obtém-se exatamente a mudança na taxa global, salvo arredondamento.

É uma decomposição contábil, não prova causal; outras decomposições também são possíveis. Sem visitas em um período/grupo, a comparação se abstém. Hipóteses são explicitamente separadas dos fatos.

A qualidade conta linhas com contagens ausentes, inválidas (negativas ou conversões acima de visitas) e visitas zero no cenário inteiro antes dos filtros de segmento. Ausentes/inválidas são excluídas da consulta; linhas de zero visitas permanecem, mas sua taxa é indefinida. Não valida ausência de combinações inteiras de dimensões/períodos. São mostrados SQL e parâmetros efetivamente executados.

## Segurança e limites

Somente loopback, Host exato, Origin e token aleatório para POST; CSP, sem CORS. Não é autenticação entre usuários locais; processos locais podem obter o token. A aprovação é controle de fluxo, não autorização. O cliente envia ID e booleano, nunca SQL. Identificadores de colunas são selecionados em whitelist e valores de filtro são parametrizados; SQLite passa a `query_only` antes da consulta. O HTML usa `textContent` para dados. Uso local demonstrativo, não produção ou auditoria completa.

O WSGI padrão é de uma só requisição por vez: uma conexão local lenta ou a chamada opcional à IA pode bloquear outras. Não há autenticação ou telemetria. A interface foi inspecionada em Chromium isolado em desktop e celular, com respostas de API simuladas; essa inspeção não verificou os endpoints nem o provedor real.

## IA opcional via Hermes existente

O modo offline não exige Hermes nem pacotes adicionais. Para tentar IA, inicie o servidor com o Python do ambiente Hermes existente e seu código-fonte disponível para importação, por exemplo `PYTHONPATH=/caminho/para/hermes-agent /caminho/para/venv/bin/python server.py`. Esses caminhos são exemplos, não instalações automáticas. Esse ambiente precisa disponibilizar `httpx`, `hermes_cli.auth_codex` e `agent.codex_headers`, além de uma credencial Codex Hermes válida. São interfaces internas, sem garantia de compatibilidade; mudanças, dependências ausentes ou credencial vencida produzem erro explícito. A leitura é `read_only=True` e não renova credenciais. Não altera a configuração do Hermes.

Depois de aprovar e executar o plano, o botão de IA separado autoriza o envio da pergunta suportada e dos dados sintéticos calculados novamente pelo servidor. Nada é enviado durante planejamento ou consulta offline. O corpo também contém instruções fixas; não contém SQL, arquivos, credenciais ou IDs de dados reais. A autenticação necessariamente usa credenciais e pode incluir cabeçalhos de conta para o provedor, mas esses valores não são enviados ao navegador nem registrados pelo DataPilot. Não use dados reais. A opção acessa a internet e depende da elegibilidade e condições da conta Codex existente; não há outro provedor nem fallback.

Somente `openai-codex` e `https://chatgpt.com/backend-api/codex` são aceitos; o modelo é fixo (`gpt-6.1-terra`). Proxy de ambiente e redirecionamentos são desabilitados. O corpo não declara ferramentas e a resposta nunca vira SQL ou comando. Stream limitado a 64 KiB totais, 512 eventos, 16 KiB por evento, 4 KiB de texto; timeout de processo de 25 segundos e leitura de rede de 20 segundos. Resposta incompleta, incompatível ou com falha é descartada, não mostrada parcialmente. O prazo pode interromper o processo sem esgotar o stream; não garante cancelamento imediato do trabalho remoto. Hipóteses são texto não verificado e não alteram fatos ou cálculos. O botão de aprovação é controle de fluxo, não uma barreira contra outros processos locais.

O adaptador usa API interna de credenciais Hermes e fala diretamente com o endpoint Codex para impor os limites durante a leitura. A chamada direta sintética ao provedor comprovada separadamente não testou esta integração; não há captura real do stream, e esta versão foi exercitada apenas com streams e transporte simulados, sem rede. O parser exige que `response.completed.output` contenha texto de mensagem de assistente idêntico aos deltas e rejeita eventos fora de uma lista fechada, conteúdos incompatíveis e eventos após a conclusão. Um provedor legítimo com eventos adicionais, múltiplas partes ou formato diferente pode ser recusado; a compatibilidade real não está comprovada.

Finalização do stream: `response.completed` válido é obrigatório; `[DONE]` é opcional e só pode aparecer uma vez depois dele. O parser continua lendo até EOF para detectar dados posteriores, sujeito aos limites e prazos existentes. Depois da conclusão admite apenas `[DONE]`, linhas vazias e comentários SSE completos; depois de `[DONE]`, apenas linhas vazias e comentários completos. Frames ou linhas residuais truncados e outros campos ou eventos são rejeitados, inclusive em chunks posteriores. São aceitos terminadores de linha LF, CRLF e CR, inclusive divididos entre chunks. Isso descreve o subconjunto implementado e testado com fixtures, não compatibilidade completa com SSE ou com o provedor real.

A IA opcional exige POSIX com `waitid` e `WNOWAIT`: em outras plataformas falha fechada. O processo tem entrada limitada a 64 KiB, stdout limitado durante a leitura a 6000 bytes e stderr descartado; no fim ou no prazo, o grupo de processos recebe SIGKILL. Isso cobre descendentes que permanecem no grupo, não processos que deliberadamente criem outro grupo ou sessão; não é sandbox contra código hostil. A finalização do grupo e a compatibilidade POSIX fora do Linux não foram verificadas em outras plataformas.

## Testes e benchmark

`python3 -m unittest discover -s tests -v`; `node --jitless --max-old-space-size=64 tests/ui.cjs`, `tests/ui-channel.cjs` e `tests/ui-ai.cjs`; `python3 benchmark.py`. Na execução de desenvolvimento os testes rodaram em bubblewrap sem rede, fonte e ferramentas somente leitura, scratch tmpfs limitado e limites de recursos.

O benchmark usa `tests/benchmark_cases.json`, separado das regras, com frases suportadas e fora do escopo rotuladas manualmente. Compara o roteador com baseline conservador que sempre se abstém. Mede apenas seleção correta de template ou abstenção; não mede qualidade analítica. A fixture é pequena e foi usada durante o desenvolvimento para corrigir o plural de canal: **não é holdout independente nem permite generalização**. Execute o script para ver todos os casos e contagens atuais.
