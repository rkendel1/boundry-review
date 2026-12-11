"""Library 2.2.0: public source, release, package, internal use and license terms are different facts.

DX-05 (terms of use stated), DX-10 (contribution path), SE-09 (vulnerability
reporting) and DX-07 (versioned releases) each apply on their own fact, and a
missing LICENSE file is one finding, not three. Public visibility is never
taken as permission to reuse, and a missing LICENSE file alone is not taken as
proof that no terms are stated.
"""

from boundry_review import assessment as asmt
from boundry_review.applicability import parse_context
from boundry_review.engine import Inputs, evaluate
from boundry_review.library import library_path, load_library
from boundry_review.targets import resolve

from conftest import make_repo

LIB21 = load_library(library_path("durable-representation@2.1.0"))
LIB22 = load_library(library_path("durable-representation@2.2.0"))

BASE = {"README.md": "# Tool\n\nUsage: run tool.\n", "tool/main.py": "print('hi')\n",
        "pyproject.toml": "[project]\nname = 'tool'\nversion = '0.1'\n"}


def review(tmp_path, files, context, lib=LIB22, assessments=()):
    t = resolve(str(make_repo(tmp_path / "r", files)), tmp_path / "cache")
    return evaluate(lib, lib.select(["dx", "security"]), t,
                    Inputs(assessments=list(assessments), context=parse_context(context)))


def cls(r, cid):
    o = next(o for o in r["outcomes"] if o["criterion"] == cid)
    return o["class"], o["gap_reason"], o["status"]


def test_public_source_without_a_release_or_license(tmp_path):
    r = review(tmp_path, BASE, ["public_source=true", "public_release=false", "published_package=false"])
    assert cls(r, "DX-05") == ("finding", None, "missing")       # no file, no manifest field, no README mention
    assert cls(r, "DX-10")[:2] == ("gap", "outside_target_scope")  # a platform can supply it
    assert cls(r, "SE-09")[:2] == ("gap", "outside_target_scope")
    assert cls(r, "DX-07")[0] == "not_applicable"                  # nothing is distributed as a release
    # One missing LICENSE file is one finding.
    assert [o["criterion"] for o in r["outcomes"] if o["class"] == "finding"
            and o["criterion"] in ("DX-05", "DX-10", "SE-09")] == ["DX-05"]
    dx05 = next(o for o in r["outcomes"] if o["criterion"] == "DX-05")
    assert "Public visibility is not permission" in LIB22.criterion("DX-05").procedure
    assert any("no line matched" in (e.get("note") or "") for e in dx05["evidence"])  # what was searched


def test_public_package_without_a_public_source_repository(tmp_path):
    r = review(tmp_path, BASE, ["published_package=true", "public_source=false", "public_release=false"])
    assert cls(r, "DX-05")[0] == "finding"      # people receive it, so its terms matter
    assert cls(r, "DX-10")[0] == "not_applicable"
    assert cls(r, "SE-09")[0] == "gap"
    assert cls(r, "DX-07")[0] != "not_applicable"


def test_internal_software(tmp_path):
    r = review(tmp_path, BASE, ["internal_only=true", "public_source=false"])
    for cid in ("DX-05", "DX-07", "DX-10", "SE-09"):
        assert cls(r, cid)[0] == "not_applicable", cid
    # internal_only settles the distribution composites; it does not settle public_source by itself
    # (predicates are immutable once a library uses them), so DX-10 stays unknown until that is declared.
    r = review(tmp_path / "b", BASE, ["internal_only=true"])
    assert cls(r, "DX-05")[0] == "not_applicable" and cls(r, "DX-10")[:2] == ("gap", "applicability_unknown")


def test_explicitly_licensed_public_source(tmp_path):
    r = review(tmp_path, BASE | {"LICENSE": "Apache License 2.0\n"}, ["public_source=true"])
    assert cls(r, "DX-05")[0] == "pass"


def test_a_manifest_license_field_states_terms(tmp_path):
    files = BASE | {"pyproject.toml": "[project]\nname = 'tool'\nversion = '0.1'\nlicense = 'MIT'\n"}
    assert cls(review(tmp_path, files, ["public_source=true"]), "DX-05")[0] == "pass"
    # 2.1.0 looked only for a LICENSE file, and called this 'missing'. Its result is unchanged.
    assert cls(review(tmp_path / "old", files, ["public_source=true"], lib=LIB21), "DX-05") == (
        "finding", None, "missing")


def test_a_readme_mention_is_left_to_judgment_and_an_all_rights_reserved_statement_passes(tmp_path, write_assessment):
    files = BASE | {"README.md": "# Tool\n\nCopyright 2026. All rights reserved.\n"}
    r = review(tmp_path, files, ["public_source=true"])
    assert cls(r, "DX-05")[:2] == ("gap", "insufficient_evidence")   # a mention is not read as terms by a check
    a = write_assessment([{"criterion": "DX-05", "status": "implemented", "confidence": "high", "scope": "complete",
                           "summary": "The README reserves all rights.",
                           "evidence": [{"kind": "document", "locator": "README.md:3",
                                         "excerpt": "Copyright 2026. All rights reserved."}]}])
    r = review(tmp_path / "b", files, ["public_source=true"], assessments=[asmt.load(a)])
    assert cls(r, "DX-05")[0] == "pass"


def test_visibility_unknown_leaves_all_of_them_unknown(tmp_path):
    r = review(tmp_path, BASE, [])
    for cid in ("DX-05", "DX-10", "SE-09"):
        assert cls(r, cid)[:2] == ("gap", "applicability_unknown"), cid


def test_a_readme_that_only_mentions_licenses_does_not_count_as_stating_terms(tmp_path):
    files = BASE | {"README.md": "# Tool\n\nChecks: CI/test/license presence.\n"}
    assert cls(review(tmp_path, files, ["public_source=true"]), "DX-05") == ("finding", None, "missing")
    for line in ("## License", "Licensed under the Apache License 2.0", "License: MIT", "Copyright (c) 2026 X"):
        r = review(tmp_path / str(abs(hash(line))), BASE | {"README.md": f"# Tool\n\n{line}\n"}, ["public_source=true"])
        assert cls(r, "DX-05")[:2] == ("gap", "insufficient_evidence"), line
