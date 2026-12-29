import argparse
import sys
from .parser import parse_har
from .server import run_server, MockStore


def build_parser():
    p = argparse.ArgumentParser(
        prog="har-mock",
        description="Turn a .har file into a local mock HTTP server.",
    )
    p.add_argument("har", help="path to .har file")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--verbose", "-v", action="store_true")
    p.add_argument("--stats", action="store_true", help="print stats and exit")
    p.add_argument("--routes", action="store_true", help="print routes and exit")
    p.add_argument("--delay", type=int, default=0, metavar="MS",
                   help="delay each response by MS milliseconds")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        entries = parse_har(args.har)
    except FileNotFoundError:
        print(f"error: file not found: {args.har}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"error: failed to parse HAR: {e}", file=sys.stderr)
        return 1

    if not entries:
        print("error: no entries found in HAR", file=sys.stderr)
        return 1

    store = MockStore(entries)

    if args.stats:
        print(f"entries: {len(entries)}")
        print(f"routes : {len(store._index)}")
        return 0

    if args.routes:
        for method, path in store.routes():
            print(f"{method:<6} {path}")
        return 0

    run_server(
        entries,
        host=args.host,
        port=args.port,
        verbose=args.verbose,
        delay_ms=args.delay,
    )
    return 0