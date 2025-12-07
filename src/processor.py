import pandas as pd
import ast
from typing import List, Dict, Any

class DataProcessor:
    """
    Classe responsável pelo carregamento, limpeza e engenharia de atributos dos dados de filmes.
    """

    def __init__(self, movies_path: str, credits_path: str):
        """
        Inicializa o processador de dados.

        Args:
            movies_path (str): Caminho para o arquivo CSV de filmes.
            credits_path (str): Caminho para o arquivo CSV de créditos.
        """
        self.movies_path = movies_path
        self.credits_path = credits_path
        self.df = None

    def load_data(self) -> pd.DataFrame:
        """
        Carrega e funde os datasets de filmes e créditos.

        Returns:
            pd.DataFrame: DataFrame fundido e pronto para processamento inicial.
        """
        movies = pd.read_csv(self.movies_path)
        credits = pd.read_csv(self.credits_path)
        
        # Merge baseado no ID e título (o dataset do Kaggle usa 'id' em movies e 'movie_id' em credits)
        # Vamos renomear para facilitar ou usar left_on/right_on
        credits.rename(columns={'movie_id': 'id'}, inplace=True)
        
        self.df = movies.merge(credits, on='id')
        return self.df

    def prepare_data(self) -> pd.DataFrame:
        """
        Executa o pipeline completo de preparação de dados:
        1. Seleção de colunas relevantes.
        2. Tratamento de valores nulos.
        3. Extração de informações de colunas JSON (genres, keywords, cast, crew).
        4. Criação da 'soup' (texto concatenado para vetorização).

        Returns:
            pd.DataFrame: DataFrame processado contendo a coluna 'soup'.
        """
        if self.df is None:
            self.load_data()

        # Selecionar colunas de interesse
        # id, title_x (vamos renomear para title), overview, genres, keywords, cast, crew
        self.df = self.df[['id', 'title_x', 'overview', 'genres', 'keywords', 'cast', 'crew']]
        self.df.rename(columns={'title_x': 'title'}, inplace=True)
        
        # Remover filmes sem overview (essencial para content-based)
        self.df.dropna(subset=['overview'], inplace=True)

        # Aplicar transformações nas colunas JSON
        self.df['genres'] = self.df['genres'].apply(self._convert)
        self.df['keywords'] = self.df['keywords'].apply(self._convert)
        self.df['cast'] = self.df['cast'].apply(self._convert_cast)
        self.df['crew'] = self.df['crew'].apply(self._fetch_director)
        
        # Converter overview de string para lista para facilitar concatenação
        self.df['overview'] = self.df['overview'].apply(lambda x: x.split())

        # Limpeza de texto (remover espaços para criar tokens únicos, ex: 'Science Fiction' -> 'ScienceFiction')
        self._clean_features()

        # Preparar colunas individuais para o modelo (converter listas para strings)
        self.df['overview_str'] = self.df['overview'].apply(lambda x: " ".join(x))
        self.df['genres_str'] = self.df['genres'].apply(lambda x: " ".join(x))
        self.df['keywords_str'] = self.df['keywords'].apply(lambda x: " ".join(x))
        self.df['cast_str'] = self.df['cast'].apply(lambda x: " ".join(x))
        self.df['crew_str'] = self.df['crew'].apply(lambda x: " ".join(x))
        
        # Retornar todas as colunas necessárias para os vetores individuais
        return self.df[['id', 'title', 'overview_str', 'genres_str', 'keywords_str', 'cast_str', 'crew_str']]

    def _convert(self, obj: str) -> List[str]:
        """Converte string de lista de dicionários para lista de nomes."""
        L = []
        try:
            for i in ast.literal_eval(obj):
                L.append(i['name'])
        except (ValueError, SyntaxError):
            return []
        return L

    def _convert_cast(self, obj: str) -> List[str]:
        """Pega os top 3 atores."""
        L = []
        counter = 0
        try:
            for i in ast.literal_eval(obj):
                if counter != 3:
                    L.append(i['name'])
                    counter += 1
                else:
                    break
        except (ValueError, SyntaxError):
            return []
        return L

    def _fetch_director(self, obj: str) -> List[str]:
        """Extrai o nome do diretor."""
        L = []
        try:
            for i in ast.literal_eval(obj):
                if i['job'] == 'Director':
                    L.append(i['name'])
                    break
        except (ValueError, SyntaxError):
            return []
        return L

    def _clean_features(self):
        """Remove espaços dos nomes para criar identificadores únicos."""
        features = ['cast', 'crew', 'genres', 'keywords']
        for feature in features:
            self.df[feature] = self.df[feature].apply(lambda x: [str.lower(i.replace(" ", "")) for i in x])


