"""Offline contract tests for opt-in Forgejo comparison profiles."""

from pathlib import Path
import runpy

import pytest


ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://forge.example.invalid"
PROFILE = {
    "schema_version": 1, "uid": 2101, "controller_uid": 3101,
    "origin": ORIGIN, "account": "reader",
    "repositories": {"example/one": {}, "example/two": {"object_format": "sha256"}},
}


@pytest.fixture(scope="module")
def core():
    return runpy.run_path(str(ROOT / "dot_local/bin/executable_dbsctrctl"))


def test_profile_grants_only_configured_repository_branch_and_format(core):
    parse = core["_forgejo_profile_validate"]
    profile = parse(PROFILE)
    admit = core["_forgejo_profile_admit"]
    common = {k: profile[k] for k in ("uid", "controller_uid", "origin", "account")}
    for repository, fmt in (("example/one", "sha1"), ("example/two", "sha256")):
        exact = {**common, "repository": repository, "branch": "main", "object_format": fmt}
        assert admit(profile, exact)
        for change in ({"repository": "example/other"}, {"branch": "next"},
                       {"object_format": "sha512"}, {"uid": 2102}, {"account": "other"},
                       {"origin": "https://other.example.invalid"}, {"controller_uid": 3102}):
            assert not admit(profile, exact | change)


@pytest.mark.parametrize("change", [
    {"repositories": {}}, {"repositories": {"example/*": {}}},
    {"repositories": {"example/repo": {"branch": "bad..branch"}}},
    {"repositories": {"example/repo": {"token": "dummy"}}},
    {"uid": True}, {"controller_uid": 2101}, {"origin": ORIGIN + "/"},
])
def test_profile_rejects_unsafe_or_ambiguous_input(core, change):
    with pytest.raises(RuntimeError, match="Forgejo profile unavailable"):
        core["_forgejo_profile_validate"](PROFILE | change)


def test_shared_envelope_cannot_be_used_by_legacy_route(core):
    envelope = {"schema_version": 2, "origin": ORIGIN, "account": "reader",
                "role": "read", "expires_at": 2_000_000_000, "token": "inert"}
    identity = {"origin": ORIGIN, "repository": "example/one", "provider": "forgejo"}
    validate = core["_forgejo_envelope_password"]
    assert validate(envelope, identity, "reader", shared=True) == "inert"
    with pytest.raises(ValueError):
        validate(envelope, identity, "reader", shared=False)
    with pytest.raises(ValueError):
        validate(envelope, identity, "other", shared=True)


def test_preview_is_stable_and_changes_only_new_repository_binding(core):
    preview = core["_forgejo_profile_preview"]
    initial = preview(PROFILE)
    changed = preview(PROFILE | {"repositories": {
        **PROFILE["repositories"], "example/third": {}
    }})
    assert initial["key"] == changed["key"]
    assert initial["selection"] == changed["selection"]
    assert initial["instances"].items() <= changed["instances"].items()
    assert len(changed["instances"]) == 3
    assert initial["selection"] == {"uid": 2101, "origin": ORIGIN, "account": "reader"}
    assert all(entry["profile"] == initial["key"] for entry in initial["instances"].values())
    reversed_profile = PROFILE | {"repositories": dict(reversed(list(PROFILE["repositories"].items())))}
    assert list(preview(reversed_profile)["instances"]) == list(initial["instances"])
