"""Rebuild every artifact from the raw data:  python -m pipeline.build_all"""

from . import build_collaborative, build_content, build_movie_links


def main() -> None:
    build_content.main()
    build_collaborative.main()
    build_movie_links.main()  # needs the ratings matrix from the step above


if __name__ == "__main__":
    main()
