import sys

from .db import connect, exercises, run


def show(name, rows, limit=8):
    print(f"\n== {name} ({len(rows)} rows) ==")
    for r in rows[:limit]:
        print("  ", r)


def main(argv):
    target = argv[0] if argv else "all"
    con = connect()
    for name in (exercises() if target == "all" else [target]):
        show(name, run(con, name))


if __name__ == "__main__":
    main(sys.argv[1:])
