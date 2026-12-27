#!/usr/bin/env python3
"""Command-line interface for OSENT Search."""

import argparse
import csv
import json
import sys

from osent import core


def _flatten(result, prefix=""):
    """Flatten a result dict into rows for CSV export."""
    rows = []
    if isinstance(result, dict):
        for key, value in result.items():
            if isinstance(value, (dict, list)):
                rows.extend(_flatten(value, f"{prefix}{key}."))
            else:
                rows.append((f"{prefix}{key}", value))
    elif isinstance(result, list):
        for item in result:
            rows.extend(_flatten(item, prefix))
    else:
        rows.append((prefix.rstrip("."), result))
    return rows


def _print_tree(data, indent=0):
    pad = "  " * indent
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, (dict, list)):
                print(f"{pad}{key}:")
                _print_tree(value, indent + 1)
            else:
                print(f"{pad}{key}: {value}")
    elif isinstance(data, list):
        for item in data:
            _print_tree(item, indent)
    else:
        print(f"{pad}{data}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="osent-search",
        description="OSENT Search - open source intelligence lookup tool",
    )
    parser.add_argument("query", help="the value to search for")
    parser.add_argument(
        "-t", "--type",
        choices=core.SEARCH_TYPES,
        help="search type; auto-detected when omitted",
    )
    parser.add_argument("--region", help="ISO country code hint for phone numbers", default=None)
    parser.add_argument(
        "-o", "--output",
        choices=("pretty", "json", "csv"),
        default="pretty",
        help="output format",
    )
    parser.add_argument("--only-found", action="store_true", help="only show found results")
    args = parser.parse_args(argv)

    search_type = args.type or core.detect_type(args.query)
    result = core.run(search_type, args.query, region=args.region)

    if result.get("error"):
        print(json.dumps(result, ensure_ascii=False), file=sys.stderr)
        return 1

    if args.only_found and "results" in result:
        result["results"] = [r for r in result["results"] if r.get("status") == "found"]

    if args.output == "json":
        print(json.dumps({"type": search_type, "query": args.query, "result": result}, ensure_ascii=False, indent=2))
    elif args.output == "csv":
        rows = _flatten(result)
        writer = csv.writer(sys.stdout)
        writer.writerow(["field", "value"])
        writer.writerows(rows)
    else:
        _print_tree({"type": search_type, "result": result})
    return 0


if __name__ == "__main__":
    sys.exit(main())
