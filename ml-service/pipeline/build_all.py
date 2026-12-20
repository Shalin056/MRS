"""Rebuild every artifact from the raw data:  python -m pipeline.build_all"""

from . import build_collaborative, build_content


def main() -> None:
    build_content.main()
    build_collaborative.main()


if __name__ == "__main__":
    main()
