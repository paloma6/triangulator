"""Lancement du serveur : `python -m triangulator`."""

import os

from triangulator.app import create_app


def main() -> None:
    """Démarre le serveur Flask du Triangulator."""
    app = create_app()
    app.run(
        host=os.environ.get("TRIANGULATOR_HOST", "127.0.0.1"),
        port=int(os.environ.get("TRIANGULATOR_PORT", "5000")),
    )


if __name__ == "__main__":
    main()
