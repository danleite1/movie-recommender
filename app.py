"""Streamlit frontend for the V2 recommendation API."""

from __future__ import annotations

import os
from typing import Any

import streamlit as st
from dotenv import load_dotenv

from src.frontend_client import BackendUnavailable, RecommendationAPIClient

load_dotenv()
st.set_page_config(page_title="Recomendação de Filmes", page_icon="🎬", layout="wide")

ALL_GENRES_LABEL = "Todos os gêneros"
MIN_RECOMMENDATIONS = 1
MAX_RECOMMENDATIONS = 10
DEFAULT_RECOMMENDATIONS = 5


@st.cache_resource
def get_api_client() -> RecommendationAPIClient:
    """Create one reusable backend client per Streamlit process."""
    return RecommendationAPIClient(os.getenv("API_BASE_URL", "http://localhost:8000"))


def movie_label(movie: dict[str, Any]) -> str:
    """Build an unambiguous select-box label."""
    year = movie.get("release_year") or "ano desconhecido"
    return f"{movie['title']} ({year}) · ID {movie['id']}"


def genre_options(genres: list[str]) -> list[str]:
    """Build the genre selector options with an explicit no-filter choice."""
    available = sorted(
        {genre.strip() for genre in genres if genre.strip()}, key=str.casefold
    )
    return [ALL_GENRES_LABEL, *available]


def show_recommendations(items: list[dict[str, Any]], page_size: int = 5) -> None:
    """Render one paginated row of recommendation cards."""
    if not items:
        st.warning("Nenhuma recomendação atende aos filtros selecionados.")
        return
    pages = max(1, (len(items) + page_size - 1) // page_size)
    page = st.number_input("Página", min_value=1, max_value=pages, value=1, step=1)
    start = (int(page) - 1) * page_size
    visible = items[start : start + page_size]
    columns = st.columns(page_size)
    for column, movie in zip(columns, visible):
        with column:
            st.image(movie["poster_url"], use_container_width=True)
            st.markdown(f"**{movie['title']}**")
            year = movie.get("release_year") or "—"
            st.caption(
                f"{year} · nota {movie['rating']:.1f} · similaridade {movie['score']:.2f}"
            )
            if movie.get("genres"):
                st.caption(" · ".join(movie["genres"]))


def main() -> None:
    """Render search, filters and results without loading model artifacts."""
    st.title("🎬 Sistema de Recomendação de Filmes")
    st.markdown("Content-Based Filtering com treinamento offline, FastAPI e FAISS")
    client = get_api_client()

    try:
        health = client.health()
    except BackendUnavailable as exc:
        st.error(f"A API de recomendações está indisponível: {exc}")
        st.info("Inicie a API e confirme a variável API_BASE_URL.")
        return
    if not health.get("model_loaded"):
        st.error(f"O modelo ainda não está pronto: {health.get('detail', '')}")
        st.info("Execute o treinamento offline para gerar os artefatos.")
        return

    query = st.text_input("Busque um filme pelo título", placeholder="Ex.: Avatar")
    try:
        movies = client.search_movies(query, limit=20)
        genres = client.list_genres()
    except BackendUnavailable as exc:
        st.error(f"Não foi possível consultar o catálogo: {exc}")
        return
    if not movies:
        st.warning("Nenhum filme encontrado. Tente outro título.")
        return

    selected = st.selectbox(
        "Escolha um filme que você gostou",
        movies,
        format_func=movie_label,
    )
    with st.expander("Filtros das recomendações"):
        col1, col2, col3 = st.columns(3)
        with col1:
            year_min = st.number_input("Ano inicial (0 desativa)", 0, 2200, 0)
            year_max = st.number_input("Ano final (0 desativa)", 0, 2200, 0)
        with col2:
            genre = st.selectbox(
                "Gênero",
                genre_options(genres),
            )
            min_rating = st.slider("Nota mínima", 0.0, 10.0, 0.0, 0.5)
        with col3:
            top_k = st.number_input(
                "Quantidade de recomendações",
                min_value=MIN_RECOMMENDATIONS,
                max_value=MAX_RECOMMENDATIONS,
                value=DEFAULT_RECOMMENDATIONS,
                step=1,
            )

    if st.button("Recomendar", type="primary", use_container_width=True):
        try:
            st.session_state["recommendations"] = client.recommend(
                selected["id"],
                top_k=top_k,
                year_min=int(year_min) or None,
                year_max=int(year_max) or None,
                genre=None if genre == ALL_GENRES_LABEL else genre,
                min_rating=min_rating or None,
            )
            st.session_state["source_title"] = selected["title"]
        except BackendUnavailable as exc:
            st.error(f"Falha ao gerar recomendações: {exc}")

    if "recommendations" in st.session_state:
        st.subheader(
            f"Porque você assistiu {st.session_state.get('source_title', 'este filme')}"
        )
        show_recommendations(st.session_state["recommendations"])


if __name__ == "__main__":
    main()
