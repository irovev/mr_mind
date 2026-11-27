"""Entry point for Mr. Mind — Head-to-Head Code-Breaking Duel."""

from mr_mind.ui.app import MrMindApp


def main() -> None:
    app = MrMindApp()
    app.run()


if __name__ == "__main__":
    main()
