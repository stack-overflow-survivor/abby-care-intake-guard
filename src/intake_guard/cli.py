from __future__ import annotations

import argparse
import json

from .agent import IntakeAgent


def main() -> None:
    parser = argparse.ArgumentParser(prog="intake-guard")
    parser.add_argument("packet_id", nargs="?", default="packet_0001")
    parser.add_argument("--mode", choices=["full", "single_document"], default="full")
    parser.add_argument("--queues", action="store_true", help="Print queue summary for all packets")
    args = parser.parse_args()
    agent = IntakeAgent()
    if args.queues:
        print(json.dumps({"queues": agent.queue_summary()}, indent=2))
        return
    print(json.dumps(agent.review_by_id(args.packet_id, mode=args.mode), indent=2))


if __name__ == "__main__":
    main()
