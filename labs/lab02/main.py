from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from labs.lab02 import task1, task2


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m labs.lab02.main")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="демонстрація класів Завдання 1")
    analyze = sub.add_parser(
        "analyze", help="аудит словника паролів (Завдання 2, варіант 6)"
    )
    task2.build_parser(analyze)
    args = parser.parse_args(argv)
    if args.command == "demo":
        task1.run_demo()
        return 0
    task2.setup_logging(args.log_level)
    return task2.run(args)


if __name__ == "__main__":
    sys.exit(main())
