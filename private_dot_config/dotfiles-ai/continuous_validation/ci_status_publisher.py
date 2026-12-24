"""Timer-driven pure-stdlib CI status publisher and issue #453 closure engine.

Implements Wave-2 slice ``dagger-ci-publication`` (``DAGGER-CI-CUTOVER-004``):
- Deterministic repository input-closure and plan digest builder over
  ``.github/validation-ownership.json``, check definitions, and toolchain pins.
- Positive ``EquivalenceProof`` construction backed directly by
  ``continuous_validation.ci_decision_records`` without duplicating schemas or
  mutating original ``ImmutableExecution`` records.
- Closed-schema ``CIIdentityConfig`` with strict ``0600`` ``token_file``
  validation and zero ambient-credential fallback.
- Atomic ``0600`` ``PublisherJournal`` supporting coalesced commit/PR/session
  demands, shared on-demand base ``full`` qualification, uncertain-write
  reconciliation across restarts, stale-green supersession at fixed heads,
  actor/lane routing with anti-shopping refusal, and sanitized telemetry.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import ssl
import stat
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Protocol

from . import ci_decision_records as cdr

CONFIG_SCHEMA_VERSION = 1
JOURNAL_SCHEMA_VERSION = 1
DEFAULT_STATUS_CONTEXT = "dotfiles-ci/decision"
DEFAULT_BASE_FULL_CHECK_ID = "dotfiles.full"
DEFAULT_COMPARISON_POLICY = "strict-positive-v1"
DEFAULT_PLATFORM = "linux/arm64"
MAX_TOKEN_BYTES = 8192
MAX_DESCRIPTION_CHARS = 140
DECISION_MARKER_PREFIX = "cv-decision:"

FORGES: frozenset[str] = frozenset({"github", "forgejo"})
PRODUCER_KINDS: frozenset[str] = frozenset(
    {"github_app", "admin_issued_token", "forgejo_machine_account"}
)
GITHUB_PRODUCER_KINDS: frozenset[str] = frozenset({"github_app", "admin_issued_token"})
FORGEJO_PRODUCER_KINDS: frozenset[str] = frozenset({"forgejo_machine_account"})
FULL_REPO_CHECK_IDS: frozenset[str] = frozenset(
    {"full", "dotfiles.full", "dotfiles.syntax", "aggregate"}
)

ALWAYS_BROAD_PATTERNS: tuple[str, ...] = (
    ".github/workflows/**",
    ".github/actions/**",
    "uv.lock",
    "pyproject.toml",
    ".chezmoidata.toml",
    ".chezmoiignore",
    ".chezmoiremove",
    "private_dot_config/dotfiles-ai/continuous_validation/dagger_runtime/pyproject.toml",
    "private_dot_config/dotfiles-ai/continuous_validation/dagger_runtime/uv.lock",
    "tests/ci_shard.py",
    "tests/conftest.py",
    "tests/fixtures/**",
    "tests/benchmarks/**",
)

TELEMETRY_KEYS: tuple[str, ...] = (
    "zero_execution_prs",
    "reused_checks",
    "executed_checks",
    "base_full_runs",
    "superseded_decisions",
    "hosted_fallbacks",
    "uncertain_write_recoveries",
)

_ACTOR_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
_CONTEXT_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./ :-]{0,127}\Z")
_DECISION_MARKER_RE = re.compile(r"(?:^|\s)cv-decision:([0-9a-f]{64})(?:\s|\Z)")
_REPO_RE = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}/[A-Za-z0-9][A-Za-z0-9._-]{0,99}\Z"
)
_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/@-]{0,127}\Z")

_CONFIG_REQUIRED_KEYS: frozenset[str] = frozenset(
    {
        "schema_version",
        "repository",
        "forge",
        "api_base_url",
        "owner_actors",
        "permitted_lanes",
        "producer_binding",
    }
)
_CONFIG_ALLOWED_KEYS: frozenset[str] = _CONFIG_REQUIRED_KEYS | frozenset(
    {
        "status_context",
        "base_full_check_id",
        "token_file",
        "trusted_execution_producers",
        "policy_digest",
        "platform",
    }
)
_PRODUCER_BINDING_REQUIRED_KEYS: frozenset[str] = frozenset({"kind", "producer_id"})
_PRODUCER_BINDING_ALLOWED_KEYS: frozenset[str] = _PRODUCER_BINDING_REQUIRED_KEYS | frozenset(
    {"app_id"}
)
_OWNERSHIP_FIELDS: frozenset[str] = frozenset(
    {"schema_version", "components", "dependencies", "broad_check_ids"}
)


class ConfigError(ValueError):
    """Fail-closed configuration or credential-isolation error (never leaks secrets)."""


class JournalError(ValueError):
    """Fail-closed durable journal validation or storage error."""


class UncertainWriteError(RuntimeError):
    """Raised when a forge status write has an unknown remote outcome."""


class TransportError(RuntimeError):
    """Non-secret forge transport error."""


# ---------------------------------------------------------------------------
# Path matching, ownership validation & #453 input-closure builder
# ---------------------------------------------------------------------------


def _matches_pattern(pattern: str, path: str) -> bool:
    """Segment-aware glob matcher identical to ``.github/continuous_validation.py``."""
    pieces = path.split("/")
    positions: set[int] = {0}
    for segment in pattern.split("/"):
        if segment == "**":
            positions = set(range(min(positions), len(pieces) + 1)) if positions else set()
        else:
            positions = {
                index + 1
                for index in positions
                if index < len(pieces) and fnmatch.fnmatchcase(pieces[index], segment)
            }
    return len(pieces) in positions


def _validate_relative_path(path: Any) -> str:
    if (
        not isinstance(path, str)
        or not 1 <= len(path.encode("utf-8")) <= 512
        or any(ord(ch) < 32 or ord(ch) == 127 for ch in path)
        or any(part in ("", ".", "..") for part in path.split("/"))
    ):
        raise ValueError("invalid_relative_path")
    return path


def _validate_file_map(files: Mapping[str, str], label: str) -> dict[str, str]:
    if not isinstance(files, Mapping):
        raise ValueError(f"invalid_{label}")
    normalized: dict[str, str] = {}
    for raw_path, raw_digest in files.items():
        path = _validate_relative_path(raw_path)
        if not isinstance(raw_digest, str) or not 1 <= len(raw_digest) <= 256:
            raise ValueError(f"invalid_{label}_digest")
        normalized[path] = raw_digest
    return normalized


def _validate_ownership_table(
    ownership_table: Mapping[str, Any], known_check_ids: Collection[str]
) -> dict[str, Any]:
    if (
        not isinstance(ownership_table, Mapping)
        or set(ownership_table.keys()) != _OWNERSHIP_FIELDS
        or ownership_table.get("schema_version") != 1
    ):
        raise ValueError("invalid_ownership_table")
    components = ownership_table["components"]
    dependencies = ownership_table["dependencies"]
    broad_check_ids = ownership_table["broad_check_ids"]
    known = set(known_check_ids)
    if (
        not isinstance(components, list)
        or not 1 <= len(components) <= 1024
        or not isinstance(dependencies, list)
        or not isinstance(broad_check_ids, list)
        or not broad_check_ids
    ):
        raise ValueError("invalid_ownership_table")
    seen_ids: set[str] = set()
    for comp in components:
        if not isinstance(comp, Mapping) or set(comp.keys()) != {
            "id",
            "owned_path_patterns",
            "check_ids",
        }:
            raise ValueError("invalid_ownership_table")
        cid = comp["id"]
        patterns = comp["owned_path_patterns"]
        cids = comp["check_ids"]
        if (
            not isinstance(cid, str)
            or not cid
            or cid in seen_ids
            or not isinstance(patterns, list)
            or not patterns
            or not all(isinstance(p, str) and p for p in patterns)
            or not isinstance(cids, list)
            or not all(isinstance(x, str) and x in known for x in cids)
        ):
            raise ValueError("invalid_ownership_table")
        seen_ids.add(cid)
    for edge in dependencies:
        if (
            not isinstance(edge, Mapping)
            or set(edge.keys()) != {"consumer", "dependency"}
            or edge["consumer"] not in seen_ids
            or edge["dependency"] not in seen_ids
        ):
            raise ValueError("invalid_ownership_table")
    if not all(isinstance(x, str) and x in known for x in broad_check_ids):
        raise ValueError("invalid_ownership_table")
    return {
        "schema_version": 1,
        "components": list(components),
        "dependencies": list(dependencies),
        "broad_check_ids": list(broad_check_ids),
    }


def _extract_test_modules_from_definition(definition: Mapping[str, Any]) -> list[str]:
    modules: list[str] = []
    explicit = definition.get("test_modules")
    if isinstance(explicit, (list, tuple)):
        for item in explicit:
            if isinstance(item, str) and item:
                modules.append(item.split("::", 1)[0])
    extra = definition.get("extra_input_patterns")
    if isinstance(extra, (list, tuple)):
        for item in extra:
            if isinstance(item, str) and item:
                modules.append(item)
    argvs: list[Any] = []
    if isinstance(definition.get("argv"), (list, tuple)):
        argvs.append(definition["argv"])
    config_section = definition.get("configuration")
    if isinstance(config_section, Mapping) and isinstance(
        config_section.get("argv"), (list, tuple)
    ):
        argvs.append(config_section["argv"])
    for argv in argvs:
        for token in argv:
            if isinstance(token, str) and token.startswith("tests/"):
                modules.append(token.split("::", 1)[0])
    return sorted(set(modules))


@dataclass(frozen=True, slots=True)
class CheckClosure:
    """Canonical per-check input closure and plan digests."""

    check_id: str
    definition_digest: str
    input_closure_digest: str
    relevant_base_digest: str
    selection_rules_digest: str
    plan_digest: str
    toolchain_pins_digest: str
    included_paths: tuple[str, ...]
    included_base_paths: tuple[str, ...]
    is_broad: bool

    def to_equivalence_context(
        self,
        *,
        candidate_tree: str,
        candidate_base: str,
        platform: str,
        repository: str | None = None,
        comparison_policy: str | None = None,
        trusted_executor_trusts: Collection[str] | None = None,
    ) -> dict[str, Any]:
        ctx: dict[str, Any] = {
            "check_id": self.check_id,
            "candidate_tree": candidate_tree,
            "candidate_base": candidate_base,
            "input_closure_digest": self.input_closure_digest,
            "relevant_base_digest": self.relevant_base_digest,
            "selection_rules_digest": self.selection_rules_digest,
            "definition_digest": self.definition_digest,
            "plan_digest": self.plan_digest,
            "toolchain_pins_digest": self.toolchain_pins_digest,
            "platform": platform,
        }
        if repository is not None:
            ctx["repository"] = repository
        if comparison_policy is not None:
            ctx["comparison_policy"] = comparison_policy
        if trusted_executor_trusts is not None:
            ctx["trusted_executor_trusts"] = sorted(set(trusted_executor_trusts))
        return ctx


@dataclass(frozen=True, slots=True)
class CheckClosurePlan:
    """Complete deterministic closure plan across all defined checks."""

    selection_rules_digest: str
    toolchain_pins_digest: str
    plan_digest: str
    checks: Mapping[str, CheckClosure]


def compute_check_closure(
    snapshot_files: Mapping[str, str],
    base_files: Mapping[str, str],
    ownership_table: Mapping[str, Any],
    check_definitions: Mapping[str, Mapping[str, Any]],
    toolchain_pins: Mapping[str, Any],
    *,
    always_broad_patterns: Sequence[str] = ALWAYS_BROAD_PATTERNS,
) -> CheckClosurePlan:
    """Compute canonical selection, plan, definition, input-closure and base digests."""
    if not isinstance(check_definitions, Mapping) or not check_definitions:
        raise ValueError("invalid_check_definitions")
    if not isinstance(toolchain_pins, Mapping):
        raise ValueError("invalid_toolchain_pins")

    snap_map = _validate_file_map(snapshot_files, "snapshot_files")
    base_map = _validate_file_map(base_files, "base_files")
    table = _validate_ownership_table(ownership_table, check_definitions.keys())
    broad_patterns = tuple(sorted(set(always_broad_patterns)))

    selection_rules_digest = cdr.record_digest(
        {
            "always_broad_patterns": list(broad_patterns),
            "ownership_table": table,
        }
    )
    toolchain_pins_digest = cdr.record_digest(toolchain_pins)

    definition_digests: dict[str, str] = {}
    for check_id in sorted(check_definitions.keys()):
        defn = check_definitions[check_id]
        if not isinstance(defn, Mapping):
            raise ValueError("invalid_check_definitions")
        definition_digests[check_id] = cdr.record_digest(defn)

    plan_digest = cdr.record_digest(
        {
            "check_definitions": definition_digests,
            "selection_rules_digest": selection_rules_digest,
            "toolchain_pins_digest": toolchain_pins_digest,
        }
    )

    components_by_id: dict[str, Mapping[str, Any]] = {
        comp["id"]: comp for comp in table["components"]
    }
    deps_by_consumer: dict[str, set[str]] = {}
    for edge in table["dependencies"]:
        deps_by_consumer.setdefault(edge["consumer"], set()).add(edge["dependency"])

    owners_by_check: dict[str, list[str]] = {}
    for comp in table["components"]:
        for cid in comp["check_ids"]:
            owners_by_check.setdefault(cid, []).append(comp["id"])

    all_snap_paths = tuple(sorted(snap_map.keys()))
    all_base_paths = tuple(sorted(base_map.keys()))

    closures: dict[str, CheckClosure] = {}
    for check_id in sorted(check_definitions.keys()):
        defn = check_definitions[check_id]
        owning_ids = owners_by_check.get(check_id, [])
        explicit_scope = defn.get("scope")
        is_full_repo = (
            check_id in FULL_REPO_CHECK_IDS
            or explicit_scope in {"full", "broad"}
            or not owning_ids
        )

        if is_full_repo:
            inc_snap = all_snap_paths
            inc_base = all_base_paths
        else:
            # Transitive component dependencies: consumer depends on dependency.
            closure_comps: set[str] = set(owning_ids)
            queue = list(owning_ids)
            while queue:
                current = queue.pop()
                for dep in deps_by_consumer.get(current, ()):
                    if dep not in closure_comps:
                        closure_comps.add(dep)
                        queue.append(dep)

            patterns: list[str] = list(broad_patterns)
            for comp_id in sorted(closure_comps):
                patterns.extend(components_by_id[comp_id]["owned_path_patterns"])
            patterns.extend(_extract_test_modules_from_definition(defn))
            unique_patterns = tuple(sorted(set(patterns)))

            inc_snap = tuple(
                p for p in all_snap_paths if any(_matches_pattern(pat, p) for pat in unique_patterns)
            )
            inc_base = tuple(
                p for p in all_base_paths if any(_matches_pattern(pat, p) for pat in unique_patterns)
            )

        relevant_base_digest = cdr.record_digest(
            {
                "check_id": check_id,
                "base_inputs": {p: base_map[p] for p in inc_base},
            }
        )
        # Commit both candidate snapshot inputs AND relevant_base_digest inside
        # input_closure_digest so any relevant base change breaks equivalence
        # even when snapshot_files carry identical final bytes.
        input_closure_digest = cdr.record_digest(
            {
                "check_id": check_id,
                "relevant_base_digest": relevant_base_digest,
                "snapshot_inputs": {p: snap_map[p] for p in inc_snap},
            }
        )
        closures[check_id] = CheckClosure(
            check_id=check_id,
            definition_digest=definition_digests[check_id],
            input_closure_digest=input_closure_digest,
            relevant_base_digest=relevant_base_digest,
            selection_rules_digest=selection_rules_digest,
            plan_digest=plan_digest,
            toolchain_pins_digest=toolchain_pins_digest,
            included_paths=inc_snap,
            included_base_paths=inc_base,
            is_broad=is_full_repo,
        )

    return CheckClosurePlan(
        selection_rules_digest=selection_rules_digest,
        toolchain_pins_digest=toolchain_pins_digest,
        plan_digest=plan_digest,
        checks=MappingProxyType(closures),
    )


def select_required_checks(
    changed_paths: Sequence[str],
    ownership_table: Mapping[str, Any],
    check_definitions: Mapping[str, Mapping[str, Any]],
    *,
    always_broad_patterns: Sequence[str] = ALWAYS_BROAD_PATTERNS,
) -> tuple[tuple[str, ...], str]:
    """Resolve current required checks from changed paths and ownership table."""
    table = _validate_ownership_table(ownership_table, check_definitions.keys())
    order = list(check_definitions.keys())
    normalized_changed = [_validate_relative_path(p) for p in changed_paths]
    if not normalized_changed:
        broad_set = set(table["broad_check_ids"])
        return tuple(cid for cid in order if cid in broad_set), "broad"

    owned: set[str] = set()
    broad = False
    for path in normalized_changed:
        owners = {
            comp["id"]
            for comp in table["components"]
            if any(_matches_pattern(pat, path) for pat in comp["owned_path_patterns"])
        }
        if not owners or any(_matches_pattern(pat, path) for pat in always_broad_patterns):
            broad = True
        owned |= owners

    consumers_by_dep: dict[str, set[str]] = {}
    for edge in table["dependencies"]:
        consumers_by_dep.setdefault(edge["dependency"], set()).add(edge["consumer"])
    pending = list(owned)
    while pending:
        dep_id = pending.pop()
        for consumer_id in consumers_by_dep.get(dep_id, ()):
            if consumer_id not in owned:
                owned.add(consumer_id)
                pending.append(consumer_id)

    if broad or not owned:
        chosen = set(table["broad_check_ids"])
        basis = "broad"
    else:
        chosen = {
            cid
            for comp in table["components"]
            if comp["id"] in owned
            for cid in comp["check_ids"]
        }
        if not chosen:
            chosen = set(table["broad_check_ids"])
            basis = "broad"
        else:
            basis = "affected"

    selected = tuple(cid for cid in order if cid in chosen)
    return selected, basis


def build_equivalence_proof(
    execution: cdr.ImmutableExecution,
    closure: CheckClosure,
    *,
    candidate_tree: str,
    candidate_base: str,
    platform: str,
    trusted_producers: Collection[str],
    trusted_executor_trusts: Collection[str] | None = None,
    comparison_policy: str = DEFAULT_COMPARISON_POLICY,
) -> cdr.EquivalenceProof:
    """Build and positively verify an ``EquivalenceProof`` without mutating ``execution``."""
    exec_rec = cdr.validate_immutable_execution(execution)
    proof = cdr.EquivalenceProof(
        execution_digest=exec_rec.digest(),
        check_id=closure.check_id,
        candidate_tree=candidate_tree,
        candidate_base=candidate_base,
        input_closure_digest=closure.input_closure_digest,
        relevant_base_digest=closure.relevant_base_digest,
        selection_rules_digest=closure.selection_rules_digest,
        definition_digest=closure.definition_digest,
        plan_digest=closure.plan_digest,
        toolchain_pins_digest=closure.toolchain_pins_digest,
        platform=platform,
        comparison_policy=comparison_policy,
    )
    ctx = closure.to_equivalence_context(
        candidate_tree=candidate_tree,
        candidate_base=candidate_base,
        platform=platform,
        repository=exec_rec.repository,
        comparison_policy=comparison_policy,
        trusted_executor_trusts=trusted_executor_trusts,
    )
    cdr.verify_equivalence_proof(
        exec_rec,
        proof,
        candidate_context=ctx,
        trusted_producers=trusted_producers,
    )
    return proof


# ---------------------------------------------------------------------------
# CI Identity & Credential Isolation
# ---------------------------------------------------------------------------


def _validate_token_file_stat(st: os.stat_result) -> None:
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        raise ConfigError("token_file_invalid")
    if st.st_uid != os.getuid():
        raise ConfigError("token_file_owner")
    if st.st_mode & 0o077:
        raise ConfigError("token_file_permissions")
    if st.st_size < 1 or st.st_size > MAX_TOKEN_BYTES:
        raise ConfigError("token_file_invalid")


def _validate_token_file_path(raw_path: Any) -> str:
    if not isinstance(raw_path, str) or not raw_path or "\0" in raw_path:
        raise ConfigError("token_file_invalid")
    path = Path(raw_path)
    try:
        st = os.lstat(path)
    except OSError:
        raise ConfigError("token_file_invalid") from None
    if stat.S_ISLNK(st.st_mode):
        raise ConfigError("token_file_invalid")
    _validate_token_file_stat(st)
    return str(path)


def _validate_api_base_url(value: Any) -> str:
    if not isinstance(value, str) or not 1 <= len(value) <= 512:
        raise ConfigError("invalid_api_base_url")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ConfigError("invalid_api_base_url")
    parsed = urllib.parse.urlsplit(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ConfigError("invalid_api_base_url")
    return value.rstrip("/")


@dataclass(frozen=True, slots=True)
class ProducerBinding:
    """Registered CI identity binding for forge status verification."""

    kind: str
    producer_id: str
    app_id: int | None = None

    def matches_status(self, status: CommitStatusRecord) -> bool:
        if status.producer_id != self.producer_id:
            return False
        if self.app_id is not None and status.app_id != self.app_id:
            return False
        return True

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"kind": self.kind, "producer_id": self.producer_id}
        if self.app_id is not None:
            data["app_id"] = self.app_id
        return data


@dataclass(frozen=True, slots=True)
class CIIdentityConfig:
    """Closed-schema CI identity & credential isolation configuration."""

    schema_version: int
    repository: str
    forge: str
    api_base_url: str
    owner_actors: tuple[str, ...]
    permitted_lanes: frozenset[str]
    producer_binding: ProducerBinding
    status_context: str = DEFAULT_STATUS_CONTEXT
    base_full_check_id: str = DEFAULT_BASE_FULL_CHECK_ID
    token_file: str | None = None
    trusted_execution_producers: tuple[str, ...] | None = None
    policy_digest: str | None = None
    platform: str = DEFAULT_PLATFORM

    def __post_init__(self) -> None:
        if type(self.schema_version) is not int or self.schema_version != CONFIG_SCHEMA_VERSION:
            raise ConfigError("unsupported_config_schema")
        if (
            not isinstance(self.repository, str)
            or ".." in self.repository
            or _REPO_RE.fullmatch(self.repository) is None
        ):
            raise ConfigError("invalid_repository")
        if self.forge not in FORGES:
            raise ConfigError("invalid_forge")
        clean_url = _validate_api_base_url(self.api_base_url)
        object.__setattr__(self, "api_base_url", clean_url)

        if not self.owner_actors or len(set(self.owner_actors)) != len(self.owner_actors):
            raise ConfigError("invalid_owner_actors")
        for actor in self.owner_actors:
            if not isinstance(actor, str) or _ACTOR_RE.fullmatch(actor) is None:
                raise ConfigError("invalid_owner_actors")

        if not self.permitted_lanes or not self.permitted_lanes <= cdr.EXECUTOR_TRUST_LEVELS:
            raise ConfigError("invalid_permitted_lanes")

        if self.producer_binding.kind not in PRODUCER_KINDS:
            raise ConfigError("invalid_producer_binding")
        if self.forge == "github" and self.producer_binding.kind not in GITHUB_PRODUCER_KINDS:
            raise ConfigError("invalid_producer_binding")
        if self.forge == "forgejo" and self.producer_binding.kind not in FORGEJO_PRODUCER_KINDS:
            raise ConfigError("invalid_producer_binding")
        if (
            not isinstance(self.producer_binding.producer_id, str)
            or ".." in self.producer_binding.producer_id
            or _ID_RE.fullmatch(self.producer_binding.producer_id) is None
        ):
            raise ConfigError("invalid_producer_binding")
        if self.producer_binding.app_id is not None and (
            type(self.producer_binding.app_id) is not int or self.producer_binding.app_id < 1
        ):
            raise ConfigError("invalid_producer_binding")

        if (
            not isinstance(self.status_context, str)
            or _CONTEXT_RE.fullmatch(self.status_context) is None
        ):
            raise ConfigError("invalid_status_context")
        if (
            not isinstance(self.base_full_check_id, str)
            or ".." in self.base_full_check_id
            or _ID_RE.fullmatch(self.base_full_check_id) is None
        ):
            raise ConfigError("invalid_base_full_check_id")
        if self.platform not in cdr.PLATFORMS:
            raise ConfigError("invalid_platform")

        if self.token_file is not None:
            validated_token_path = _validate_token_file_path(self.token_file)
            object.__setattr__(self, "token_file", validated_token_path)

        if self.trusted_execution_producers is not None:
            if not self.trusted_execution_producers:
                raise ConfigError("invalid_trusted_execution_producers")
            for prod in self.trusted_execution_producers:
                if not isinstance(prod, str) or ".." in prod or _ID_RE.fullmatch(prod) is None:
                    raise ConfigError("invalid_trusted_execution_producers")

        if self.policy_digest is not None and (
            not isinstance(self.policy_digest, str)
            or re.fullmatch(r"[0-9a-f]{64}\Z", self.policy_digest) is None
        ):
            raise ConfigError("invalid_policy_digest")

    @property
    def trusted_producers(self) -> tuple[str, ...]:
        if self.trusted_execution_producers is not None:
            return tuple(
                sorted(set(self.trusted_execution_producers) | {self.producer_binding.producer_id})
            )
        return (self.producer_binding.producer_id,)

    def effective_policy_digest(self) -> str:
        if self.policy_digest is not None:
            return self.policy_digest
        return cdr.record_digest(
            {
                "schema_version": self.schema_version,
                "repository": self.repository,
                "forge": self.forge,
                "owner_actors": sorted(self.owner_actors),
                "permitted_lanes": sorted(self.permitted_lanes),
                "producer_binding": self.producer_binding.to_dict(),
                "status_context": self.status_context,
                "base_full_check_id": self.base_full_check_id,
                "trusted_producers": list(self.trusted_producers),
            }
        )

    def load_token(self) -> str | None:
        """Read token strictly from ``token_file``; never consults ambient env or gh config."""
        if self.token_file is None:
            return None
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(self.token_file, flags)
        except OSError:
            raise ConfigError("token_file_invalid") from None
        try:
            st = os.fstat(fd)
            _validate_token_file_stat(st)
            with os.fdopen(fd, "rb") as stream:
                raw = stream.read(MAX_TOKEN_BYTES + 1)
        except ConfigError:
            raise
        except OSError:
            raise ConfigError("token_file_invalid") from None
        if len(raw) > MAX_TOKEN_BYTES:
            raise ConfigError("token_file_invalid")
        try:
            text = raw.decode("utf-8")
        except UnicodeError:
            raise ConfigError("token_file_invalid") from None
        token = text.rstrip("\r\n")
        if not token or any(ch in token for ch in ("\r", "\n", "\0")):
            raise ConfigError("token_file_invalid")
        return token

    def to_sanitized_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "repository": self.repository,
            "forge": self.forge,
            "owner_actors": list(self.owner_actors),
            "permitted_lanes": sorted(self.permitted_lanes),
            "producer_binding": self.producer_binding.to_dict(),
            "status_context": self.status_context,
            "base_full_check_id": self.base_full_check_id,
            "token_configured": self.token_file is not None,
            "platform": self.platform,
        }

    def __repr__(self) -> str:
        return (
            f"CIIdentityConfig(repository={self.repository!r}, forge={self.forge!r}, "
            f"status_context={self.status_context!r}, token_configured={self.token_file is not None})"
        )

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> CIIdentityConfig:
        if not isinstance(data, Mapping):
            raise ConfigError("invalid_config_schema")
        keys = set(data.keys())
        if not _CONFIG_REQUIRED_KEYS <= keys or keys - _CONFIG_ALLOWED_KEYS:
            raise ConfigError("invalid_config_schema")

        raw_actors = data["owner_actors"]
        if not isinstance(raw_actors, (list, tuple)):
            raise ConfigError("invalid_owner_actors")
        raw_lanes = data["permitted_lanes"]
        if isinstance(raw_lanes, (str, bytes, bytearray)) or not isinstance(
            raw_lanes, (list, tuple, set, frozenset)
        ):
            raise ConfigError("invalid_permitted_lanes")
        if not all(isinstance(lane, str) for lane in raw_lanes):
            raise ConfigError("invalid_permitted_lanes")

        raw_pb = data["producer_binding"]
        if not isinstance(raw_pb, Mapping):
            raise ConfigError("invalid_producer_binding")
        pb_keys = set(raw_pb.keys())
        if not _PRODUCER_BINDING_REQUIRED_KEYS <= pb_keys or pb_keys - _PRODUCER_BINDING_ALLOWED_KEYS:
            raise ConfigError("invalid_producer_binding")
        pb = ProducerBinding(
            kind=raw_pb["kind"],
            producer_id=raw_pb["producer_id"],
            app_id=raw_pb.get("app_id"),
        )

        raw_trusted = data.get("trusted_execution_producers")
        trusted_tuple: tuple[str, ...] | None = None
        if raw_trusted is not None:
            if not isinstance(raw_trusted, (list, tuple)):
                raise ConfigError("invalid_trusted_execution_producers")
            trusted_tuple = tuple(raw_trusted)

        return cls(
            schema_version=data["schema_version"],
            repository=data["repository"],
            forge=data["forge"],
            api_base_url=data["api_base_url"],
            owner_actors=tuple(raw_actors),
            permitted_lanes=frozenset(raw_lanes),
            producer_binding=pb,
            status_context=data.get("status_context", DEFAULT_STATUS_CONTEXT),
            base_full_check_id=data.get("base_full_check_id", DEFAULT_BASE_FULL_CHECK_ID),
            token_file=data.get("token_file"),
            trusted_execution_producers=trusted_tuple,
            policy_digest=data.get("policy_digest"),
            platform=data.get("platform", DEFAULT_PLATFORM),
        )

    @classmethod
    def from_file(cls, path: str | Path) -> CIIdentityConfig:
        try:
            raw = Path(path).read_bytes()
        except OSError:
            raise ConfigError("config_unreadable") from None
        try:
            parsed = cdr.parse_json_record(raw)
        except cdr.DecisionRefused:
            raise ConfigError("invalid_config_schema") from None
        return cls.from_dict(parsed)


# ---------------------------------------------------------------------------
# Forge Transport Protocol, Urllib HTTPS client, and In-Memory fixture
# ---------------------------------------------------------------------------


def extract_decision_digest(description: str) -> str | None:
    """Extract canonical 64-hex decision digest from a forge status description."""
    if not isinstance(description, str):
        return None
    match = _DECISION_MARKER_RE.search(description)
    return match.group(1) if match is not None else None


def format_status_description(summary: str, decision_digest: str | None = None) -> str:
    clean = " ".join(summary.split())
    if decision_digest is not None:
        prefix = f"{DECISION_MARKER_PREFIX}{decision_digest}"
        text = f"{prefix} {clean}" if clean else prefix
    else:
        text = clean
    return text[:MAX_DESCRIPTION_CHARS]


@dataclass(frozen=True, slots=True)
class PullRequestCandidate:
    """Candidate PR descriptor returned by ``ForgeTransport.list_open_pulls``."""

    number: int
    actor: str
    is_fork: bool
    target_ref: str
    base_commit: str
    head_commit: str
    tested_commit: str
    tested_tree: str
    ordered_parents: tuple[str, ...]
    authority_binding: Mapping[str, Any]
    attempt: int = 1
    changed_paths: tuple[str, ...] | None = None
    snapshot_files: Mapping[str, str] | None = None
    base_files: Mapping[str, str] | None = None
    local_execution_available: bool = True
    local_ownership_settled: bool = True

    def freshness_tuple(self) -> tuple[Any, ...]:
        return (
            self.number,
            self.target_ref,
            self.base_commit,
            self.head_commit,
            self.tested_commit,
            self.tested_tree,
            tuple(self.ordered_parents),
            dict(self.authority_binding),
            self.attempt,
        )


@dataclass(frozen=True, slots=True)
class CommitStatusRecord:
    """Observed commit status returned by ``ForgeTransport.read_commit_statuses``."""

    context: str
    state: str
    producer_id: str
    app_id: int | None
    decision_digest: str | None
    description: str


@dataclass(frozen=True, slots=True)
class StatusPayload:
    """Outgoing commit status publication payload."""

    context: str
    state: str
    description: str
    decision_digest: str | None = None
    target_url: str | None = None


class ForgeTransport(Protocol):
    """Abstract forge transport supporting GitHub, Forgejo, and test fixtures."""

    def list_open_pulls(self, repository: str) -> Sequence[PullRequestCandidate]: ...

    def read_commit_statuses(
        self, repository: str, commit_sha: str
    ) -> Sequence[CommitStatusRecord]: ...

    def create_commit_status(
        self, repository: str, commit_sha: str, payload: StatusPayload
    ) -> CommitStatusRecord: ...


class UrllibForgeTransport:
    """Pure-stdlib HTTPS ``urllib.request`` transport for GitHub and Forgejo."""

    def __init__(
        self,
        config: CIIdentityConfig,
        *,
        timeout: float = 15.0,
        opener: Callable[..., Any] | None = None,
    ) -> None:
        self._config = config
        self._timeout = timeout
        self._opener = opener
        self._ssl_context = ssl.create_default_context()

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json"
            if self._config.forge == "github"
            else "application/json",
            "User-Agent": "dotfiles-ci-status-publisher/1",
        }
        token = self._config.load_token()
        if token is not None:
            scheme = "Bearer" if self._config.forge == "github" else "token"
            headers["Authorization"] = f"{scheme} {token}"
        return headers

    def _endpoint(self, suffix: str) -> str:
        base = self._config.api_base_url
        if self._config.forge == "forgejo" and not base.endswith("/api/v1"):
            return f"{base}/api/v1{suffix}"
        return f"{base}{suffix}"

    def _open(self, request: urllib.request.Request) -> Any:
        if self._opener is not None:
            return self._opener(request, timeout=self._timeout)
        return urllib.request.urlopen(request, timeout=self._timeout, context=self._ssl_context)

    def _request_json(
        self,
        method: str,
        suffix: str,
        body: Mapping[str, Any] | None = None,
        *,
        is_write: bool = False,
    ) -> Any:
        url = self._endpoint(suffix)
        headers = self._headers()
        data: bytes | None = None
        if body is not None:
            data = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self._open(req) as resp:
                raw = resp.read(cdr.MAX_RECORD_BYTES + 1)
        except urllib.error.HTTPError as exc:
            code = getattr(exc, "code", 0)
            if is_write and (code >= 500 or code == 408 or code == 429):
                raise UncertainWriteError(f"forge_write_uncertain_http_{code}") from None
            raise TransportError(f"forge_http_error_{code}") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            if is_write:
                raise UncertainWriteError("forge_write_uncertain_network") from None
            raise TransportError("forge_network_error") from None

        if len(raw) > cdr.MAX_RECORD_BYTES:
            if is_write:
                raise UncertainWriteError("forge_write_uncertain_response_limit")
            raise TransportError("forge_response_limit")
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeError, ValueError):
            if is_write:
                raise UncertainWriteError("forge_write_uncertain_json") from None
            raise TransportError("forge_invalid_json") from None

    def list_open_pulls(self, repository: str) -> list[PullRequestCandidate]:
        query = "state=open&per_page=100" if self._config.forge == "github" else "state=open&limit=50"
        raw_items = self._request_json("GET", f"/repos/{repository}/pulls?{query}")
        if not isinstance(raw_items, list):
            raise TransportError("forge_invalid_pulls_payload")
        pulls: list[PullRequestCandidate] = []
        for item in raw_items:
            if not isinstance(item, Mapping):
                continue
            head = item.get("head") or {}
            base = item.get("base") or {}
            user = item.get("user") or {}
            base_sha = str(base.get("sha", ""))
            head_sha = str(head.get("sha", ""))
            merge_sha = str(item.get("merge_commit_sha") or head_sha)
            head_repo = (head.get("repo") or {}).get("full_name")
            base_repo = (base.get("repo") or {}).get("full_name") or repository
            is_fork = bool(head_repo is not None and head_repo != base_repo)
            target_branch = str(base.get("ref") or "main")
            target_ref = (
                target_branch
                if target_branch.startswith("refs/")
                else f"refs/heads/{target_branch}"
            )
            number = int(item["number"])
            parents = (base_sha, head_sha) if merge_sha != head_sha else (head_sha,)
            pulls.append(
                PullRequestCandidate(
                    number=number,
                    actor=str(user.get("login", "")),
                    is_fork=is_fork,
                    target_ref=target_ref,
                    base_commit=base_sha,
                    head_commit=head_sha,
                    tested_commit=merge_sha,
                    tested_tree=str(item.get("tested_tree") or head_sha),
                    ordered_parents=parents,
                    authority_binding={"kind": "ticket", "id": f"PR-{number}", "generation": 1},
                    attempt=1,
                )
            )
        return pulls

    def read_commit_statuses(
        self, repository: str, commit_sha: str
    ) -> list[CommitStatusRecord]:
        raw_items = self._request_json(
            "GET", f"/repos/{repository}/commits/{commit_sha}/statuses"
        )
        if not isinstance(raw_items, list):
            raise TransportError("forge_invalid_statuses_payload")
        # GitHub returns newest first; normalize oldest-to-newest so [-1] is latest.
        records: list[CommitStatusRecord] = []
        for item in reversed(raw_items):
            if not isinstance(item, Mapping):
                continue
            description = str(item.get("description") or "")
            app = item.get("app") or {}
            creator = item.get("creator") or {}
            app_id_raw = app.get("id")
            app_id = app_id_raw if type(app_id_raw) is int else None
            producer_id = str(
                item.get("producer_id")
                or (f"github-app:{app['slug']}" if isinstance(app.get("slug"), str) else "")
                or creator.get("login")
                or ""
            )
            records.append(
                CommitStatusRecord(
                    context=str(item.get("context") or ""),
                    state=str(item.get("state") or item.get("status") or ""),
                    producer_id=producer_id,
                    app_id=app_id,
                    decision_digest=extract_decision_digest(description),
                    description=description,
                )
            )
        return records

    def create_commit_status(
        self, repository: str, commit_sha: str, payload: StatusPayload
    ) -> CommitStatusRecord:
        body: dict[str, Any] = {
            "state": payload.state,
            "context": payload.context,
            "description": payload.description[:MAX_DESCRIPTION_CHARS],
        }
        if payload.target_url is not None:
            body["target_url"] = payload.target_url
        response = self._request_json(
            "POST", f"/repos/{repository}/statuses/{commit_sha}", body=body, is_write=True
        )
        description = (
            str(response.get("description") or payload.description)
            if isinstance(response, Mapping)
            else payload.description
        )
        return CommitStatusRecord(
            context=payload.context,
            state=payload.state,
            producer_id=self._config.producer_binding.producer_id,
            app_id=self._config.producer_binding.app_id,
            decision_digest=payload.decision_digest or extract_decision_digest(description),
            description=description,
        )


class InMemoryForgeTransport:
    """Deterministic in-memory ``ForgeTransport`` for tests and offline dry-runs."""

    def __init__(
        self,
        *,
        producer_id: str = "github-app:dotfiles-ci",
        app_id: int | None = 424242,
        fail_next_write: str | None = None,
    ) -> None:
        self.producer_id = producer_id
        self.app_id = app_id
        self._pulls: dict[str, list[PullRequestCandidate]] = {}
        self._queued_pulls: dict[str, list[list[PullRequestCandidate]]] = {}
        self._statuses: dict[tuple[str, str], list[CommitStatusRecord]] = {}
        self.write_log: list[dict[str, Any]] = []
        self._fail_next_write: str | None = fail_next_write

    def set_open_pulls(
        self, repository: str, pulls: Sequence[PullRequestCandidate]
    ) -> None:
        self._pulls[repository] = list(pulls)

    def queue_next_pulls(
        self, repository: str, pulls: Sequence[PullRequestCandidate]
    ) -> None:
        """Schedule a pull-list snapshot to be returned on a subsequent poll (e.g. freshness check)."""
        self._queued_pulls.setdefault(repository, []).append(list(pulls))

    def list_open_pulls(self, repository: str) -> list[PullRequestCandidate]:
        queued = self._queued_pulls.get(repository)
        if queued:
            # First call uses current pulls; replace after returning current so the
            # *next* call observes the queued mutation.
            current = list(self._pulls.get(repository, []))
            self._pulls[repository] = queued.pop(0)
            return current
        return list(self._pulls.get(repository, []))

    def read_commit_statuses(
        self, repository: str, commit_sha: str
    ) -> list[CommitStatusRecord]:
        return list(self._statuses.get((repository, commit_sha), []))

    def create_commit_status(
        self, repository: str, commit_sha: str, payload: StatusPayload
    ) -> CommitStatusRecord:
        self.write_log.append(
            {
                "repository": repository,
                "commit_sha": commit_sha,
                "context": payload.context,
                "state": payload.state,
                "decision_digest": payload.decision_digest,
                "description": payload.description,
            }
        )
        record = CommitStatusRecord(
            context=payload.context,
            state=payload.state,
            producer_id=self.producer_id,
            app_id=self.app_id,
            decision_digest=payload.decision_digest
            or extract_decision_digest(payload.description),
            description=payload.description,
        )
        mode = self._fail_next_write
        if mode is not None:
            self._fail_next_write = None
            if mode == "landed_then_uncertain":
                self._statuses.setdefault((repository, commit_sha), []).append(record)
                raise UncertainWriteError("simulated_landed_then_uncertain")
            if mode == "dropped_uncertain":
                raise UncertainWriteError("simulated_dropped_uncertain")
            raise UncertainWriteError(f"simulated_uncertain:{mode}")
        self._statuses.setdefault((repository, commit_sha), []).append(record)
        return record


# ---------------------------------------------------------------------------
# Durable Atomic 0600 Publisher Journal
# ---------------------------------------------------------------------------


def _default_telemetry() -> dict[str, int]:
    return {key: 0 for key in TELEMETRY_KEYS}


def demand_key_for(
    *,
    tested_tree: str,
    check_id: str,
    input_closure_digest: str,
    definition_digest: str,
    toolchain_pins_digest: str,
    platform: str,
    lane: str,
) -> str:
    """Canonical coalescing key for equivalent commit/PR/session check demands."""
    return cdr.record_digest(
        {
            "tested_tree": tested_tree,
            "check_id": check_id,
            "input_closure_digest": input_closure_digest,
            "definition_digest": definition_digest,
            "toolchain_pins_digest": toolchain_pins_digest,
            "platform": platform,
            "lane": lane,
        }
    )


def base_full_demand_key_for(*, base_commit: str, plan_digest: str) -> str:
    """Canonical key for one shared on-demand base ``full`` run per ``(base_commit, plan_digest)``."""
    return cdr.record_digest({"base_commit": base_commit, "plan_digest": plan_digest})


class PublisherJournal:
    """Durable atomic ``0600`` JSON store for executions, proofs, demands, and telemetry."""

    def __init__(self, path: str | Path, data: Mapping[str, Any] | None = None) -> None:
        self.path = Path(path)
        payload = dict(data) if data is not None else {}
        self.executions: dict[str, dict[str, Any]] = dict(payload.get("executions", {}))
        self.execution_order: list[str] = list(payload.get("execution_order", []))
        self.equivalence_proofs: dict[str, dict[str, Any]] = dict(
            payload.get("equivalence_proofs", {})
        )
        self.decisions_by_digest: dict[str, dict[str, Any]] = dict(
            payload.get("decisions_by_digest", {})
        )
        self.candidate_states: dict[str, dict[str, Any]] = dict(
            payload.get("candidate_states", {})
        )
        self.head_states: dict[str, dict[str, Any]] = dict(payload.get("head_states", {}))
        self.check_demands: dict[str, dict[str, Any]] = dict(
            payload.get("check_demands", {})
        )
        self.base_full_demands: dict[str, dict[str, Any]] = dict(
            payload.get("base_full_demands", {})
        )
        self.uncertain_writes: dict[str, dict[str, Any]] = dict(
            payload.get("uncertain_writes", {})
        )
        self.counted_decisions: list[str] = list(payload.get("counted_decisions", []))
        self.candidate_demands_created: dict[str, list[str]] = {
            k: list(v) for k, v in payload.get("candidate_demands_created", {}).items()
        }
        telemetry = _default_telemetry()
        raw_telemetry = payload.get("telemetry", {})
        if isinstance(raw_telemetry, Mapping):
            for key in TELEMETRY_KEYS:
                val = raw_telemetry.get(key, 0)
                if type(val) is not int or val < 0:
                    raise JournalError("invalid_journal_telemetry")
                telemetry[key] = val
        self.telemetry: dict[str, int] = telemetry

    @classmethod
    def load(cls, path: str | Path) -> PublisherJournal:
        target = Path(path)
        if not os.path.lexists(target):
            return cls(target)
        try:
            st = os.lstat(target)
        except OSError:
            raise JournalError("journal_unreadable") from None
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
            raise JournalError("journal_invalid_file")
        if st.st_uid != os.getuid() or (st.st_mode & 0o077):
            raise JournalError("journal_permissions")
        try:
            raw = target.read_bytes()
        except OSError:
            raise JournalError("journal_unreadable") from None
        try:
            parsed = cdr.parse_json_record(raw, max_bytes=16 * 1024 * 1024)
        except cdr.DecisionRefused:
            raise JournalError("journal_corrupt_json") from None
        if parsed.get("schema_version") != JOURNAL_SCHEMA_VERSION:
            raise JournalError("journal_unsupported_schema")
        return cls(target, parsed)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": JOURNAL_SCHEMA_VERSION,
            "executions": self.executions,
            "execution_order": self.execution_order,
            "equivalence_proofs": self.equivalence_proofs,
            "decisions_by_digest": self.decisions_by_digest,
            "candidate_states": self.candidate_states,
            "head_states": self.head_states,
            "check_demands": self.check_demands,
            "base_full_demands": self.base_full_demands,
            "uncertain_writes": self.uncertain_writes,
            "counted_decisions": self.counted_decisions,
            "candidate_demands_created": self.candidate_demands_created,
            "telemetry": dict(self.telemetry),
        }

    def save(self) -> None:
        target = self.path
        if os.path.lexists(target) and target.is_symlink():
            raise JournalError("journal_invalid_file")
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        encoded = (
            json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
            + "\n"
        ).encode("utf-8")
        fd, tmp_name = tempfile.mkstemp(
            dir=target.parent, prefix=".cv-journal-", suffix=".tmp"
        )
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp_name, target)
        finally:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass

    def record_execution(self, execution: cdr.ImmutableExecution | Mapping[str, Any]) -> str:
        """Persist an ``ImmutableExecution`` by digest without ever mutating prior records."""
        rec = cdr.validate_immutable_execution(execution)
        digest = rec.digest()
        plain = rec.to_dict()
        if digest in self.executions:
            if self.executions[digest] != plain:
                raise JournalError("immutable_execution_collision")
            return digest
        self.executions[digest] = plain
        self.execution_order.append(digest)
        self.save()
        return digest

    def record_equivalence_proof(self, proof: cdr.EquivalenceProof | Mapping[str, Any]) -> str:
        rec = cdr.validate_equivalence_proof(proof)
        digest = rec.digest()
        if digest not in self.equivalence_proofs:
            self.equivalence_proofs[digest] = rec.to_dict()
            self.save()
        return digest

    def record_decision(self, decision: cdr.FreshDecision | Mapping[str, Any]) -> str:
        rec = cdr.validate_fresh_decision(decision)
        digest = rec.digest()
        if digest not in self.decisions_by_digest:
            self.decisions_by_digest[digest] = rec.to_dict()
            self.save()
        return digest

    def enqueue_or_join_check_demand(
        self,
        *,
        tested_tree: str,
        check_id: str,
        closure: CheckClosure,
        platform: str,
        lane: str,
        requester: str,
        attempt: int = 1,
        is_hosted_fallback: bool = False,
    ) -> tuple[dict[str, Any], bool]:
        """Coalesce equivalent commit/PR/session requests without cancelling running work."""
        key = demand_key_for(
            tested_tree=tested_tree,
            check_id=check_id,
            input_closure_digest=closure.input_closure_digest,
            definition_digest=closure.definition_digest,
            toolchain_pins_digest=closure.toolchain_pins_digest,
            platform=platform,
            lane=lane,
        )
        existing = self.check_demands.get(key)
        if existing is not None and existing.get("status") in {"queued", "running"}:
            observers = set(existing.get("observers", []))
            if requester not in observers:
                observers.add(requester)
                existing["observers"] = sorted(observers)
                self.save()
            return dict(existing), True

        demand: dict[str, Any] = {
            "demand_key": key,
            "tested_tree": tested_tree,
            "check_id": check_id,
            "input_closure_digest": closure.input_closure_digest,
            "definition_digest": closure.definition_digest,
            "toolchain_pins_digest": closure.toolchain_pins_digest,
            "platform": platform,
            "lane": lane,
            "attempt": attempt,
            "status": "queued",
            "observers": [requester],
        }
        self.check_demands[key] = demand
        self.telemetry["executed_checks"] += 1
        if is_hosted_fallback:
            self.telemetry["hosted_fallbacks"] += 1
        self.save()
        return dict(demand), False

    def enqueue_or_join_base_full_demand(
        self, *, base_commit: str, plan_digest: str, pr_number: int
    ) -> tuple[dict[str, Any], bool]:
        """Share one on-demand base ``full`` run across waiting PRs on ``(base_commit, plan_digest)``."""
        key = base_full_demand_key_for(base_commit=base_commit, plan_digest=plan_digest)
        existing = self.base_full_demands.get(key)
        if existing is not None and existing.get("status") in {"queued", "running"}:
            waiting = set(existing.get("waiting_prs", []))
            if pr_number not in waiting:
                waiting.add(pr_number)
                existing["waiting_prs"] = sorted(waiting)
                self.save()
            return dict(existing), True

        demand: dict[str, Any] = {
            "demand_key": key,
            "base_commit": base_commit,
            "plan_digest": plan_digest,
            "status": "queued",
            "waiting_prs": [pr_number],
        }
        self.base_full_demands[key] = demand
        self.telemetry["base_full_runs"] += 1
        self.save()
        return dict(demand), False


# ---------------------------------------------------------------------------
# StatusPublisher: Polling, Base Qualification, Reuse, Routing, Reconciliation
# ---------------------------------------------------------------------------


SnapshotProvider = Callable[
    [PullRequestCandidate], tuple[Mapping[str, str], Mapping[str, str]]
]


def _derive_changed_paths(
    snapshot_files: Mapping[str, str], base_files: Mapping[str, str]
) -> tuple[str, ...]:
    all_paths = set(snapshot_files.keys()) | set(base_files.keys())
    return tuple(sorted(p for p in all_paths if snapshot_files.get(p) != base_files.get(p)))


def _candidate_run_key(candidate: PullRequestCandidate, plan_digest: str) -> str:
    return cdr.record_digest(
        {
            "pr": candidate.number,
            "base": candidate.base_commit,
            "tested_tree": candidate.tested_tree,
            "plan_digest": plan_digest,
            "attempt": candidate.attempt,
        }
    )


class StatusPublisher:
    """Timer-driven publisher reconciling PR obligations into verified forge statuses."""

    def __init__(
        self,
        config: CIIdentityConfig,
        journal: PublisherJournal,
        transport: ForgeTransport,
        ownership_table: Mapping[str, Any],
        check_definitions: Mapping[str, Mapping[str, Any]],
        toolchain_pins: Mapping[str, Any],
        *,
        snapshot_provider: SnapshotProvider | None = None,
        always_broad_patterns: Sequence[str] = ALWAYS_BROAD_PATTERNS,
        local_execution_available: bool = True,
        dry_run: bool = False,
    ) -> None:
        self.config = config
        self.journal = journal
        self.transport = transport
        self.ownership_table = ownership_table
        self.check_definitions = check_definitions
        self.toolchain_pins = toolchain_pins
        self.snapshot_provider = snapshot_provider
        self.always_broad_patterns = tuple(always_broad_patterns)
        self.local_execution_available = local_execution_available
        self.dry_run = dry_run

    # -- Demand lifecycle helpers (INT-013) --

    def request_check_demand(
        self,
        *,
        tested_tree: str,
        check_id: str,
        closure: CheckClosure,
        platform: str,
        lane: str,
        requester: str,
        attempt: int = 1,
        is_hosted_fallback: bool = False,
    ) -> tuple[dict[str, Any], bool]:
        return self.journal.enqueue_or_join_check_demand(
            tested_tree=tested_tree,
            check_id=check_id,
            closure=closure,
            platform=platform,
            lane=lane,
            requester=requester,
            attempt=attempt,
            is_hosted_fallback=is_hosted_fallback,
        )

    def mark_demand_running(self, demand_key: str) -> None:
        demand = self.journal.check_demands.get(demand_key)
        if demand is None:
            raise JournalError("unknown_demand_key")
        if demand["status"] == "queued":
            demand["status"] = "running"
            self.journal.save()

    def complete_demand(
        self, demand_key: str, execution: cdr.ImmutableExecution | Mapping[str, Any]
    ) -> str:
        digest = self.journal.record_execution(execution)
        rec = cdr.validate_immutable_execution(execution)
        demand = self.journal.check_demands.get(demand_key)
        if demand is not None:
            demand["status"] = "completed" if rec.status == "passed" else rec.status
            demand["execution_digest"] = digest
            self.journal.save()
        return digest

    # -- Internal verification and selection helpers --

    def _execution_records_ordered(self) -> list[tuple[int, str, cdr.ImmutableExecution]]:
        ordered: list[tuple[int, str, cdr.ImmutableExecution]] = []
        seen: set[str] = set()
        for idx, digest in enumerate(self.journal.execution_order):
            raw = self.journal.executions.get(digest)
            if raw is None:
                continue
            try:
                rec = cdr.validate_immutable_execution(raw)
            except cdr.DecisionRefused:
                continue
            if rec.digest() == digest:
                ordered.append((idx, digest, rec))
                seen.add(digest)
        next_idx = len(ordered)
        for digest, raw in self.journal.executions.items():
            if digest in seen:
                continue
            try:
                rec = cdr.validate_immutable_execution(raw)
            except cdr.DecisionRefused:
                continue
            if rec.digest() == digest:
                ordered.append((next_idx, digest, rec))
                next_idx += 1
        return ordered

    def _highest_trusted_attempts(
        self, records: Sequence[tuple[int, str, cdr.ImmutableExecution]]
    ) -> dict[tuple[str, str, str, str], int]:
        trusted = set(self.config.trusted_producers)
        highest: dict[tuple[str, str, str, str], int] = {}
        for _, _, rec in records:
            if rec.producer not in trusted:
                continue
            slot = (rec.repository, rec.check_id, rec.run_id, rec.job_id)
            if rec.attempt > highest.get(slot, 0):
                highest[slot] = rec.attempt
        return highest

    def _check_base_full_qualification(
        self,
        *,
        base_commit: str,
        plan_digest: str,
        allowed_trusts: frozenset[str],
        records: Sequence[tuple[int, str, cdr.ImmutableExecution]],
    ) -> tuple[str, cdr.ImmutableExecution | None]:
        """Evaluate current-base ``full`` status: ``passed``, ``failed``, or ``missing``."""
        trusted = set(self.config.trusted_producers)
        matching: list[tuple[int, int, cdr.ImmutableExecution]] = []
        for seq_idx, _, rec in records:
            if (
                rec.repository == self.config.repository
                and rec.check_id == self.config.base_full_check_id
                and rec.source_commit == base_commit
                and rec.plan_digest == plan_digest
                and rec.producer in trusted
                and rec.executor_trust in allowed_trusts
                and rec.status in {"passed", "failed"}
            ):
                matching.append((rec.attempt, seq_idx, rec))
        if not matching:
            return "missing", None
        matching.sort(key=lambda item: (item[0], item[1]))
        latest = matching[-1][2]
        if latest.status == "failed":
            return "failed", latest
        return "passed", latest

    def _latest_trusted_status(
        self, commit_sha: str
    ) -> tuple[CommitStatusRecord | None, bool]:
        statuses = self.transport.read_commit_statuses(self.config.repository, commit_sha)
        matching = [
            st
            for st in statuses
            if st.context == self.config.status_context
            and self.config.producer_binding.matches_status(st)
        ]
        if not matching:
            return None, False
        latest = matching[-1]
        had_green = any(st.state == "success" for st in matching)
        return latest, had_green

    def _apply_decision_telemetry(
        self,
        *,
        decision_digest: str,
        reused_count: int,
        required_count: int,
        had_pr_demand: bool,
    ) -> None:
        if decision_digest in self.journal.counted_decisions:
            return
        self.journal.counted_decisions.append(decision_digest)
        self.journal.telemetry["reused_checks"] += reused_count
        if reused_count == required_count or not had_pr_demand:
            self.journal.telemetry["zero_execution_prs"] += 1

    def _reconcile_uncertain_writes(self) -> set[str]:
        """Reconcile persisted uncertain writes via forge readback before retrying."""
        still_uncertain: set[str] = set()
        for write_key in list(self.journal.uncertain_writes.keys()):
            marker = self.journal.uncertain_writes[write_key]
            try:
                latest, _ = self._latest_trusted_status(marker["commit_sha"])
            except (TransportError, UncertainWriteError):
                # Readback failed: keep marker and block retries until settled (INT-013).
                still_uncertain.add(write_key)
                continue

            landed = (
                latest is not None
                and latest.state == marker["state"]
                and latest.decision_digest == marker.get("decision_digest")
                and latest.description == marker["description"]
            )
            if landed:
                cand_key = marker["candidate_key"]
                self.journal.candidate_states[cand_key] = {
                    "commit_sha": marker["commit_sha"],
                    "state": marker["state"],
                    "decision_digest": marker.get("decision_digest"),
                    "description": marker["description"],
                }
                self.journal.head_states[marker["commit_sha"]] = {
                    "state": marker["state"],
                    "decision_digest": marker.get("decision_digest"),
                    "description": marker["description"],
                }
                if marker.get("supersedes_green"):
                    self.journal.telemetry["superseded_decisions"] += 1
                if marker["state"] == "success" and marker.get("decision_digest"):
                    self._apply_decision_telemetry(
                        decision_digest=marker["decision_digest"],
                        reused_count=int(marker.get("reused_count", 0)),
                        required_count=int(marker.get("required_count", 0)),
                        had_pr_demand=bool(marker.get("had_pr_demand", False)),
                    )

            del self.journal.uncertain_writes[write_key]
            self.journal.telemetry["uncertain_write_recoveries"] += 1
            self.journal.save()
        return still_uncertain

    def _publish_status(
        self,
        *,
        candidate: PullRequestCandidate,
        state: str,
        description: str,
        decision_digest: str | None,
        reused_count: int = 0,
        required_count: int = 0,
        had_pr_demand: bool = False,
        still_uncertain_keys: set[str],
    ) -> str:
        write_key = f"{self.config.repository}:{candidate.head_commit}:{self.config.status_context}"
        if write_key in still_uncertain_keys:
            return "held_uncertain_write"

        latest, forge_had_green = self._latest_trusted_status(candidate.head_commit)
        if (
            latest is not None
            and latest.state == state
            and latest.decision_digest == decision_digest
            and (decision_digest is not None or latest.description == description)
        ):
            # Identical status already verified at the forge -> suppress duplicate write.
            self.journal.head_states[candidate.head_commit] = {
                "state": state,
                "decision_digest": decision_digest,
                "description": latest.description,
            }
            if state == "success" and decision_digest is not None:
                self._apply_decision_telemetry(
                    decision_digest=decision_digest,
                    reused_count=reused_count,
                    required_count=required_count,
                    had_pr_demand=had_pr_demand,
                )
            self.journal.save()
            return "suppressed_duplicate"

        prev_head = self.journal.head_states.get(candidate.head_commit)
        prior_green_digest = (
            latest.decision_digest
            if (latest is not None and latest.state == "success")
            else (
                prev_head.get("decision_digest")
                if (prev_head is not None and prev_head.get("state") == "success")
                else None
            )
        )
        was_green = (
            (latest is not None and latest.state == "success")
            or (prev_head is not None and prev_head.get("state") == "success")
            or (forge_had_green and latest is not None and latest.state == "success")
        )
        supersedes_green = bool(
            was_green and (state != "success" or decision_digest != prior_green_digest)
        )

        if self.dry_run:
            return "dry_run"

        cand_key = f"pr:{candidate.number}"
        marker = {
            "write_key": write_key,
            "candidate_key": cand_key,
            "pr_number": candidate.number,
            "commit_sha": candidate.head_commit,
            "context": self.config.status_context,
            "state": state,
            "decision_digest": decision_digest,
            "description": description,
            "supersedes_green": supersedes_green,
            "reused_count": reused_count,
            "required_count": required_count,
            "had_pr_demand": had_pr_demand,
        }
        self.journal.uncertain_writes[write_key] = marker
        self.journal.save()

        payload = StatusPayload(
            context=self.config.status_context,
            state=state,
            description=description,
            decision_digest=decision_digest,
        )
        try:
            self.transport.create_commit_status(
                self.config.repository, candidate.head_commit, payload
            )
        except UncertainWriteError:
            return "uncertain_write"

        self.journal.uncertain_writes.pop(write_key, None)
        self.journal.candidate_states[cand_key] = {
            "commit_sha": candidate.head_commit,
            "state": state,
            "decision_digest": decision_digest,
            "description": description,
        }
        self.journal.head_states[candidate.head_commit] = {
            "state": state,
            "decision_digest": decision_digest,
            "description": description,
        }
        if supersedes_green:
            self.journal.telemetry["superseded_decisions"] += 1
        if state == "success" and decision_digest is not None:
            self._apply_decision_telemetry(
                decision_digest=decision_digest,
                reused_count=reused_count,
                required_count=required_count,
                had_pr_demand=had_pr_demand,
            )
        self.journal.save()
        return "published"

    def _resolve_snapshots(
        self, candidate: PullRequestCandidate
    ) -> tuple[Mapping[str, str], Mapping[str, str]]:
        if candidate.snapshot_files is not None and candidate.base_files is not None:
            return candidate.snapshot_files, candidate.base_files
        if self.snapshot_provider is not None:
            return self.snapshot_provider(candidate)
        raise ValueError("snapshot_files_unavailable")

    def _recheck_candidate_fresh(self, candidate: PullRequestCandidate) -> bool:
        fresh_pulls = self.transport.list_open_pulls(self.config.repository)
        for current in fresh_pulls:
            if current.number == candidate.number:
                return current.freshness_tuple() == candidate.freshness_tuple()
        return False

    def _evaluate_candidate(
        self,
        candidate: PullRequestCandidate,
        records: Sequence[tuple[int, str, cdr.ImmutableExecution]],
        highest_attempts: Mapping[tuple[str, str, str, str], int],
        still_uncertain_keys: set[str],
    ) -> dict[str, Any]:
        snapshot_files, base_files = self._resolve_snapshots(candidate)
        changed_paths = (
            candidate.changed_paths
            if candidate.changed_paths is not None
            else _derive_changed_paths(snapshot_files, base_files)
        )
        required_checks, selection_basis = select_required_checks(
            changed_paths,
            self.ownership_table,
            self.check_definitions,
            always_broad_patterns=self.always_broad_patterns,
        )
        closure_plan = compute_check_closure(
            snapshot_files,
            base_files,
            self.ownership_table,
            self.check_definitions,
            self.toolchain_pins,
            always_broad_patterns=self.always_broad_patterns,
        )

        is_owner_pr = (not candidate.is_fork) and (candidate.actor in self.config.owner_actors)
        local_ok = self.local_execution_available and candidate.local_execution_available
        if is_owner_pr:
            allowed_trusts = self.config.permitted_lanes
        else:
            allowed_trusts = frozenset({"hosted-github-actions"}) & self.config.permitted_lanes

        trusted_producers = set(self.config.trusted_producers)
        cand_run_key = _candidate_run_key(candidate, closure_plan.plan_digest)

        # 1. Evaluate every required check: direct match, genuine failure, or equivalence proof.
        resolved_obligations: dict[str, dict[str, str | None]] = {}
        check_contexts: dict[str, dict[str, Any]] = {}
        failed_checks: list[str] = []
        missing_checks: list[str] = []
        reused_count = 0

        for check_id in required_checks:
            closure = closure_plan.checks[check_id]

            # Direct executions for this exact candidate.
            direct_matches: list[tuple[int, int, str, cdr.ImmutableExecution]] = []
            for seq_idx, digest, rec in records:
                if (
                    rec.repository == self.config.repository
                    and rec.check_id == check_id
                    and rec.source_commit == candidate.tested_commit
                    and rec.base_commit == candidate.base_commit
                    and rec.tested_tree == candidate.tested_tree
                    and rec.input_closure_digest == closure.input_closure_digest
                    and rec.selection_rules_digest == closure.selection_rules_digest
                    and rec.definition_digest == closure.definition_digest
                    and rec.plan_digest == closure.plan_digest
                    and rec.toolchain_pins_digest == closure.toolchain_pins_digest
                    and rec.producer in trusted_producers
                    and rec.executor_trust in allowed_trusts
                    and rec.attempt >= candidate.attempt
                ):
                    slot = (rec.repository, rec.check_id, rec.run_id, rec.job_id)
                    if highest_attempts.get(slot, rec.attempt) > rec.attempt:
                        continue
                    direct_matches.append((rec.attempt, seq_idx, digest, rec))

            direct_matches.sort(key=lambda item: (item[0], item[1]))
            if direct_matches:
                latest_digest, latest_rec = direct_matches[-1][2], direct_matches[-1][3]
                if latest_rec.status == "failed":
                    failed_checks.append(check_id)
                    continue
                if latest_rec.status == "passed":
                    resolved_obligations[check_id] = {
                        "execution_digest": latest_digest,
                        "equivalence_proof_digest": None,
                    }
                    check_contexts[check_id] = closure.to_equivalence_context(
                        candidate_tree=candidate.tested_tree,
                        candidate_base=candidate.base_commit,
                        platform=latest_rec.platform,
                        repository=self.config.repository,
                        trusted_executor_trusts=allowed_trusts,
                    )
                    continue

            # Try positive cross-base equivalence reuse from earlier passing ImmutableExecution.
            reused_ok = False
            candidates_for_reuse: list[tuple[int, int, str, cdr.ImmutableExecution]] = []
            for seq_idx, digest, rec in records:
                if (
                    rec.repository == self.config.repository
                    and rec.check_id == check_id
                    and rec.status == "passed"
                    and rec.producer in trusted_producers
                    and rec.executor_trust in allowed_trusts
                    and rec.attempt >= candidate.attempt
                    and rec.input_closure_digest == closure.input_closure_digest
                    and rec.selection_rules_digest == closure.selection_rules_digest
                    and rec.definition_digest == closure.definition_digest
                    and rec.plan_digest == closure.plan_digest
                    and rec.toolchain_pins_digest == closure.toolchain_pins_digest
                ):
                    slot = (rec.repository, rec.check_id, rec.run_id, rec.job_id)
                    if highest_attempts.get(slot, rec.attempt) > rec.attempt:
                        continue
                    candidates_for_reuse.append((rec.attempt, seq_idx, digest, rec))

            candidates_for_reuse.sort(key=lambda item: (item[0], item[1]), reverse=True)
            for _, _, exec_digest, exec_rec in candidates_for_reuse:
                try:
                    proof = build_equivalence_proof(
                        exec_rec,
                        closure,
                        candidate_tree=candidate.tested_tree,
                        candidate_base=candidate.base_commit,
                        platform=exec_rec.platform,
                        trusted_producers=self.config.trusted_producers,
                        trusted_executor_trusts=allowed_trusts,
                    )
                except cdr.DecisionRefused:
                    continue
                proof_digest = self.journal.record_equivalence_proof(proof)
                resolved_obligations[check_id] = {
                    "execution_digest": exec_digest,
                    "equivalence_proof_digest": proof_digest,
                }
                check_contexts[check_id] = closure.to_equivalence_context(
                    candidate_tree=candidate.tested_tree,
                    candidate_base=candidate.base_commit,
                    platform=exec_rec.platform,
                    repository=self.config.repository,
                    comparison_policy=DEFAULT_COMPARISON_POLICY,
                    trusted_executor_trusts=allowed_trusts,
                )
                reused_count += 1
                reused_ok = True
                break

            if not reused_ok:
                missing_checks.append(check_id)

        # 2. Genuine failure takes precedence: publish failure, NEVER shop on hosted fallback.
        if failed_checks:
            desc = format_status_description(f"failed checks: {','.join(failed_checks)}")
            action = self._publish_status(
                candidate=candidate,
                state="failure",
                description=desc,
                decision_digest=None,
                still_uncertain_keys=still_uncertain_keys,
            )
            return {
                "pr_number": candidate.number,
                "head_commit": candidate.head_commit,
                "selection_basis": selection_basis,
                "required_checks": list(required_checks),
                "state": "failure",
                "reason": "check_failed",
                "action": action,
                "failed_checks": failed_checks,
            }

        # 3. Current-base full-suite qualification (INT-006).
        base_status, base_exec = self._check_base_full_qualification(
            base_commit=candidate.base_commit,
            plan_digest=closure_plan.plan_digest,
            allowed_trusts=self.config.permitted_lanes,
            records=records,
        )
        if base_status == "missing":
            self.journal.enqueue_or_join_base_full_demand(
                base_commit=candidate.base_commit,
                plan_digest=closure_plan.plan_digest,
                pr_number=candidate.number,
            )

        # 4. Schedule missing checks according to actor & lane ownership rules (INT-008, INT-031).
        unsettled_hold = False
        if missing_checks:
            if is_owner_pr and not local_ok and not candidate.local_ownership_settled:
                unsettled_hold = True
            else:
                if not is_owner_pr:
                    target_lane = "hosted-github-actions"
                    target_platform = "linux/amd64"
                    is_hosted_fallback = True
                elif local_ok and "local-owner-podman" in self.config.permitted_lanes:
                    target_lane = "local-owner-podman"
                    target_platform = self.config.platform
                    is_hosted_fallback = False
                else:
                    target_lane = "hosted-github-actions"
                    target_platform = "linux/amd64"
                    is_hosted_fallback = True

                if target_lane in self.config.permitted_lanes:
                    created_list = self.journal.candidate_demands_created.setdefault(
                        cand_run_key, []
                    )
                    for check_id in missing_checks:
                        demand, joined = self.journal.enqueue_or_join_check_demand(
                            tested_tree=candidate.tested_tree,
                            check_id=check_id,
                            closure=closure_plan.checks[check_id],
                            platform=target_platform,
                            lane=target_lane,
                            requester=f"pr:{candidate.number}",
                            attempt=candidate.attempt,
                            is_hosted_fallback=is_hosted_fallback,
                        )
                        if not joined or demand["demand_key"] not in created_list:
                            created_list.append(demand["demand_key"])
                    self.journal.save()

        # 5. Hold pending when base unqualified, local ownership unsettled, or checks missing.
        if unsettled_hold:
            reason = "local_ownership_unsettled"
            desc = format_status_description("waiting for local ownership to settle")
            action = self._publish_status(
                candidate=candidate,
                state="pending",
                description=desc,
                decision_digest=None,
                still_uncertain_keys=still_uncertain_keys,
            )
            return {
                "pr_number": candidate.number,
                "head_commit": candidate.head_commit,
                "selection_basis": selection_basis,
                "required_checks": list(required_checks),
                "state": "pending",
                "reason": reason,
                "action": action,
                "missing_checks": missing_checks,
            }

        if base_status != "passed" or missing_checks or base_exec is None:
            if base_status == "failed":
                reason = "base_full_failed"
                desc = format_status_description("blocked: current base full suite failed")
            elif base_status == "missing":
                reason = "base_full_pending"
                desc = format_status_description("waiting for current base full qualification")
            else:
                reason = "checks_pending"
                desc = format_status_description(f"pending checks: {','.join(missing_checks)}")
            action = self._publish_status(
                candidate=candidate,
                state="pending",
                description=desc,
                decision_digest=None,
                still_uncertain_keys=still_uncertain_keys,
            )
            return {
                "pr_number": candidate.number,
                "head_commit": candidate.head_commit,
                "selection_basis": selection_basis,
                "required_checks": list(required_checks),
                "state": "pending",
                "reason": reason,
                "action": action,
                "missing_checks": missing_checks,
            }

        # 6. Build and self-verify FreshDecision via ci_decision_records.
        decision = cdr.FreshDecision(
            repository=self.config.repository,
            target_ref=candidate.target_ref,
            predecessor_commit=candidate.base_commit,
            head_commit=candidate.head_commit,
            tested_commit=candidate.tested_commit,
            tested_tree=candidate.tested_tree,
            ordered_parents=candidate.ordered_parents,
            authority_binding=candidate.authority_binding,
            policy_digest=self.config.effective_policy_digest(),
            plan_digest=closure_plan.plan_digest,
            base_full_execution_digest=base_exec.digest(),
            required_checks=required_checks,
            obligations=resolved_obligations,
        )
        try:
            verified = cdr.verify_fresh_decision(
                decision,
                candidate={
                    "repository": self.config.repository,
                    "target_ref": candidate.target_ref,
                    "predecessor_commit": candidate.base_commit,
                    "head_commit": candidate.head_commit,
                    "tested_commit": candidate.tested_commit,
                    "tested_tree": candidate.tested_tree,
                    "ordered_parents": candidate.ordered_parents,
                    "authority_binding": candidate.authority_binding,
                    "policy_digest": self.config.effective_policy_digest(),
                    "plan_digest": closure_plan.plan_digest,
                    "required_checks": required_checks,
                    "base_full_check_id": self.config.base_full_check_id,
                    "trusted_executor_trusts": sorted(self.config.permitted_lanes),
                    "min_attempts": {cid: candidate.attempt for cid in required_checks},
                    "check_contexts": check_contexts,
                },
                executions_by_digest=self.journal.executions,
                proofs_by_digest=self.journal.equivalence_proofs,
                trusted_producers=self.config.trusted_producers,
            )
        except cdr.DecisionRefused as exc:
            desc = format_status_description(f"decision refused: {exc.reason}")
            action = self._publish_status(
                candidate=candidate,
                state="pending",
                description=desc,
                decision_digest=None,
                still_uncertain_keys=still_uncertain_keys,
            )
            return {
                "pr_number": candidate.number,
                "head_commit": candidate.head_commit,
                "selection_basis": selection_basis,
                "required_checks": list(required_checks),
                "state": "pending",
                "reason": f"decision_refused:{exc.reason}",
                "action": action,
            }

        # 7. Recheck candidate freshness immediately before publishing green!
        if not self._recheck_candidate_fresh(candidate):
            return {
                "pr_number": candidate.number,
                "head_commit": candidate.head_commit,
                "selection_basis": selection_basis,
                "required_checks": list(required_checks),
                "state": "pending",
                "reason": "candidate_moved",
                "action": "aborted_stale_candidate",
            }

        decision_digest = verified["decision_digest"]
        self.journal.record_decision(decision)
        had_pr_demand = bool(self.journal.candidate_demands_created.get(cand_run_key))
        desc = format_status_description(
            f"verified {len(required_checks)} checks ({reused_count} reused)",
            decision_digest=decision_digest,
        )
        action = self._publish_status(
            candidate=candidate,
            state="success",
            description=desc,
            decision_digest=decision_digest,
            reused_count=reused_count,
            required_count=len(required_checks),
            had_pr_demand=had_pr_demand,
            still_uncertain_keys=still_uncertain_keys,
        )
        return {
            "pr_number": candidate.number,
            "head_commit": candidate.head_commit,
            "selection_basis": selection_basis,
            "required_checks": list(required_checks),
            "state": "success",
            "reason": "verified",
            "action": action,
            "decision_digest": decision_digest,
            "reused_checks": reused_count,
        }

    def poll_once(self) -> dict[str, Any]:
        """Run one complete polling, reconciliation, reuse, and publication pass."""
        still_uncertain = self._reconcile_uncertain_writes()
        pulls = self.transport.list_open_pulls(self.config.repository)
        records = self._execution_records_ordered()
        highest_attempts = self._highest_trusted_attempts(records)

        results: list[dict[str, Any]] = []
        for candidate in pulls:
            results.append(
                self._evaluate_candidate(candidate, records, highest_attempts, still_uncertain)
            )

        self.journal.save()
        return {
            "ok": True,
            "repository": self.config.repository,
            "forge": self.config.forge,
            "status_context": self.config.status_context,
            "dry_run": self.dry_run,
            "results": results,
            "telemetry": dict(self.journal.telemetry),
        }


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def _default_cli_tables(
    ownership_path: str | None,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, Any]]:
    if ownership_path is not None:
        table = cdr.parse_json_record(Path(ownership_path).read_bytes())
        check_ids = sorted(
            {
                *table.get("broad_check_ids", []),
                *(
                    cid
                    for comp in table.get("components", [])
                    if isinstance(comp, Mapping)
                    for cid in comp.get("check_ids", [])
                ),
            }
        )
        defs = {cid: {"id": cid} for cid in check_ids}
        return table, defs, {"schema_version": 1}
    minimal_table: dict[str, Any] = {
        "schema_version": 1,
        "components": [
            {
                "id": "default",
                "owned_path_patterns": ["**"],
                "check_ids": [DEFAULT_BASE_FULL_CHECK_ID],
            }
        ],
        "dependencies": [],
        "broad_check_ids": [DEFAULT_BASE_FULL_CHECK_ID],
    }
    minimal_defs = {DEFAULT_BASE_FULL_CHECK_ID: {"id": DEFAULT_BASE_FULL_CHECK_ID}}
    return minimal_table, minimal_defs, {"schema_version": 1}


def main(argv: Sequence[str] | None = None) -> int:
    """Timer-driven CLI emitting sanitized JSON summary and telemetry counts."""
    parser = argparse.ArgumentParser(
        prog="ci_status_publisher.py",
        description="Pure-stdlib CI status publisher with #453 equivalence reuse.",
    )
    parser.add_argument("--config", required=True, help="Path to CIIdentityConfig JSON file.")
    parser.add_argument("--journal", required=True, help="Path to durable 0600 journal JSON file.")
    parser.add_argument("--ownership", help="Optional path to validation-ownership.json.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate config/journal and evaluate without writing forge statuses.",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        required=True,
        help="Execute a single timer-driven poll and reconciliation pass.",
    )

    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    try:
        config = CIIdentityConfig.from_file(args.config)
        journal = PublisherJournal.load(args.journal)
        ownership, check_defs, pins = _default_cli_tables(args.ownership)
        transport: ForgeTransport = (
            InMemoryForgeTransport(
                producer_id=config.producer_binding.producer_id,
                app_id=config.producer_binding.app_id,
            )
            if args.dry_run
            else UrllibForgeTransport(config)
        )
        publisher = StatusPublisher(
            config=config,
            journal=journal,
            transport=transport,
            ownership_table=ownership,
            check_definitions=check_defs,
            toolchain_pins=pins,
            dry_run=bool(args.dry_run),
        )
        summary = publisher.poll_once()
        print(json.dumps(summary, sort_keys=True, ensure_ascii=True))
        return 0
    except (ConfigError, JournalError, TransportError, UncertainWriteError, ValueError) as exc:
        code = str(exc) if re.fullmatch(r"[a-z0-9_:-]{1,64}\Z", str(exc)) else "publisher_failed"
        print(json.dumps({"ok": False, "error": code}, sort_keys=True, ensure_ascii=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
