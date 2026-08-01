# Plano de implementação — Sistema de Recomendação V2

## Resumo

Migrar a aplicação V1 para uma arquitetura com treinamento offline, artefatos versionados, índice FAISS, API FastAPI e frontend Streamlit desacoplado. A entrega será dividida em fases verificáveis, mantendo a integração com o TMDB no backend e usando cache local em memória.

## Implementação

### 1. Pipeline offline e artefatos

- Refatorar o processamento para produzir metadados em Parquet, preservando `id`, título, gêneros, ano, nota, sinopse, palavras-chave, elenco e direção.
- Validar arquivos, colunas obrigatórias, IDs duplicados, JSON inválido e valores ausentes com erros explícitos.
- Criar `scripts/train_model.py` como único ponto de treinamento.
- Manter a ponderação atual: gêneros 50%, sinopse 30%, palavras-chave 10%, elenco 5% e direção 5%.
- Normalizar cada grupo de atributos, aplicar `TruncatedSVD` determinístico (`random_state=42`) e concatenar os blocos multiplicados pela raiz de seus pesos:
  - Sinopse: até 256 dimensões.
  - Palavras-chave: até 128.
  - Elenco: até 64.
  - Direção: até 32.
  - Gêneros: representação integral, limitada às dimensões disponíveis.
- Converter o vetor final para `float32`, normalizá-lo e gerar um `faiss.IndexFlatIP`.
- Salvar atomicamente:
  - catálogo processado em Parquet;
  - índice FAISS;
  - pipeline de vetorização/redução;
  - manifesto JSON com versão, pesos, dimensões, quantidade de filmes, data e checksums.
- A aplicação online nunca fará `fit`; ela apenas carregará e validará esses artefatos.

### 2. Inferência e API FastAPI

- Refatorar o recomendador para carregar os artefatos uma vez durante a inicialização da API.
- Consultar recomendações por `movie_id`, eliminando ambiguidades causadas por títulos duplicados.
- Remover o próprio filme e preservar inicialmente a regra legada de descartar similaridade superior a `0.95`.
- Para filtros restritivos, buscar inicialmente até `max(top_k × 10, 50)` candidatos e dobrar progressivamente até preencher o resultado ou esgotar o índice.
- Criar os contratos públicos:
  - `GET /health`: estado da API, carregamento do modelo e versão dos artefatos.
  - `GET /movies?q=&limit=`: busca de catálogo por título; sem consulta, retorna os mais populares. `limit` padrão 20 e máximo 50.
  - `GET /recommend?movie_id=&top_k=&year_min=&year_max=&genre=&min_rating=`: recomendações ordenadas, com filtros inclusivos; `top_k` padrão 5 e máximo 50.
  - `GET /movies/{movie_id}/poster`: resolve o pôster no TMDB e redireciona para a imagem ou para um placeholder.
- As recomendações retornarão ID, título, score, ano, nota, gêneros e URL do endpoint de pôster.
- Usar respostas 404 para filme inexistente ou artefatos indisponíveis e 422 para parâmetros inválidos.

### 3. Cache e frontend

- Implementar cache TTL/LRU local e protegido para acesso concorrente:
  - recomendações: 15 minutos, até 1.024 combinações de consulta;
  - URLs de pôster: 24 horas, até 10.000 filmes;
  - falhas do TMDB: cache negativo de 5 minutos.
- Manter a chave do TMDB exclusivamente no backend. O endpoint de recomendação não aguardará chamadas externas.
- Transformar o Streamlit em cliente HTTP configurado por `API_BASE_URL`, sem importar processador, modelo ou cliente TMDB.
- Adicionar busca de filme por título, filtros de ano, gênero e nota, grade de cinco recomendações e paginação local.
- Exibir estados claros para API indisponível, consulta sem resultados, pôster ausente e timeout.
- Usar timeouts explícitos em todas as chamadas HTTP e não expor credenciais no frontend.

### 4. Infraestrutura e qualidade

- Fixar Python 3.11 nos containers, mantendo compatibilidade declarada com Python 3.10+.
- Atualizar dependências de produção e criar dependências separadas de desenvolvimento para pytest, Black e Flake8.
- Criar um único `Dockerfile` multi-stage com alvos para treinamento, API e frontend.
- Criar `docker-compose.yml` com serviços `trainer`, `api` e `frontend`, volume compartilhado de artefatos, healthchecks e ordem de inicialização.
- Configurar GitHub Actions para executar Black em modo check, Flake8 e pytest em cada push e pull request.
- Corrigir `.env.exemple` para `.env.example`.
- Ignorar credenciais, artefatos gerados, caches e arquivos de sistema sem remover os CSVs-fonte necessários ao treinamento.

### 5. Atualização do README.md

Atualizar o `README.md` para representar integralmente a V2, removendo instruções e diagramas que descrevam o treinamento dentro do Streamlit.

O documento atualizado deverá conter:

- Visão geral da V2 e diferenças principais em relação à V1.
- Arquitetura e fluxo completo:
  - CSVs como fontes brutas;
  - treinamento offline;
  - geração de Parquet e índice FAISS;
  - FastAPI para inferência;
  - Streamlit como cliente HTTP;
  - integração do backend com o TMDB.
- Diagrama Mermaid mostrando o fluxo entre treinamento, artefatos, API, frontend e TMDB.
- Estrutura atualizada de diretórios e responsabilidade dos principais módulos.
- Pré-requisitos, incluindo Python, Docker e chave do TMDB.
- Instruções para:
  - configurar `.env`;
  - instalar dependências;
  - treinar o modelo;
  - executar API e frontend localmente;
  - iniciar todo o ambiente com Docker Compose;
  - rodar testes, lint e formatação.
- Documentação das variáveis `TMDB_API_KEY`, `API_BASE_URL` e caminhos dos artefatos.
- Exemplos de chamadas e respostas dos endpoints `/health`, `/movies` e `/recommend`.
- Explicação dos filtros de ano, gênero e nota.
- Descrição dos artefatos gerados e orientação para regenerá-los após mudanças nos dados ou no pipeline.
- Explicação resumida da ponderação das características, redução dimensional e uso do FAISS.
- Metas de desempenho e procedimento para executar o benchmark de 100.000 filmes.
- Seção de resolução de problemas para:
  - artefatos ausentes ou incompatíveis;
  - API indisponível;
  - chave do TMDB ausente;
  - pôster não encontrado;
  - portas ocupadas no Docker;
  - necessidade de retreinamento.
- Seção de testes e CI/CD.
- Limitações conhecidas da V2, incluindo cache apenas local e dependência do dataset TMDB 5000.
- Roadmap futuro com Redis opcional, atualização automatizada dos dados e avaliação de índices IVF/HNSW.
- Preservação das seções de contribuição, licença e autoria existentes.
- Revisão final de todos os comandos para garantir que funcionem tanto no ambiente local quanto nos containers.

## Testes e critérios de aceite

- Testes unitários do processador para parsing, nulos, tipos, duplicidades e preservação de ano, nota e gênero.
- Testes do treinamento para pesos, dimensões, normalização, determinismo e consistência entre índice, catálogo e manifesto.
- Testes do recomendador para exclusão do próprio filme, ordenação, títulos duplicados, filtros combinados, poucos candidatos e limites de `top_k`.
- Testes da API para sucesso, 404, 422, healthcheck, artefatos corrompidos e falha do TMDB.
- Testes do cache para acerto, expiração, chave composta e cache negativo.
- Testes do frontend com respostas HTTP simuladas, sem carregar CSV, Scikit-Learn ou FAISS.
- Smoke test do Compose confirmando treinamento, inicialização saudável, busca e recomendação ponta a ponta.
- Verificação automatizada ou manual dos comandos e exemplos apresentados no `README.md`.
- Critérios não funcionais:
  - `/recommend` aquecido com latência P95 inferior a 500 ms, sem incluir download externo de imagens;
  - índice sintético de 100.000 filmes carregado com sucesso;
  - índice vetorial próximo de 200 MB e processo completo abaixo de 1 GB de RAM nessa simulação;
  - benchmark de escala documentado, mas não usado como bloqueio da CI por depender do hardware.

## Sequência de entrega

1. Processamento Parquet, treinamento e validação dos artefatos.
2. Carregador de inferência, FAISS, filtros e testes do modelo.
3. FastAPI, contratos, cache e integração TMDB.
4. Streamlit desacoplado e paginação.
5. Containers, CI e testes ponta a ponta.
6. Atualização completa do `README.md` e validação de seus comandos.

Cada fase deverá terminar funcional e com seus testes passando. O `README.md` será concluído depois que os contratos e comandos definitivos estiverem validados, evitando documentação divergente da implementação.

## Premissas adotadas

- Cache em memória é suficiente para a V2 inicial; Redis fica fora do escopo.
- O backend é o único responsável pelo TMDB.
- O catálogo inicial continua sendo o TMDB 5000, mas o formato online passa a ser Parquet.
- Não será introduzido banco SQL.
- `IndexFlatIP` será a implementação inicial; índices IVF/HNSW só serão considerados futuramente se os benchmarks demonstrarem necessidade.
- Os arquivos `PRD.md` e `AGENT.md` serão preservados.
