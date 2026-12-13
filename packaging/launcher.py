"""PyInstaller entry point for the frozen UniQloner executable."""

import sys

from uniqloner.cli import main

if __name__ == "__main__":
    sys.exit(main())
