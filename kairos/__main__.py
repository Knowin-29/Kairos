"""Command line interface for CPU experiments."""

import argparse
import os
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "experiment",
        choices=["demo", "bowl", "room", "transfer", "caps", "geometry", "audit", "s4"],
    )
    parser.add_argument(
        "--data", type=Path, default=Path(os.getenv("KAIROS_DATA", "data"))
    )
    parser.add_argument("--out", type=Path, help="Output directory for this experiment")
    parser.add_argument("--model", help="Source checkpoint label for s4 calibration")
    a = parser.parse_args()
    tag = a.experiment
    out = a.out or Path(os.getenv("KAIROS_OUT", "runs")) / tag
    out.mkdir(parents=True, exist_ok=True)
    if tag == "demo":
        from .demo import run

        return run(out)
    if tag in ("bowl", "room"):
        from .fit import run
    elif tag in ("transfer", "caps"):
        from .transfer import run
    elif tag == "geometry":
        from .geometry import run
        from .intervals import intervals

        run(a.data, out)
        return intervals(a.data, out)
    elif tag == "audit":
        from .audit import run

        return run(a.data, out)
    else:
        from .offline import run

        if not a.model:
            parser.error("s4 requires --model to identify the calibration checkpoint")
        return run(a.data, out, a.model)
    run(a.data, out, tag)


if __name__ == "__main__":
    main()
