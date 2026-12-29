"""Validate user-authored course packs and optional question banks without invoking Codex."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from workbench.model import COURSE, array, check_course, check_question, points  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course", type=Path, nargs="?")
    parser.add_argument("--bank", type=Path)
    parser.add_argument("--schema", action="store_true")
    args = parser.parse_args()
    if args.schema:
        print(json.dumps(COURSE, indent=2))
        return
    if args.course is None:
        parser.error("Provide a course file or use --schema")
    try:
        course = check_course(json.loads(args.course.read_text(encoding="utf-8-sig")))
        index = points(course)
        print(f"OK: {len(course['chapters'])} chapters, {len(index)} points, "
              f"{sum(len(p['terms']) for p in index.values())} terms.")
        if args.bank:
            bank = array(json.loads(args.bank.read_text(encoding="utf-8-sig")), 500, minimum=1)
            for q in bank:
                check_question(q, index)
            print(f"OK: {len(bank)} questions.")
    except (OSError, ValueError, RecursionError) as exc:
        parser.exit(1, str(exc) + "\n")


if __name__ == "__main__":
    main()
