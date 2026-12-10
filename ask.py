import argparse
import json

from engine import PARKS, ROOT, TrailIndex

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="Ask the trail guide one question.")
    cli.add_argument("park", choices=PARKS)
    cli.add_argument("question")
    cli.add_argument("--writer", action="store_true")
    args = cli.parse_args()
    writer = None
    if args.writer:
        from writer import LocalWriter

        writer = LocalWriter(ROOT / "models/qwen.gguf", ROOT / "models/verifier")
    print(
        json.dumps(
            TrailIndex().answer(args.question, args.park, writer=writer).json(),
            indent=2,
            ensure_ascii=False,
        )
    )
