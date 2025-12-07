import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer, CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from typing import List, Tuple, Any

class RecommenderModel:
    """
    Modelo de recomendação baseado em conteúdo com pesos percentuais para cada atributo.
    """

    # Definição dos Pesos
    WEIGHTS = {
        'keywords': 0.10,
        'genres': 0.50,
        'overview': 0.30,
        'crew': 0.05,
        'cast': 0.05
    }

    def __init__(self):
        """
        Inicializa os vetorizadores para cada feature.
        """
        # Overview é texto livre, Tfidf funciona melhor
        self.tfidf_overview = TfidfVectorizer(stop_words='english')
        
        # Tags (genres, keywords, cast, crew) funcionam bem com CountVectorizer
        self.count_genres = CountVectorizer(stop_words='english')
        self.count_keywords = CountVectorizer(stop_words='english')
        self.count_cast = CountVectorizer(stop_words='english')
        self.count_crew = CountVectorizer(stop_words='english')
        
        # Matriz de similaridade combinada
        self.final_sim_matrix = None
        self.df = None
        self.indices = None

    def fit(self, data: pd.DataFrame):
        """
        Treina o modelo calculando 5 matrizes de similaridade e combinando-as.
        """
        self.df = data.reset_index(drop=True)
        print("Treinando modelo multi-feature...")

        # 1. Calcular Matrizes Individuais
        # Keywords
        print("...Processando Keywords")
        tfidf_keywords = self.count_keywords.fit_transform(self.df['keywords_str'])
        sim_keywords = cosine_similarity(tfidf_keywords, tfidf_keywords)

        # Genres
        print("...Processando Genres")
        tfidf_genres = self.count_genres.fit_transform(self.df['genres_str'])
        sim_genres = cosine_similarity(tfidf_genres, tfidf_genres)

        # Overview
        print("...Processando Overview")
        tfidf_overview = self.tfidf_overview.fit_transform(self.df['overview_str'])
        sim_overview = cosine_similarity(tfidf_overview, tfidf_overview)

        # Cast
        print("...Processando Cast")
        tfidf_cast = self.count_cast.fit_transform(self.df['cast_str'])
        sim_cast = cosine_similarity(tfidf_cast, tfidf_cast)

        # Crew
        print("...Processando Crew")
        tfidf_crew = self.count_crew.fit_transform(self.df['crew_str'])
        sim_crew = cosine_similarity(tfidf_crew, tfidf_crew)

        # 2. Calcular Média Ponderada
        print("Calculando similaridade ponderada final...")
        self.final_sim_matrix = (
            sim_keywords * self.WEIGHTS['keywords'] +
            sim_genres   * self.WEIGHTS['genres'] +
            sim_overview * self.WEIGHTS['overview'] +
            sim_crew     * self.WEIGHTS['crew'] +
            sim_cast     * self.WEIGHTS['cast']
        )
        
        # Cria um mapeamento reverso de títulos para índices
        self.indices = pd.Series(self.df.index, index=self.df['title']).drop_duplicates()
        print("Modelo treinado com sucesso.")

    def predict(self, title: str, top_k: int = 5) -> pd.DataFrame:
        """
        Recomenda filmes similares dado um título de filme.
        """
        if self.indices is None or title not in self.indices:
            print(f"Filme '{title}' não encontrado no índice.")
            return pd.DataFrame()

        idx = self.indices[title]

        # Pega as pontuações de similaridade da matriz final
        sim_scores = list(enumerate(self.final_sim_matrix[idx]))

        # Ordena os filmes baseados na pontuação de similaridade
        sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)

        # Filtrar resultados
        # 1. Remover o próprio filme (indice zero, score ~1.0) e filmes com similaridade excessiva (prováveis sequências)
        # 2. Manter apenas os top_k
        filtered_scores = []
        for i, score in sim_scores:
            # Pula o próprio filme
            if i == idx:
                continue
            # Pula filmes "muito iguais" (sequências diretas geralmente tem score > 0.95 com essa config)
            if score > 0.95:
                continue
            
            filtered_scores.append((i, score))
            if len(filtered_scores) == top_k:
                break

        movie_indices = [i[0] for i in filtered_scores]

        return self.df.iloc[movie_indices][['title', 'id']]
