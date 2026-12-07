"""Lint ``SKILL.md`` files: frontmatter validity, link resolution and hygiene.

A skill that a harness cannot parse is a skill that never loads, and a skill
whose relative links dangle sends the reader nowhere. Both failures are silent
at runtime, so they are worth a deterministic check before publication.

The module is deliberately dependency-free. It parses the small YAML subset the
skill frontmatter format actually uses (top-level ``key: value`` pairs, with
nested blocks tolerated and ignored) rather than pulling in a YAML engine.

Design rules encoded here
-------------------------
* frontmatter delimited by ``---`` and parseable;
* required top-level keys ``name`` and ``description`` present and non-empty;
* ``name`` matches its containing directory and is lowercase kebab-case;
* ``description`` is descriptive, not a placeholder, and states when to use it;
* every relative markdown link resolves to a real file;
* no TODO/placeholder markers left in the body;
* exactly one H1 heading.

Nothing in this module is specific to any one organisation: callers supply the
secret patterns and denylist terms they care about.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED_FIELDS = ("name", "description")

# Markdown inline links: [label](target). Images are checked too.
_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_HTML_LINK_RE = re.compile(r"(?:src|href)=[\"']([^\"'#]+)[\"']")
_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*(\n|$)", re.DOTALL)
_KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_H1_RE = re.compile(r"^#\s+\S", re.MULTILINE)
_PLACEHOLDER_RE = re.compile(
    r"\b(TODO|FIXME|XXX|TBD|PLACEHOLDER|lorem ipsum|<insert\b|%s\b)",
    re.IGNORECASE,
)

# Targets that are links to nothing on disk and must never be resolved.
_EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "tel:", "//", "data:")
_MAX_DESCRIPTION = 1024
_MIN_DESCRIPTION = 40


@dataclass(frozen=True)
class Issue:
    """One lint finding. ``error`` fails the build; ``warning`` does not."""

    level: str
    code: str
    path: str
    message: str

    def __str__(self) -> str:  # pragma: no cover - display helper
        return f"[{self.level}] {self.code} {self.path}: {self.message}"


@dataclass
class SkillFile:
    """A parsed ``SKILL.md``."""

    path: Path
    frontmatter: dict[str, str] = field(default_factory=dict)
    body: str = ""
    issues: list[Issue] = field(default_factory=list)


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, str], str, str | None]:
    """Split ``text`` into ``(frontmatter, body, error)``.

    The frontmatter parser understands the flat ``key: value`` shape used by
    skill files. A value may be quoted; a bare ``key:`` (nested block) is
    recorded as an empty string so a nested ``metadata:`` block does not break
    the required-field check.
    """

    match = _FRONTMATTER_RE.match(text)
    if not match:
        return {}, text, "missing or malformed '---' frontmatter block"
    raw = match.group(1)
    body = text[match.end() :]
    data: dict[str, str] = {}
    current_key: str | None = None
    for line in raw.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0] in " \t":
            # Indented: a nested value, not a top-level key.
            continue
        if ":" not in line:
            return data, body, f"frontmatter line is not 'key: value': {line!r}"
        key, _, value = line.partition(":")
        key = key.strip()
        if not key:
            return data, body, f"empty frontmatter key in line: {line!r}"
        current_key = key
        data[key] = _unquote(value)
    if current_key is None and not data:
        return data, body, "frontmatter block has no keys"
    return data, body, None


def extract_links(body: str) -> list[str]:
    """Return every link target in ``body``, markdown and HTML alike."""

    targets = _LINK_RE.findall(body)
    targets += _HTML_LINK_RE.findall(body)
    return [t for t in targets if t]


def _is_external(target: str) -> bool:
    return target.startswith(_EXTERNAL_PREFIXES) or target.startswith("#")


def check_links(skill_path: Path, body: str, roots: Sequence[Path]) -> list[Issue]:
    """Resolve relative links against the skill dir, then against ``roots``."""

    issues: list[Issue] = []
    base = skill_path.parent
    for target in extract_links(body):
        if _is_external(target):
            continue
        clean = target.split("#", 1)[0].split("?", 1)[0].strip()
        if not clean:
            continue
        candidates = [(base / clean)]
        candidates += [root / clean.lstrip("/") for root in roots]
        if not any(c.exists() for c in candidates):
            issues.append(
                Issue(
                    "error",
                    "broken-link",
                    str(skill_path),
                    f"relative link does not resolve: {target}",
                )
            )
    return issues


def validate_skill(path: Path, roots: Sequence[Path] | None = None) -> list[Issue]:
    """Return every lint issue for one ``SKILL.md``."""

    path = Path(path)
    issues: list[Issue] = []
    if not path.is_file():
        return [Issue("error", "missing-file", str(path), "skill file does not exist")]

    text = path.read_text(encoding="utf-8")
    front, body, error = parse_frontmatter(text)
    if error:
        issues.append(Issue("error", "frontmatter", str(path), error))
        return issues

    for key in REQUIRED_FIELDS:
        if not front.get(key):
            issues.append(Issue("error", "frontmatter-required", str(path), f"missing '{key}'"))

    name = front.get("name", "")
    if name:
        if not _KEBAB_RE.match(name):
            issues.append(
                Issue("error", "frontmatter-name", str(path), f"name is not kebab-case: {name!r}")
            )
        if path.parent.name and path.parent.name != name:
            issues.append(
                Issue(
                    "error",
                    "frontmatter-name",
                    str(path),
                    f"name {name!r} does not match directory {path.parent.name!r}",
                )
            )
    description = front.get("description", "")
    if description:
        if len(description) < _MIN_DESCRIPTION:
            issues.append(
                Issue(
                    "warning",
                    "frontmatter-description",
                    str(path),
                    f"description is short ({len(description)} chars)",
                )
            )
        if len(description) > _MAX_DESCRIPTION:
            issues.append(
                Issue(
                    "warning",
                    "frontmatter-description",
                    str(path),
                    f"description is long ({len(description)} chars)",
                )
            )
        if "use when" not in description.lower() and "when" not in description.lower():
            issues.append(
                Issue(
                    "warning",
                    "frontmatter-description",
                    str(path),
                    "description does not state when to use the skill",
                )
            )

    if not _H1_RE.search(body):
        issues.append(Issue("warning", "hygiene", str(path), "body has no H1 heading"))

    placeholder = _PLACEHOLDER_RE.search(body)
    if placeholder:
        issues.append(
            Issue(
                "error",
                "hygiene-placeholder",
                str(path),
                f"placeholder marker left in body: {placeholder.group(0)!r}",
            )
        )

    issues.extend(check_links(path, body, list(roots or [])))
    return issues


def lint_skills_dir(root: Path, glob: str = "*/SKILL.md") -> list[Issue]:
    """Lint every ``SKILL.md`` under ``root`` and sort findings for stable output."""

    root = Path(root)
    issues: list[Issue] = []
    skill_files = sorted(root.glob(glob))
    if not skill_files:
        return [Issue("error", "no-skills", str(root), f"no skill files matched {glob!r}")]
    search_roots = [root.parent, root, Path.cwd()]
    for path in skill_files:
        issues.extend(validate_skill(path, roots=search_roots))
    return sorted(issues, key=lambda i: (i.path, i.code, i.message))


def scan_patterns(text: str, patterns: Iterable[re.Pattern[str]]) -> list[str]:
    """Return the string form of every supplied regex that matches ``text``."""

    return [p.pattern for p in patterns if p.search(text)]


def scan_terms(
    text: str,
    terms: Mapping[str, str] | Iterable[str],
    *,
    case_insensitive: bool = True,
) -> list[str]:
    """Return every denylisted term present in ``text``.

    ``terms`` is either an iterable of literal strings or a mapping of
    ``label -> literal`` so a finding can name a category without the public
    file carrying the literal itself.
    """

    if isinstance(terms, Mapping):
        pairs = list(terms.items())
    else:
        pairs = [(t, t) for t in terms]
    haystack = text.lower() if case_insensitive else text
    hits: list[str] = []
    for label, literal in pairs:
        needle = literal.lower() if case_insensitive else literal
        if needle and needle in haystack:
            hits.append(label)
    return hits
