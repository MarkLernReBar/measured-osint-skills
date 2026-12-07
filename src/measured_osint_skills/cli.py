"""Command-line entrypoint: ``osint-skills-lint``.

Lint a directory of ``SKILL.md`` files for frontmatter validity, broken relative
links and hygiene problems. Exit code is ``0`` when there are no errors, ``1``
when there are (warnings alone do not fail the build), and ``2`` for a usage
error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from measured_osint_skills.skill_validator import Issue, lint_skills_dir, validate_skill


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="osint-skills-lint",
        description="Validate SKILL.md frontmatter, relative links and hygiene.",
    )
    parser.add_argument(
        "root",
        nargs="?",
        default=".",
        help="Repository root (default: current directory).",
    )
    parser.add_argument(
        "--skills-dir",
        default=None,
        help="Directory containing skill folders (default: <root>/skills).",
    )
    parser.add_argument(
        "--file",
        default=None,
        help="Lint a single SKILL.md instead of a whole directory.",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Treat warnings as errors.",
    )
    return parser


def _report(issues: list[Issue], *, as_json: bool) -> int:
    errors = [i for i in issues if i.level == "error"]
    warnings = [i for i in issues if i.level == "warning"]
    if as_json:
        print(
            json.dumps(
                {
                    "errors": len(errors),
                    "warnings": len(warnings),
                    "issues": [i.__dict__ for i in issues],
                },
                indent=2,
            )
        )
    else:
        for issue in issues:
            print(issue)
        print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    root = Path(args.root)

    if args.file:
        issues = sorted(
            validate_skill(Path(args.file), roots=[root, root.parent, Path.cwd()]),
            key=lambda i: (i.path, i.code, i.message),
        )
    else:
        skills_dir = Path(args.skills_dir) if args.skills_dir else root / "skills"
        issues = lint_skills_dir(skills_dir)

    code = _report(issues, as_json=args.json)
    if args.strict and code == 0:
        return 1 if any(i.level == "warning" for i in issues) else 0
    return code


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
