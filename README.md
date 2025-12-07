# 🎬 Sistema de Recomendação de Filmes (Content-Based)

Este repositório contém uma aplicação **End-to-End** de um Sistema de Recomendação de Filmes baseado em **Filtragem por Conteúdo (Content-Based Filtering)**. O sistema sugere filmes similares ao que o usuário escolheu, analisando características como sinopse, elenco, equipe técnica e gêneros.

A aplicação foi construída utilizando **Python**, **Scikit-Learn** para o modelo de Machine Learning e **Streamlit** para a interface web interativa.

---

## 🚀 Tecnologias e Bibliotecas

O projeto utiliza a seguinte stack tecnológica (Python 3.10+):

*   **[Streamlit](https://streamlit.io/)**: Framework para criação rápida de web apps de dados. Usado para a interface do usuário.
*   **[Pandas](https://pandas.pydata.org/)**: Biblioteca essencial para manipulação e análise de dados (ETL).
*   **[Scikit-Learn](https://scikit-learn.org/)**: Principal biblioteca de Machine Learning. Usada para:
    *   `TfidfVectorizer`: Vetorização de texto.
    *   `linear_kernel`: Cálculo de similaridade de cosseno.
*   **[Requests](https://pypi.org/project/requests/)**: Para requisições HTTP à API do TMDB.
*   **[Python-Dotenv](https://pypi.org/project/python-dotenv/)**: Gerenciamento de variáveis de ambiente (API Keys).

---

## ⚙️ Instalação e Configuração

### Pré-requisitos
*   Python 3.10 ou superior instalado.
*   Uma chave de API (API Key) do **TMDB** (The Movie Database). É gratuita e pode ser obtida [aqui](https://www.themoviedb.org/documentation/api).
*   Arquivos do dataset **TMDB 5000 Movie Dataset** (Kaggle) na pasta `data/`:
    *   `tmdb_5000_credits.csv`
    *   `tmdb_5000_movies.csv`

### Passo a Passo

1.  **Clone o repositório:**
    ```bash
    git clone https://github.com/seu-usuario/seu-repo.git
    cd seu-repo
    ```

2.  **Crie e ative um ambiente virtual:**
    ```bash
    # MacOS/Linux
    python3 -m venv venv
    source venv/bin/activate

    # Windows
    python -m venv venv
    venv\Scripts\activate
    ```

3.  **Instale as dependências:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Configure a API Key:**
    *   Duplique o arquivo `.env.example` e renomeie para `.env`.
    *   Adicione sua chave: `TMDB_API_KEY=sua_chave_aqui`.

---

## ▶️ Como Executar

Com o ambiente configurado, execute a aplicação Streamlit:

```bash
streamlit run app.py
```

O navegador abrirá automaticamente no endereço local (geralmente `http://localhost:8501`). Selecione um filme no menu suspenso e clique em **"Recomendar"** para ver os resultados.

---

## 🏗 Arquitetura do Projeto

O código foi estruturado seguindo princípios de **Orientação a Objetos (OOP)** para garantir modularidade, legibilidade e fácil manutenção.

### Estrutura de Pastas
```
.
├── app.py                 # Ponto de entrada da aplicação (Frontend)
├── src/
│   ├── client.py          # Cliente de API (TMDB)
│   ├── processor.py       # Lógica de ETL e Limpeza de Dados
│   └── model.py           # Modelo de Machine Learning
├── data/                  # Arquivos CSV do dataset
├── .env                   # Variáveis de ambiente (ignorado no git)
└── requirements.txt       # Dependências do projeto
```

### Documentação das Classes e Funções

#### 1. `DataProcessor` (`src/processor.py`)
Responsável por carregar o dataset bruto e transformá-lo em um formato consumível pelo modelo.

*   `__init__(movies_path, credits_path)`: Inicializa com os caminhos dos arquivos CSV.
*   `load_data()`: Lê os arquivos CSV e faz o merge (junção) entre *Movies* e *Credits* usando o ID do filme.
*   `prepare_data()`: Pipeline principal de limpeza.
    *   Trata colunas JSON (`genres`, `keywords`, `cast`, `crew`) transformando-as em listas de strings.
    *   Limpa os textos (remove espaços, lower casing) para evitar duplicidade vetorial.
    *   **Prepara colunas individuais**: Converte as listas limpas em strings separadas (`overview_str`, `genres_str`, etc.) para serem vetorizadas individualmente.

#### 2. `RecommenderModel` (`src/model.py`)
Encapsula a lógica de recomendação com uma abordagem híbrida ponderada.

*   `__init__()`: Inicializa múltiplos vetorizadores:
    *   `TfidfVectorizer` para o *Overview* (texto livre).
    *   `CountVectorizer` para *Genres*, *Keywords*, *Cast* e *Crew* (tags categóricas).
*   `fit(data)`:
    *   Calcula matrizes de **Similaridade de Cosseno independentes** para cada atributo.
    *   **Combinação Ponderada**: Une as matrizes usando pesos definidos:
        *   **Gêneros**: 50% (Peso 0.5)
        *   **Sinopse (Overview)**: 30% (Peso 0.3)
        *   **Keywords**: 10% (Peso 0.1)
        *   **Elenco e Diretor**: 5% cada.
*   `predict(title, top_k=5)`:
    *   Utiliza a matriz de similaridade final ponderada.
    *   Aplica filtros para remover o próprio filme e sequências diretas (similaridade > 95%).
    *   Retorna os top `k` filmes mais relevantes.

#### 3. `TMDBClient` (`src/client.py`)
Classe utilitária para buscar recursos visuais em tempo real, evitando armazenar imagens localmente.

*   `get_poster_url(movie_id)`:
    *   Recebe o ID do filme.
    *   Faz uma requisição GET ao endpoint `/movie/{id}` do TMDB.
    *   Retorna a URL completa da imagem (w500) ou `None` em caso de erro.

---

## 🧠 O Modelo Matemático Explicado

Para determinar se um filme A é similar a um filme B, evoluímos de uma abordagem de "Sopa de Palavras" para um **Modelo Multi-Feature Ponderado**.

### 1. Vetorização Específica
Diferentes tipos de dados exigem diferentes abordagens:
*   **TF-IDF** (para *Overview*): Ideal para textos longos, pois diminui o peso de palavras comuns e destaca termos raros e significativos na sinopse.
*   **CountVectorizer** (para *Tags*): Ideal para dados categóricos como *Gêneros* ou *Atores*, onde a simples presença do termo é o que importa (frequência binária).

### 2. Similaridade Ponderada
Em vez de misturar tudo, calculamos a similaridade de cada aspecto separadamente e depois combinamos com pesos estratégicos:

```python
final_score = (score_genres * 0.50) + 
              (score_overview * 0.30) + 
              (score_keywords * 0.10) + 
              (score_crew * 0.05) + 
              (score_cast * 0.05)
```

Isso garante que filmes do mesmo **Gênero** (peso 50%) tenham prioridade na recomendação, seguidos por aqueles com **Histórias** (30%) parecidas.

---

## 🤝 Contribuição

Contribuições são bem-vindas! Como este é um projeto pessoal de portfólio:
1.  O uso e estudo do código são livres (Licença MIT).
2.  **Qualquer alteração ou melhoria deve ser submetida via Pull Request (PR)**.
3.  Todas as PRs serão analisadas e necessitam de aprovação antes do merge.

## 📄 Licença

Este projeto é distribuído sob a [Licença MIT](LICENSE).

Você pode usar, copiar, modificar e distribuir este software, desde que mantenha a atribuição ao autor original (**Daniel Leite**) e inclua o arquivo de licença original.

---

## 👤 Autor

Desenvolvido por **Daniel Leite** como parte de portfólio em Data Science e Machine Learning.
