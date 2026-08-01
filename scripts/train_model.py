"""CLI entry point for offline model training."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv

from src.training import train_model


def parse_args() -> argparse.Namespace:
    """Parse command-line paths."""
    parser = argparse.ArgumentParser(
        description="Treina os artefatos do recomendador V2"
    )
    parser.add_argument(
        "--movies", default=os.getenv("MOVIES_PATH", "data/tmdb_5000_movies.csv")
    )
    parser.add_argument(
        "--credits", default=os.getenv("CREDITS_PATH", "data/tmdb_5000_credits.csv")
    )
    parser.add_argument("--output", default=os.getenv("ARTIFACT_DIR", "artifacts"))
    return parser.parse_args()


def main() -> None:
    """Train and report the generated manifest."""
    load_dotenv()
    args = parse_args()
    manifest = train_model(Path(args.movies), Path(args.credits), Path(args.output))
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
