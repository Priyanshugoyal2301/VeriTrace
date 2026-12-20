"""Command line interface.

    python -m veritrace demo                 # full worked example, end to end
    python -m veritrace ask "THDi limit?"    # citation-grounded Q&A
    python -m veritrace check samples/ups_submittal.json
    python -m veritrace serve --port 8080    # REST API
    python -m veritrace verify               # audit-chain verification
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .orchestrator import VeriTrace

ROOT = Path(__file__).resolve().parent.parent
AUDIT_FILE = ROOT / "audit.jsonl"


def _app() -> VeriTrace:
    app = VeriTrace(audit_path=AUDIT_FILE)
    app.load_seed_data()
    return app


def _print(payload) -> None:
    print(json.dumps(payload, indent=2))


def cmd_demo(_args) -> int:
    app = _app()
    print("== 1. SpecGuard checks a UPS submittal (THDi out of spec) ==")
    submittal = json.loads((ROOT / "samples" / "ups_submittal.json").read_text())
    _print(app.specguard.check(submittal))
    print("\n== 2. ProjectBrain answers with citations ==")
    _print(app.brain.ask("What is the THDi limit for the UPS and why does it matter?"))
    print("\n== 3. ScheduleSentry flags slip risk ==")
    activities = json.loads((ROOT / "samples" / "schedule.json").read_text())
    _print(app.schedule_sentry.assess(activities["activities"]))
    print("\n== 4. SupplyChainEye traces a supplier disruption ==")
    supply = json.loads((ROOT / "samples" / "suppliers.json").read_text())
    _print(app.supply_chain_eye.impact(supply["graph"], supply["disrupted"]))
    print("\n== 5. Audit chain verification ==")
    _print(app.verify_audit())
    return 0


def cmd_ask(args) -> int:
    _print(_app().brain.ask(args.question, top_k=args.top_k))
    return 0


def cmd_check(args) -> int:
    submittal = json.loads(Path(args.file).read_text())
    _print(_app().specguard.check(submittal))
    return 0


def cmd_verify(_args) -> int:
    _print(VeriTrace(audit_path=AUDIT_FILE).verify_audit())
    return 0


def cmd_serve(args) -> int:
    from .server import serve
    serve(port=args.port, audit_path=str(AUDIT_FILE))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="veritrace", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo").set_defaults(fn=cmd_demo)
    ask = sub.add_parser("ask")
    ask.add_argument("question")
    ask.add_argument("--top-k", type=int, default=3)
    ask.set_defaults(fn=cmd_ask)
    check = sub.add_parser("check")
    check.add_argument("file")
    check.set_defaults(fn=cmd_check)
    sub.add_parser("verify").set_defaults(fn=cmd_verify)
    serve = sub.add_parser("serve")
    serve.add_argument("--port", type=int, default=None,
                       help="default: $PORT or 8080")
    serve.set_defaults(fn=cmd_serve)
    args = parser.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
