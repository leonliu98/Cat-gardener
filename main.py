"""Entry point for 小猫园丁 (Cat-gardener)."""
import sys
from app.engine import WindowGardenerEngine


def main() -> int:
    engine = WindowGardenerEngine()
    return engine.run()


if __name__ == "__main__":
    sys.exit(main())
