import streamlit as st
import pandas as pd
from dotenv import load_dotenv
import os

# Importação das classes do projeto
from src.processor import DataProcessor
from src.model import RecommenderModel
from src.client import TMDBClient

# Configuração da Página
st.set_page_config(
    page_title="Sistema de Recomendação de Filmes",
    page_icon="🎬",
    layout="wide"
)

# Carregar variáveis de ambiente
load_dotenv()

@st.cache_resource
def load_model_and_data():
    """
    Carrega os dados, processa e treina o modelo.
    Utiliza cache do Streamlit para performance.
    """
    # Caminhos dos arquivos (assumindo que estão na pasta data/)
    MOVIES_PATH = 'data/tmdb_5000_movies.csv'
    CREDITS_PATH = 'data/tmdb_5000_credits.csv'

    # 1. Processamento de Dados
    processor = DataProcessor(MOVIES_PATH, CREDITS_PATH)
    processor.load_data()
    df_processed = processor.prepare_data()

    # 2. Treinamento do Modelo
    model = RecommenderModel()
    model.fit(df_processed)

    return df_processed, model

def main():
    st.title("🎬 Sistema de Recomendação de Filmes")
    st.markdown("### Content-Based Filtering com NLP e Machine Learning")

    # Inicializar Cliente da API
    api_key = os.getenv("TMDB_API_KEY")
    client = TMDBClient(api_key)

    if not api_key:
        st.warning("⚠️ API Key do TMDB não encontrada. Os pôsteres não serão exibidos.")

    # Carregar dados e modelo
    with st.spinner('Carregando dados e treinando modelo...'):
        try:
            df, model = load_model_and_data()
        except FileNotFoundError:
            st.error("❌ Arquivos de dados não encontrados na pasta 'data/'. Por favor, adicione os arquivos CSV.")
            return

    # Interface de Seleção
    movie_list = df['title'].values
    selected_movie = st.selectbox(
        "Escolha um filme que você gostou:",
        movie_list
    )

    if st.button('Recomendar'):
        st.write(f"Porque você assistiu **{selected_movie}**, talvez goste de:")
        
        recommendations = model.predict(selected_movie, top_k=5)
        
        if recommendations.empty:
            st.warning("Não foi possível encontrar recomendações.")
        else:
            # Layout de colunas para os pôsteres
            cols = st.columns(5)
            
            for idx, col in enumerate(cols):
                if idx < len(recommendations):
                    movie_row = recommendations.iloc[idx]
                    title = movie_row['title']
                    movie_id = movie_row['id']
                    
                    # Buscar poster
                    poster_url = client.get_poster_url(movie_id)
                    
                    with col:
                        if poster_url:
                            st.image(poster_url, width=150)
                        else:
                            st.image("https://via.placeholder.com/150x225?text=No+Poster", width=150)
                        st.caption(title)

if __name__ == "__main__":
    main()
