"""Read-only CLI for the complete robot inventory (no hardware connection)."""
from __future__ import annotations

import argparse
import json

from .assistant import answer_question
from .catalog import CatalogError, component_gaps, find_components, load_catalog, status_summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline Studica robot assistant inventory")
    parser.add_argument("--catalog", help="Optional local inventory JSON file")
    parser.add_argument(
        "command", choices=("status", "components", "find", "gaps", "subsystems", "sources", "ask")
    )
    parser.add_argument("query", nargs="?", help="Search term (required for find)")
    args = parser.parse_args(argv)
    if args.command in ("find", "ask") and not args.query:
        parser.error("find/ask requires a query")
    if args.command not in ("find", "ask") and args.query:
        parser.error("query is only accepted with find/ask")
    try:
        inventory = load_catalog(args.catalog)
    except (CatalogError, OSError) as exc:
        parser.exit(2, f"Catalog error: {exc}\n")
    if args.command == "ask":
        output = answer_question(args.query, catalog=inventory).to_dict()
    elif args.command == "status":
        output = status_summary(inventory)
    elif args.command == "components":
        output = inventory["components"]
    elif args.command == "find":
        output = find_components(inventory, args.query)
    elif args.command == "gaps":
        output = component_gaps(inventory)
    elif args.command == "subsystems":
        output = inventory["subsystems"]
    else:
        output = inventory["sources"]
    print(json.dumps(output, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
