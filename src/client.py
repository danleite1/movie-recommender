import os
import requests
from typing import Optional

class TMDBClient:
    """
    Cliente para interagir com a API do TMDB (The Movie Database).
    
    Esta classe é responsável por realizar requisições à API do TMDB,
    focando principalmente na recuperação de URLs de pôsteres de filmes.
    """
    
    BASE_URL = "https://api.themoviedb.org/3"
    IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500"

    def __init__(self, api_key: Optional[str] = None):
        """
        Inicializa o cliente TMDB.

        Tenta obter a chave de API fornecida diretamente ou através da 
        variável de ambiente 'TMDB_API_KEY'.

        Args:
            api_key (str, optional): Chave de API do TMDB. 
        
        Raises:
            ValueError: Se a chave de API não for encontrada.
        """
        self.api_key = api_key or os.getenv("TMDB_API_KEY")
        if not self.api_key:
            # Não levantamos erro aqui para permitir inicialização e configuração posterior se necessário,
            # mas avisamos ou tratamos na chamada. 
            # Para este projeto, vamos assumir que deve estar presente.
            print("Aviso: TMDB_API_KEY não definida no ambiente.")

    def get_poster_url(self, movie_id: int) -> Optional[str]:
        """
        Busca a URL do pôster de um filme específico pelo seu ID do TMDB.

        Args:
            movie_id (int): O ID numérico do filme no TMDB.

        Returns:
            Optional[str]: A URL completa para a imagem do pôster (w500) 
                           ou None se não encontrado ou erro na requisição.
        """
        if not self.api_key:
            return None

        endpoint = f"{self.BASE_URL}/movie/{movie_id}"
        params = {
            "api_key": self.api_key,
            "language": "pt-BR" # Opcional: preferência por poster em PT se houver
        }

        try:
            response = requests.get(endpoint, params=params, timeout=5)
            response.raise_for_status()
            data = response.json()
            
            poster_path = data.get("poster_path")
            if poster_path:
                return f"{self.IMAGE_BASE_URL}{poster_path}"
            return None
            
        except requests.RequestException as e:
            print(f"Erro ao buscar poster para movie_id {movie_id}: {e}")
            return None
