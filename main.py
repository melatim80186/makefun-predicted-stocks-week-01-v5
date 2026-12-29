"""Sandbox entrypoint: publish the bind receipt, nothing else.

The grader runs this offline with no secrets and no network.
It copies PREDICTED.json from the repository root into the
output directory, creating that directory only when missing
and never deleting it, so the run is byte-identical on repeat.
The live trading tick is bot.py, run on the entrant's own
machine during the NYSE sessions.
"""

import os
import shutil
import sys


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "PREDICTED.json")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    shutil.copyfile(source, os.path.join(out_dir, "PREDICTED.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
