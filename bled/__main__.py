import sys

if sys.version_info < (3, 12):
    sys.exit("Bled needs Python 3.12 or newer. Try python3.12 -m bled doctor.")

from bled.cli import main

sys.exit(main())
