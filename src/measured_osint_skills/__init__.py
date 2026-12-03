"""Reusable helpers extracted from a set of measured OSINT skills.

The package ships three focused modules:

``skill_validator``
    Frontmatter, link and hygiene linting for ``SKILL.md`` files, plus generic
    secret/denylist scanning.

``pattern_learner``
    Recover work-email patterns from addresses already on file, with the
    two-corroborating-samples rule that makes the inference honest.

``website_binder``
    Normalise and score phone numbers, apply the two independent keys gate, and
    walk binding strategies in measured order.

Every module is dependency-free (Python standard library only).
"""

from measured_osint_skills.pattern_learner import (
    DomainPattern,
    PatternRecord,
    RecoveryRecord,
    Verdict,
    classify_verdict,
    generate_address,
    is_catch_all,
    learn_domain_patterns,
    match_pattern,
    recover_emails,
)
from measured_osint_skills.skill_validator import (
    Issue,
    lint_skills_dir,
    parse_frontmatter,
    scan_patterns,
    scan_terms,
    validate_skill,
)
from measured_osint_skills.website_binder import (
    DEFAULT_GENERIC,
    TOLL_FREE_AREA_CODES,
    Binding,
    PageEvidence,
    Unbound,
    bind_account,
    distinctive_tokens,
    is_directory_host,
    is_toll_free,
    label_for_strength,
    normalize_phone,
    phone_search_query,
    score_page,
)

__all__ = [
    "DEFAULT_GENERIC",
    "TOLL_FREE_AREA_CODES",
    "Binding",
    "DomainPattern",
    "Issue",
    "PageEvidence",
    "PatternRecord",
    "RecoveryRecord",
    "Unbound",
    "Verdict",
    "bind_account",
    "classify_verdict",
    "distinctive_tokens",
    "generate_address",
    "is_catch_all",
    "is_directory_host",
    "is_toll_free",
    "label_for_strength",
    "learn_domain_patterns",
    "lint_skills_dir",
    "match_pattern",
    "normalize_phone",
    "parse_frontmatter",
    "phone_search_query",
    "recover_emails",
    "scan_patterns",
    "scan_terms",
    "score_page",
    "validate_skill",
]

__version__ = "0.1.0"
