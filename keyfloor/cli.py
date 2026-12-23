"""Command line interface."""

import argparse
import json
import sys

from . import baseline
from .model import TIER_NAMES, strip_marker, tier_of
from .solve import assign, audit


def _read_labels(path):
    text = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    stripped = text.strip()
    if stripped.startswith(("[", "{")):
        data = json.loads(stripped)
        return data if isinstance(data, list) else data["labels"]
    return [line for line in text.splitlines() if line.strip()]


def cmd_assign(args):
    labels = _read_labels(args.labels)
    result = assign(labels, forbid=args.forbid or ())
    if args.json:
        print(json.dumps({
            "marked": result.marked,
            "keys": result.keys,
            "tiers": result.tiers,
            "cost": result.cost,
            "dual_bound": result.dual_bound,
            "witness": result.witness,
        }, indent=2))
        return 0
    for label, key, tier in zip(result.marked, result.keys, result.tiers):
        note = TIER_NAMES[tier] if tier is not None else "no key available"
        print(f"{label:48s} {('Alt+' + key.upper()) if key else '-':10s} {note}")
    print(f"\ncost {result.cost:g}, dual bound {result.dual_bound:g} (equal means proven optimal)")
    if result.witness:
        w = result.witness
        print(f"\n{w['forced_unassigned']} item(s) cannot be keyed. Witness: "
              f"{len(w['items'])} items share only {len(w['characters'])} usable "
              f"characters ({''.join(sorted(w['characters']))}):")
        for item in w["items"]:
            print(f"  {item}")
    return 0


def cmd_audit(args):
    labels = _read_labels(args.labels)
    report = audit(labels)
    texts = [strip_marker(t) for t in labels]
    problems = 0
    for key, idx in sorted(report["duplicates"].items()):
        problems += 1
        print(f"duplicate Alt+{key.upper()}: " + ", ".join(texts[i] for i in idx))
    for i in report["missing"]:
        problems += 1
        print(f"no access key: {texts[i]}")
    for i in report["absent_from_label"]:
        problems += 1
        print(f"access key not in label: {labels[i]}")
    print(f"\n{problems} problem(s). current cost {report['current_cost']:g}, "
          f"optimal cost {report['optimal_cost']:g}")
    if args.fix:
        print("\nsuggested assignment:")
        for label in report["optimal"].marked:
            print(f"  {label}")
    return 1 if problems else 0


def cmd_bench(args):
    from .benchmark import run, summarize
    result = run()
    print(summarize(result))
    if args.certificates:
        print("\nmenus that cannot be fully keyed, with witnesses:")
        for group, witness in result["certificates"][:args.certificates]:
            print(f"\n{group.source}:{group.resource} {group.path}")
            print(f"  {witness['forced_unassigned']} forced unassigned; "
                  f"{len(witness['items'])} items over "
                  f"{len(witness['characters'])} characters")
            for item in witness["items"]:
                print(f"    {item}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="keyfloor",
        description="Assign menu access keys optimally, and audit existing ones.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("assign", help="assign access keys to a list of labels")
    p.add_argument("labels", help="file with one label per line, JSON list, or -")
    p.add_argument("--forbid", nargs="*", help="characters the host reserves")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_assign)

    p = sub.add_parser("audit", help="find problems in labels that already use &")
    p.add_argument("labels")
    p.add_argument("--fix", action="store_true", help="print an optimal replacement")
    p.set_defaults(func=cmd_audit)

    p = sub.add_parser("bench", help="score every method against Windows menus")
    p.add_argument("--certificates", type=int, default=0,
                   help="also print N Hall witnesses")
    p.set_defaults(func=cmd_bench)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
