"""Entry point for Window Gardener (窗口园丁)."""
import sys
from app.engine import WindowGardenerEngine


def main() -> int:
    engine = WindowGardenerEngine()
    return engine.run()


if __name__ == "__main__":
    sys.exit(main())
