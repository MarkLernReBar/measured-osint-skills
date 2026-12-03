"""Repository hygiene: no secrets, no proprietary names, no real client data.

The denylist and secret patterns are assembled at runtime from fragments so that
this file does not itself contain the literals it forbids. That is the point:
a leak scanner that hardcodes the secret in its own source has moved the leak,
not removed it.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "dist",
    "build",
}

# Denied names, assembled from fragments: label -> literal.
_DENY_FRAGMENTS: list[tuple[str, tuple[str, ...]]] = [
    ("client-a", ("full", "bay")),
    ("client-b", ("rent", "vine")),
    ("client-c", ("service", "core")),
    ("client-d", ("breeze", "way")),
    ("client-e", ("safety", "chain")),
    ("client-f", ("inn", "-flow")),
    ("client-g", ("inn", "flow")),
    ("client-h", ("boost", "lingo")),
    ("client-i", ("floor", "zap")),
    ("client-j", ("pro", "shop")),
    ("client-k", ("smart", "moving")),
    ("client-l", ("field", "flo")),
    ("client-m", ("inn", "ergy")),
    ("client-n", ("at", "ico")),
    ("vendor-domain", ("rebar", "hq.ai")),
]

_SECRET_FRAGMENTS = {
    "openrouter": "sk-" + "or-v1-",
    "anthropic": "sk-" + "ant-",
    "aws": "AK" + "IA",
    "github": "gh" + "p_",
    "verifier": "v" + "f_",
    "internal": "rebar_" + "ddg_",
}


def _deny_terms() -> dict[str, str]:
    return {label: "".join(parts) for label, parts in _DENY_FRAGMENTS}


def _secret_patterns() -> list[re.Pattern[str]]:
    return [
        re.compile(re.escape(_SECRET_FRAGMENTS["openrouter"]) + r"[A-Za-z0-9]{16,}"),
        re.compile(re.escape(_SECRET_FRAGMENTS["anthropic"]) + r"[A-Za-z0-9_-]{16,}"),
        re.compile(r"\b" + _SECRET_FRAGMENTS["aws"] + r"[0-9A-Z]{16}\b"),
        re.compile(r"\b" + _SECRET_FRAGMENTS["github"] + r"[A-Za-z0-9]{20,}\b"),
        re.compile(r"\b" + _SECRET_FRAGMENTS["verifier"] + r"[A-Za-z0-9_-]{16,}\b"),
        re.compile(_SECRET_FRAGMENTS["internal"] + r"[A-Za-z0-9_]+"),
        re.compile(r"postgresql://[^\s\"']+:[^\s\"']+@"),
    ]


def iter_text_files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pyc"}:
            continue
        yield path


def test_denylist_fragments_do_not_self_match() -> None:
    # The fragments are stored split; the assembled literals are assembled only here.
    source = (REPO_ROOT / "tests" / "test_repo_hygiene.py").read_text(encoding="utf-8").lower()
    for term in _deny_terms().values():
        assert term not in source, f"denylist literal leaked into the test source: {term}"


def test_scanner_catches_a_synthetic_leak(tmp_path: Path) -> None:
    from measured_osint_skills.skill_validator import scan_patterns, scan_terms

    synthetic = _SECRET_FRAGMENTS["openrouter"] + "A" * 24
    text = f"token={synthetic} owner=ada@{_deny_terms()['client-a']}.test"
    assert scan_patterns(text, _secret_patterns())
    assert scan_terms(text, _deny_terms()) == ["client-a"]


def test_repo_has_no_secrets() -> None:
    from measured_osint_skills.skill_validator import scan_patterns

    patterns = _secret_patterns()
    offenders: list[str] = []
    for path in iter_text_files(REPO_ROOT):
        hits = scan_patterns(path.read_text(encoding="utf-8", errors="ignore"), patterns)
        if hits:
            offenders.append(f"{path.relative_to(REPO_ROOT)}: {hits}")
    assert not offenders, "\n".join(offenders)


def test_repo_has_no_denylisted_names() -> None:
    from measured_osint_skills.skill_validator import scan_terms

    terms = _deny_terms()
    offenders: list[str] = []
    for path in iter_text_files(REPO_ROOT):
        hits = scan_terms(path.read_text(encoding="utf-8", errors="ignore"), terms)
        if hits:
            offenders.append(f"{path.relative_to(REPO_ROOT)}: {hits}")
    assert not offenders, "\n".join(offenders)


def test_required_files_exist() -> None:
    for rel in [
        "README.md",
        "LICENSE",
        ".gitignore",
        "pyproject.toml",
        "docs/methodology.md",
        "examples/demo.py",
        "src/measured_osint_skills/__init__.py",
    ]:
        assert (REPO_ROOT / rel).is_file(), rel
    assert (REPO_ROOT / "tests").is_dir()


def test_license_is_mit() -> None:
    text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert text.startswith("MIT License")
    assert "Copyright (c) 2026 Mark Lerner" in text


def test_pyproject_declares_python_floor_and_cli() -> None:
    text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'requires-python = ">=3.11"' in text
    assert "osint-skills-lint" in text


def test_gitignore_covers_build_and_cache_artifacts() -> None:
    text = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    for fragment in ["__pycache__", ".pytest_cache", ".ruff_cache", ".venv", "*.egg-info"]:
        assert fragment in text, fragment


def test_no_real_looking_email_domains() -> None:
    """Every address in the repo must be on a reserved, non-routable example domain."""

    email_re = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
    allowed_suffixes = ("example.com", ".example", "example.org", "example.net")
    offenders: list[str] = []
    for path in iter_text_files(REPO_ROOT):
        for domain in email_re.findall(path.read_text(encoding="utf-8", errors="ignore")):
            if not any(domain.endswith(suffix) for suffix in allowed_suffixes):
                offenders.append(f"{path.relative_to(REPO_ROOT)}: {domain}")
    assert not offenders, "\n".join(offenders)


def test_every_skill_directory_has_a_skill_file() -> None:
    skill_dirs = [p for p in (REPO_ROOT / "skills").iterdir() if p.is_dir()]
    assert skill_dirs
    for skill_dir in skill_dirs:
        assert (skill_dir / "SKILL.md").is_file(), skill_dir


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-v"]))
