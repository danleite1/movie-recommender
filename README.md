# 🎬 Sistema de Recomendação de Filmes V2

Sistema de recomendação baseado em conteúdo que combina gêneros, sinopse, palavras-chave,
elenco e direção. A V2 separa o treinamento da aplicação web: os vetores são produzidos
offline, persistidos em um índice FAISS e servidos por uma API FastAPI consumida pelo
Streamlit.

## O que mudou na V2

| V1 | V2 |
| --- | --- |
| CSV e treinamento durante a inicialização do Streamlit | ETL e treinamento offline |
| Matriz de similaridade `N x N` | Vetores densos reduzidos e `faiss.IndexFlatIP` |
| Interface importava o modelo | Interface consome uma API HTTP |
| Títulos usados como identificadores | IDs do TMDB, inclusive para títulos duplicados |
| Sem testes, containers ou CI | Pytest, Docker Compose, Black, Flake8 e GitHub Actions |

## Arquitetura

```mermaid
flowchart LR
    CSV["CSVs TMDB 5000"] --> TRAIN["Treinamento offline"]
    TRAIN --> PARQUET["Catálogo Parquet"]
    TRAIN --> FAISS["Índice FAISS"]
    TRAIN --> PIPE["Pipeline e manifesto"]
    PARQUET --> API["FastAPI"]
    FAISS --> API
    PIPE --> API
    UI["Streamlit"] -->|HTTP| API
    API -->|Pôsteres com cache| TMDB["API TMDB"]
```

O frontend e a API nunca treinam vetorizadores. O arquivo `manifest.json` é gravado por
último e funciona como marcador de um conjunto completo de artefatos; a API confere seus
checksums antes de aceitar requisições.

## Estrutura principal

```text
.
├── app.py                       # frontend Streamlit
├── scripts/
│   ├── train_model.py           # ETL e treinamento offline
│   └── benchmark_faiss.py       # benchmark manual de 100 mil vetores
├── src/
│   ├── api/main.py             # endpoints FastAPI
│   ├── processor.py            # leitura, validação e preparação
│   ├── training.py             # vetores, SVD, FAISS e persistência
│   ├── model.py                # inferência somente leitura
│   ├── service.py              # cache de recomendações
│   ├── client.py               # integração TMDB no backend
│   └── frontend_client.py      # cliente HTTP do Streamlit
├── tests/                       # testes automatizados
├── Dockerfile                   # alvos trainer, api e frontend
├── docker-compose.yml
└── PLAN.md                     # plano aprovado da migração
```

## Pré-requisitos

- Python 3.10 ou superior; os containers usam Python 3.11.
- Os dois CSVs do TMDB 5000 presentes em `data/`.
- Uma chave do TMDB para pôsteres. Sem ela, a recomendação funciona e usa placeholders.
- Docker com Compose, caso prefira a execução containerizada.

## Instalação local

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
```

Edite `.env` conforme necessário:

| Variável | Padrão | Uso |
| --- | --- | --- |
| `TMDB_API_KEY` | vazio | Credencial usada apenas pela API para consultar pôsteres |
| `API_BASE_URL` | `http://localhost:8000` | Endereço que o Streamlit consulta |
| `ARTIFACT_DIR` | `artifacts` | Diretório lido pela API |
| `MOVIES_PATH` | `data/tmdb_5000_movies.csv` | Referência da fonte bruta |
| `CREDITS_PATH` | `data/tmdb_5000_credits.csv` | Referência da fonte bruta |

Os argumentos do comando de treinamento têm precedência para os caminhos de entrada e
saída.

## Treinamento offline

```bash
python -m scripts.train_model \
  --movies data/tmdb_5000_movies.csv \
  --credits data/tmdb_5000_credits.csv \
  --output artifacts
```

Esse comando gera:

- `movies.parquet`: catálogo e metadados usados por busca e filtros;
- `index.faiss`: vetores normalizados no `IndexFlatIP`;
- `pipeline.joblib`: vetorizadores, redutores e configuração reproduzível;
- `manifest.json`: versão, pesos, dimensões, contagem e checksums.

Execute novamente sempre que os CSVs, pesos, limpeza de dados ou transformações forem
alterados. A escrita usa arquivos temporários e publica o manifesto por último.

## Executar localmente

Em um terminal, inicie a API:

```bash
uvicorn src.api.main:app --host 0.0.0.0 --port 8000
```

Em outro, inicie o frontend:

```bash
streamlit run app.py --server.port 8501
```

A documentação interativa da API fica em `http://localhost:8000/docs` e o frontend em
`http://localhost:8501`.

## Executar com Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

O serviço `trainer` gera os artefatos em um volume. A API inicia depois da conclusão do
treinamento, e o frontend aguarda o healthcheck da API. Para regenerar tudo:

```bash
docker compose run --rm trainer
docker compose up --build api frontend
```

## API

### Saúde

```bash
curl http://localhost:8000/health
```

```json
{
  "status": "healthy",
  "model_loaded": true,
  "model_version": "2.0.0",
  "detail": null
}
```

### Busca de filmes

```bash
curl "http://localhost:8000/movies?q=Avatar&limit=5"
```

Sem `q`, os filmes são ordenados por popularidade. O limite aceito é de 1 a 50.

```json
[
  {
    "id": 19995,
    "title": "Avatar",
    "release_year": 2009,
    "rating": 7.2,
    "genres": ["Action", "Adventure", "Fantasy", "Science Fiction"]
  }
]
```

### Gêneros disponíveis

```bash
curl http://localhost:8000/genres
```

O endpoint retorna, em ordem alfabética, os gêneros presentes no catálogo processado. A
caixa de seleção do Streamlit usa essa lista e adiciona a opção `Todos os gêneros`.

### Recomendações

```bash
curl "http://localhost:8000/recommend?movie_id=19995&top_k=5&year_min=2000&genre=Action&min_rating=6"
```

Filtros opcionais:

- `year_min` e `year_max`: limites inclusivos do ano de lançamento;
- `genre`: correspondência exata sem diferenciar maiúsculas e minúsculas;
- `min_rating`: nota mínima entre 0 e 10;
- `top_k`: entre 1 e 50 na API, com padrão 5. A interface limita a seleção entre 1 e 10.

```json
[
  {
    "id": 68721,
    "title": "Iron Man 3",
    "release_year": 2013,
    "rating": 6.8,
    "genres": ["Action", "Adventure", "Science Fiction"],
    "score": 0.73,
    "poster_url": "http://localhost:8000/movies/68721/poster"
  }
]
```

IDs inexistentes retornam 404. Parâmetros fora dos intervalos ou anos invertidos retornam
422. Se os artefatos estiverem ausentes ou corrompidos, as rotas do modelo retornam 503 e o
healthcheck informa o motivo.

## Modelo e escalabilidade

Cada grupo é normalizado separadamente. Sinopse usa TF-IDF; os demais grupos usam contagem
de tokens. `TruncatedSVD` limita sinopse a 256 dimensões, palavras-chave a 128, elenco a 64 e
direção a 32; os 20 gêneros permanecem integrais. Os blocos são multiplicados pela raiz de
seus pesos antes da concatenação:

- gêneros: 50%;
- sinopse: 30%;
- palavras-chave: 10%;
- elenco: 5%;
- direção: 5%.

O resultado atual tem 500 dimensões `float32`. Para 100 mil filmes, o armazenamento vetorial
do índice fica próximo de 200 MB, sem criar uma matriz quadrática de similaridade.

Execute o benchmark manual, que não bloqueia a CI porque o resultado depende do hardware:

```bash
python -m scripts.benchmark_faiss --movies 100000 --dimensions 500 --queries 100
```

A meta para uma consulta aquecida é P95 inferior a 500 ms, sem contabilizar download de
imagens. Os pôsteres usam endpoint independente para não afetar a recomendação.

## Cache

- recomendações idênticas: 15 minutos, até 1.024 chaves;
- URLs de pôster: 24 horas, até 10.000 IDs;
- falhas e pôsteres ausentes: 5 minutos.

O cache é local a cada processo e protegido para acesso concorrente. Ele não é compartilhado
entre réplicas.

## Testes e qualidade

```bash
pytest --cov=src --cov-report=term-missing
black --check .
flake8 .
```

Para aplicar a formatação:

```bash
black .
```

O workflow em `.github/workflows/ci.yml` executa Black, Flake8, testes e cobertura em pushes
e pull requests usando Python 3.11.

## Resolução de problemas

### Artefatos ausentes ou incompatíveis

Confira `ARTIFACT_DIR` e execute novamente `python -m scripts.train_model`. Não edite os
artefatos manualmente: qualquer alteração invalida o checksum.

### API indisponível no Streamlit

Abra `/health`, confirme `API_BASE_URL` e verifique se a porta 8000 está livre. Em Docker, o
frontend deve usar `http://api:8000`, não `localhost`.

### Pôsteres não aparecem

Confira `TMDB_API_KEY`. Uma chave ausente, timeout, falha externa ou filme sem imagem produz
um placeholder sem impedir a recomendação.

### Porta ocupada

Altere o lado esquerdo do mapeamento em `docker-compose.yml`, por exemplo `8001:8000` ou
`8502:8501`, e ajuste `API_BASE_URL` quando aplicável.

### Dados ou resultados ficaram antigos

Regere os artefatos depois de trocar CSVs ou pipeline. Em Docker, execute o trainer novamente
antes de reiniciar API e frontend.

## Limitações e roadmap

- A fonte inicial ainda é o dataset estático TMDB 5000.
- O cache local não é compartilhado entre instâncias.
- O `IndexFlatIP` faz busca exata; IVF ou HNSW serão avaliados se benchmarks futuros exigirem.
- Atualização automatizada do catálogo, Redis opcional e monitoramento de qualidade do modelo
  são evoluções previstas.

## Contribuição

Contribuições são bem-vindas. Este é um projeto pessoal de portfólio; alterações devem ser
enviadas por pull request, com descrição clara e aprovação antes do merge. Consulte também
`CONTRIBUTING.md`.

## Licença

Distribuído sob a licença MIT. Consulte `LICENSE`. A atribuição original deve ser mantida.

## Autor

Desenvolvido por **Daniel Leite** como projeto de portfólio em Data Science e Machine
Learning.
