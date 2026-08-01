# 📄 Product Requirements Document (PRD)
## Sistema de Recomendação de Filmes - V2 (Otimização e Escalabilidade)

### 1. Visão Geral do Produto
O projeto atual é um Sistema de Recomendação de Filmes baseado em Filtragem por Conteúdo (Content-Based Filtering) construído com Python, Scikit-Learn e Streamlit. Ele recomenda filmes usando similaridade de cosseno sobre múltiplas características (gêneros, sinopse, palavras-chave, elenco e equipe). 

**Objetivo desta versão (V2):** Otimizar a performance do sistema, melhorar a arquitetura para suportar maior volume de dados (escalabilidade), modernizar a interface do usuário e adotar boas práticas de Engenharia de Software e MLOps.

### 2. Problemas da Solução Atual (V1)
* **Performance e Memória:** O cálculo da matriz de similaridade de cosseno está sendo feito em tempo de execução no `Streamlit`, o que consome muita memória ($O(N^2)$) e torna o carregamento lento se o dataset crescer.
* **Dados Estáticos e Antigos:** O uso de arquivos CSV grandes (`TMDB 5000`) é ineficiente para leitura. Além disso, o dataset é limitado e desatualizado.
* **Acoplamento:** A lógica do modelo, processamento de dados e interface (Frontend) estão muito próximos. Não há uma API clara que possa ser consumida por outros clientes (ex: mobile).
* **Falta de Testes e Deploy Automático:** O projeto carece de testes automatizados e containerização.

### 3. Escopo de Melhorias e Otimizações (V2)

#### 3.1. Otimização do Modelo de Machine Learning
* **Pré-computação e Indexação Eficiente:** 
  * Substituir o cálculo $N \times N$ de similaridade em memória por uma biblioteca de busca aproximada de vizinhos mais próximos (Approximate Nearest Neighbors - ANN), como **FAISS** (do Facebook) ou **Annoy** (do Spotify). Isso reduzirá a latência de recomendação de segundos para milissegundos.
* **Exportação do Modelo / Embeddings:**
  * O pipeline de NLP (TF-IDF/CountVectorizer) deve ser treinado offline (em um script ou notebook separado).
  * Os embeddings gerados devem ser salvos em disco (ex: `.parquet` ou formato nativo do FAISS) para serem apenas carregados na aplicação principal.

#### 3.2. Engenharia de Dados e Backend
* **Formato de Arquivos:** Substituir `.csv` por formatos coluna res otimizados como `.parquet`, reduzindo o tempo de I/O de disco drásticamente.
* **Criação de uma API REST (FastAPI):**
  * Extrair a lógica do modelo para um microserviço robusto usando **FastAPI**.
  * A API terá endpoints como `/recommend?movie_id=123&top_k=5`.
* **Caching Avançado:**
  * Implementar cache (ex: Redis ou cache local em memória estendida) para requisições de pôsteres ao TMDB e para as recomendações mais frequentes.

#### 3.3. Interface de Usuário (Frontend)
* O **Streamlit** passará a atuar apenas como cliente da API FastAPI, tornando a interface mais leve.
* **Novas Features na UI:**
  * Filtros adicionais na tela: Filtrar recomendações por Ano de Lançamento, Gênero específico ou Nota do Usuário (Rating).
  * Paginação ou exibição em formato de "Carrossel" para as recomendações.

##### 3.3.1. Descrição Visual e Comportamento dos Controles

* A tela deve manter o título e a descrição da aplicação no topo, seguidos pela busca textual e pela caixa de seleção do filme de referência.
* Os filtros devem ficar agrupados em uma seção expansível, distribuídos em três colunas quando houver espaço horizontal:
  * **Período:** campos para ano inicial e ano final, usando `0` para desativar cada limite.
  * **Gênero e nota:** uma caixa de seleção de gênero e um controle de nota mínima.
  * **Quantidade:** um campo numérico para definir quantas recomendações serão solicitadas.
* O filtro de gênero não deve aceitar texto livre. Ele deve apresentar:
  * a opção inicial **"Todos os gêneros"**, que desativa o filtro;
  * todos os gêneros existentes no catálogo processado, obtidos pela API e ordenados alfabeticamente.
* A API deve disponibilizar `GET /genres`, retornando a lista de gêneros do artefato de catálogo carregado. O Streamlit não deve ler o Parquet diretamente para montar esse controle.
* O campo **"Quantidade de recomendações"** deve:
  * aceitar somente números inteiros;
  * ter valor mínimo `1`, máximo `10` e valor inicial `5`;
  * enviar o valor escolhido como `top_k` para a API.
* O botão **"Recomendar"** deve permanecer destacado e ocupar a largura disponível.
* Os resultados devem ser exibidos em cards com pôster, título, ano, nota, similaridade e gêneros. Devem aparecer até cinco cards por linha, usando paginação local quando forem solicitadas mais de cinco recomendações.
* Se a API não puder fornecer a lista de gêneros, a interface deve apresentar a mesma mensagem de indisponibilidade usada para falhas na consulta do catálogo, sem acessar artefatos locais como fallback.

#### 3.4. DevOps e MLOps
* **Dockerização:** Criar um `Dockerfile` e um `docker-compose.yml` para subir a aplicação de forma reprodutível (API + Frontend).
* **Testes Automatizados:** Adicionar a biblioteca `pytest` e criar testes unitários para o processador de dados (`src/processor.py`) e para a API.
* **CI/CD:** Configurar GitHub Actions para rodar o linter (flake8/black) e testes automatizados em cada PR.

### 4. Requisitos Não Funcionais
* **Tempo de Resposta:** A recomendação deve aparecer em menos de 500ms para o usuário.
* **Escalabilidade:** O novo modelo com FAISS deve ser capaz de suportar um dataset de até 100.000 filmes sem gargalos de RAM no servidor de produção.

### 5. Fases de Implementação (Roadmap)
* **Fase 1:** Refatoração de Dados (Migração para Parquet e separação do script de treinamento offline).
* **Fase 2:** Substituição do cálculo de matrizes por FAISS.
* **Fase 3:** Criação do Backend com FastAPI e refatoração do Streamlit para consumir a API.
* **Fase 4:** Dockerização, Testes (Pytest) e Actions.
