"""Allow `python -m keyword_cluster ...`."""
from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
