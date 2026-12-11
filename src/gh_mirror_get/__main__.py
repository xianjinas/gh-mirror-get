"""Enable `python -m gh_mirror_get`."""
import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
