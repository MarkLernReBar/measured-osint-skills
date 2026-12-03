from __future__ import annotations

import re
from pathlib import Path

from measured_osint_skills.skill_validator import (
    Issue,
    extract_links,
    lint_skills_dir,
    parse_frontmatter,
    scan_patterns,
    scan_terms,
    validate_skill,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"

GOOD = """---
name: sample-skill
description: A sample skill for validator tests. Use when testing frontmatter and link checks.
---

# Sample skill

See [the docs](reference.md) for details.
"""


def _write_skill(tmp_path: Path, name: str, text: str, extra: dict[str, str] | None = None) -> Path:
    skill_dir = tmp_path / name
    skill_dir.mkdir(parents=True, exist_ok=True)
    for filename, content in (extra or {}).items():
        target = skill_dir / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    path = skill_dir / "SKILL.md"
    path.write_text(text, encoding="utf-8")
    return path


def _codes(issues: list[Issue], level: str = "error") -> set[str]:
    return {i.code for i in issues if i.level == level}


def test_valid_skill_has_no_errors(tmp_path: Path) -> None:
    path = _write_skill(tmp_path, "sample-skill", GOOD, extra={"reference.md": "# Reference\n"})
    issues = validate_skill(path, roots=[tmp_path])
    assert _codes(issues) == set()


def test_missing_description_is_an_error(tmp_path: Path) -> None:
    text = "---\nname: sample-skill\n---\n\n# Sample\n"
    path = _write_skill(tmp_path, "sample-skill", text)
    assert "frontmatter-required" in _codes(validate_skill(path, roots=[tmp_path]))


def test_missing_frontmatter_is_an_error(tmp_path: Path) -> None:
    path = _write_skill(tmp_path, "sample-skill", "# No frontmatter\n")
    assert "frontmatter" in _codes(validate_skill(path, roots=[tmp_path]))


def test_name_must_match_directory(tmp_path: Path) -> None:
    text = GOOD.replace("name: sample-skill", "name: other-name")
    path = _write_skill(tmp_path, "sample-skill", text, extra={"reference.md": ""})
    assert "frontmatter-name" in _codes(validate_skill(path, roots=[tmp_path]))


def test_name_must_be_kebab_case(tmp_path: Path) -> None:
    text = GOOD.replace("name: sample-skill", "name: Sample_Skill")
    path = _write_skill(tmp_path, "Sample_Skill", text, extra={"reference.md": ""})
    assert "frontmatter-name" in _codes(validate_skill(path, roots=[tmp_path]))


def test_broken_relative_link_is_an_error(tmp_path: Path) -> None:
    text = GOOD.replace("reference.md", "missing.md")
    path = _write_skill(tmp_path, "sample-skill", text)
    assert "broken-link" in _codes(validate_skill(path, roots=[tmp_path]))


def test_external_and_anchor_links_are_skipped(tmp_path: Path) -> None:
    text = GOOD.replace(
        "[the docs](reference.md)",
        "[web](https://example.com/x) [anchor](#section) [mail](mailto:a@example.com)",
    )
    path = _write_skill(tmp_path, "sample-skill", text)
    assert "broken-link" not in _codes(validate_skill(path, roots=[tmp_path]))


def test_link_resolves_against_repo_root(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "guide.md").write_text("# Guide\n", encoding="utf-8")
    text = GOOD.replace("reference.md", "docs/guide.md")
    path = _write_skill(tmp_path, "sample-skill", text)
    assert "broken-link" not in _codes(validate_skill(path, roots=[tmp_path]))


def test_placeholder_in_body_is_an_error(tmp_path: Path) -> None:
    text = GOOD + "\nTODO: finish this section.\n"
    path = _write_skill(tmp_path, "sample-skill", text, extra={"reference.md": ""})
    assert "hygiene-placeholder" in _codes(validate_skill(path, roots=[tmp_path]))


def test_missing_h1_is_a_warning(tmp_path: Path) -> None:
    text = (
        "---\nname: sample-skill\n"
        "description: A sample skill for validator tests.\n"
        "---\n\nBody only.\n"
    )
    path = _write_skill(tmp_path, "sample-skill", text)
    assert "hygiene" in _codes(validate_skill(path, roots=[tmp_path]), level="warning")


def test_parse_frontmatter_ignores_nested_blocks() -> None:
    text = (
        "---\nname: x\ndescription: describes when to use x in a test situation here\n"
        "metadata:\n  author: someone\n  version: 1.0.0\n---\n\n# X\n"
    )
    data, body, error = parse_frontmatter(text)
    assert error is None
    assert data["name"] == "x"
    assert data["metadata"] == ""
    assert body.lstrip().startswith("# X")


def test_extract_links_finds_markdown_and_html() -> None:
    body = "[a](a.md) <img src='b.png'> [c](https://example.com)"
    assert sorted(extract_links(body)) == sorted(["a.md", "b.png", "https://example.com"])


def test_scan_terms_and_patterns() -> None:
    text = "contact ada@example.com and use the beta token"
    hits = scan_terms(text, {"email": "ada@example.com", "absent": "nope"})
    assert hits == ["email"]
    patterns = [
        re.compile("beta"),
        re.compile("gamma"),
    ]
    assert scan_patterns(text, patterns) == ["beta"]


def test_scan_terms_is_case_insensitive_by_default() -> None:
    assert scan_terms("ACME LOGISTICS", ["acme logistics"]) == ["acme logistics"]
    assert scan_terms("ACME LOGISTICS", ["acme logistics"], case_insensitive=False) == []


def test_repo_skills_lint_clean() -> None:
    issues = lint_skills_dir(SKILLS_DIR)
    errors = [i for i in issues if i.level == "error"]
    assert not errors, "\n".join(str(i) for i in errors)


def test_repo_has_expected_skill_count() -> None:
    found = sorted(p.parent.name for p in SKILLS_DIR.glob("*/SKILL.md"))
    assert len(found) >= 6
    assert "account-website-binding" in found
    assert "web-retrieval-guards" in found


def test_lint_skills_dir_reports_missing_directory(tmp_path: Path) -> None:
    issues = lint_skills_dir(tmp_path / "nope")
    assert _codes(issues) == {"no-skills"}


def test_cli_passes_on_repo_and_fails_on_broken(tmp_path: Path, capsys) -> None:
    from measured_osint_skills.cli import main

    assert main([str(REPO_ROOT)]) == 0
    bad = _write_skill(tmp_path, "sample-skill", "# no frontmatter\n")
    assert main(["--file", str(bad)]) == 1
    out = capsys.readouterr().out
    assert "error(s)" in out


def test_cli_json_output(tmp_path: Path, capsys) -> None:
    import json

    from measured_osint_skills.cli import main

    rc = main([str(REPO_ROOT), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["errors"] == 0
    assert isinstance(payload["issues"], list)
