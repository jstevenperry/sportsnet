import re
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.keras

PROBE = Path(__file__).with_name("simulation_memory_probe.py")


def test_back_to_back_simulations_do_not_grow_memory():
    result = subprocess.run(
        [sys.executable, str(PROBE), "20", "8"],
        check=True,
        capture_output=True,
        text=True,
        timeout=600,
    )
    match = re.search(r"RSS_GROWTH_MIB=(-?[\d.]+) PORT_GROWTH=(-?\d+)", result.stdout)
    assert match, result.stdout + result.stderr
    # Unfixed (compile=True model loads) grew about 10 MiB over these runs.
    assert float(match.group(1)) < 5.0
    assert int(match.group(2)) <= 2
