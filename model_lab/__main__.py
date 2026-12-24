import argparse

from .review import build_review
from .service import serve
from .training import train

parser = argparse.ArgumentParser(description="Local historical model validation")
parser.add_argument(
    "command", choices=["train", "review", "serve", "validate-service", "registry"]
)
parser.add_argument("--port", type=int, default=8791)
parser.add_argument(
    "--action", choices=["status", "history", "promote", "rollback"], default="status"
)
parser.add_argument("--version", choices=["logistic-v1", "boosted-v1"])
parser.add_argument("--expected-generation", type=int)
parser.add_argument("--reason")
args = parser.parse_args()
if args.command == "train":
    train()
elif args.command == "review":
    build_review()
elif args.command == "validate-service":
    from .validate_service import run

    run()
elif args.command == "registry":
    import json
    from .registry import initialize
    from .source import ROOT

    registry = initialize(ROOT / "runtime/registry.sqlite")
    if args.action in {"promote", "rollback"}:
        if not args.version or args.expected_generation is None or not args.reason:
            parser.error(
                "A release requires --version, --expected-generation and --reason"
            )
        result = registry.change(
            args.version, args.expected_generation, args.reason, action=args.action
        )
    elif args.action == "history":
        result = registry.history()
    else:
        result = registry.snapshot()
    print(json.dumps(result, indent=2))
else:
    serve(args.port)
