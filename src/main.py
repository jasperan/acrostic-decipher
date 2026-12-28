"""Run the tool from a checkout without installing it: python src/main.py letter.txt"""

import sys

from acrostic_decipher.cli import main

if __name__ == '__main__':
    sys.exit(main())
