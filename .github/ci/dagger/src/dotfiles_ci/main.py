"""The Dagger object: one definition of every native check for this repository."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
import hashlib
import json
from typing import Any, TypeVar

from dagger import Container, Directory, ReturnType, check, dag, function, object_type

_T = TypeVar("_T")

from .toolchain import (
    INIT_ARGS,
    LANE_HOME,
    LANE_HOME_ENV,
    LANE_ISOLATION_PROFILES,
    LANE_USER,
    PARTITIONS,
    PREPARE,
    PRIVILEGED_CHECKS,
    PRIVILEGED_PARTITIONS,
    QUALIFIED_PLATFORMS,
    RESULTS,
    SCRATCH,
    SNAPSHOT,
    SOURCE,
    STAGED,
    SWEEP,
    UBI_IMAGE,
    UV_CACHE,
    UV_CACHE_ENV,
    UV_IMAGE,
    aggregate_command,
    artifact_name,
    as_lane_user,
    base_environment,
    contract_command,
    dependency_audit_command,
    dependency_check,
    dependency_command,
    lane_environment,
    lane_isolation_command,
    lane_user_check,
    partition_command,
    rhel_smoke_command,
    toolchain_script,
)

# A failing process keeps its tail; the whole log stays in the engine's trace.
MAX_REPORT = 4000


class CheckFailed(Exception):
    """A check's own process exited non-zero; its output travels with the failure."""


async def _stage() -> dict:
    """Read the staged workspace and build the cached toolchain.

    The workspace is composed by the executor's staging step: ``source/`` is the
    committed tree and ``snapshot/`` holds its manifest and the run record. The
    caller's digest is checked here with the runtime's own hashlib, then again
    against every file inside the check's container.
    """
    platform = str(await dag.default_platform())
    if platform not in QUALIFIED_PLATFORMS:
        raise ValueError(f"this module is qualified only for {', '.join(QUALIFIED_PLATFORMS)}, not {platform}")
    source = dag.current_module().source()
    raw = await source.file("snapshot/snapshot.json").contents()
    run = json.loads(await source.file("snapshot/run.json").contents())
    if (not isinstance(run, dict) or set(run) != {"run_id", "attempt", "snapshot_sha256"}
            or any(not isinstance(value, str) or not value for value in run.values())):
        raise ValueError("snapshot/run.json must hold run_id, attempt and snapshot_sha256")
    if hashlib.sha256(raw.encode()).hexdigest() != run["snapshot_sha256"]:
        raise ValueError("snapshot/snapshot.json is not the manifest the caller digested")
    snapshot = json.loads(raw)
    identity = {
        "repository": snapshot["repository"],
        "commit": snapshot["commit"],
        "run_id": run["run_id"],
        "attempt": run["attempt"],
        "snapshot_sha256": run["snapshot_sha256"],
    }
    uv = dag.container().from_(UV_IMAGE)
    base = (
        dag.container()
        .from_(UBI_IMAGE)
        .with_file("/usr/local/bin/uv", uv.file("/uv"), permissions=0o755)
        .with_file("/usr/local/bin/uvx", uv.file("/uvx"), permissions=0o755)
    )
    for name, value in base_environment().items():
        base = base.with_env_variable(name, value)
    base = base.with_exec(["bash", "-c", toolchain_script(platform.split("/", 1)[1])])
    # The two dependency files come from the committed tree, never from this module's own
    # manifest, which defines no test group (first executor run of a partition, 2026-12-15).
    # Only those two files feed this layer, so it stays cached while the source mount
    # changes from commit to commit.
    tree = source.directory("source")
    dependencies = (
        base.with_workdir("/deps")
        .with_file("/deps/pyproject.toml", tree.file("pyproject.toml"))
        .with_file("/deps/uv.lock", tree.file("uv.lock"))
        # The dependency cache sits where the lane user can stat it, and is named for this
        # step only (toolchain.UV_CACHE): one more mount under /root made lsof warn and the
        # workspace removal checker refuse its own inventory inside the container.
        .with_mounted_cache(UV_CACHE, dag.cache_volume("dotfiles-ci-uv-" + platform.replace("/", "-")))
        .with_env_variable(UV_CACHE_ENV, UV_CACHE)
        .with_exec(dependency_command())
        .without_env_variable(UV_CACHE_ENV)
        .with_exec(dependency_check())
        .with_exec(lane_user_check())
    )
    container = (
        dependencies.with_mounted_directory(SNAPSHOT, source.directory("snapshot"))
        .with_mounted_directory(STAGED, tree)
    )
    return {"identity": identity, "container": container, "platform": platform}


async def _exec(container: Container, command: list[str], *, privileged: bool = False) -> tuple[Container, int]:
    """Run one command under the init to completion and report its real exit status."""
    container = container.with_exec([*INIT_ARGS, *command], expect=ReturnType.ANY,
                                    insecure_root_capabilities=privileged)
    return container, await container.exit_code()


async def _lane(container: Container, command: list[str], environment: dict[str, str],
                *, privileged: bool = False, scratch: str | None = None, sweep_key: str | None = None
                ) -> tuple[Container, int, str, str]:
    """Run one lane under the init that reaps orphans, its temporary files off the kept layer.

    As PID 1 a plain command never reaps exited children, and a partition filled the process
    slots with zombies. A cache volume holds the scratch, prepared and swept by root, so the
    gigabytes a partition writes never enter the layer the engine keeps. The tests themselves
    run as an ordinary user, as on the hosted runner: the lane exec starts as root, becomes
    the user with every capability dropped, and refuses to start if that is not so.
    """
    for name, value in environment.items():
        container = container.with_env_variable(name, value)
    if scratch is not None:
        if not sweep_key:
            raise ValueError("a lane with scratch needs the identity of its run")
        container = container.with_mounted_cache(SCRATCH, dag.cache_volume(scratch))
        # The preparation before the lane must execute in every run and never come from the
        # cache of an earlier one: a run that was stopped leaves its scratch behind. The identity
        # is an ignored positional argument, so the lane command itself is unchanged.
        container, swept = await _exec(container, [*PREPARE, "sweep", sweep_key], privileged=privileged)
        if swept:
            raise CheckFailed(f"the preparation before the lane exited {swept}")
    # The lane exec starts as root, never through with_user: under the capability mode the
    # engine grants the whole capability set to whichever id it starts, and the evidence
    # sandbox refuses a user that arrives with one (executor run 6, 2026-12-16). The entry
    # becomes the user and drops every capability; the gate proves it before the first test,
    # and, for a lane that runs with the capability, that the evidence sandbox opens.
    # The user needs its own home to look like the hosted runner, and it runs in its own copy
    # of the tree, which the preparation made.
    lane = (container.with_workdir(SOURCE).with_env_variable(LANE_HOME_ENV, LANE_HOME)
            .with_env_variable("USER", LANE_USER).with_env_variable("LOGNAME", LANE_USER))
    lane, exit_code = await _exec(lane, as_lane_user(command, sandbox=privileged), privileged=privileged)
    stdout, stderr = await lane.stdout(), await lane.stderr()
    if scratch is not None:
        # Root sweeps: sandboxes leave files owned by other ids. The sweep is chained on the lane's
        # own container, so the container returned here carries what the lane wrote (executor
        # run 7, 2026-12-17: the check passed and the evidence export found no results).
        lane, swept = await _exec(lane, SWEEP, privileged=privileged)
        if swept and not exit_code:
            raise CheckFailed(f"the scratch sweep after the lane exited {swept}")
    return lane, exit_code, stdout, stderr


async def _require(name: str, exit_code: int, stdout: str, stderr: str) -> None:
    if exit_code:
        raise CheckFailed(
            f"{name} exited {exit_code}\n--- stdout ---\n{stdout[-MAX_REPORT:]}\n--- stderr ---\n{stderr[-MAX_REPORT:]}"
        )


def _scratch(platform: str, check: str) -> str:
    """One scratch cache volume per check, so checks that run in parallel never share it."""
    return f"dotfiles-ci-scratch-{platform.replace('/', '-')}-{check}"


async def _partition(shard: int, stage: dict) -> Container:
    """Execute one partition to completion; refuse to continue when it failed."""
    identity = stage["identity"]
    command = partition_command(
        identity["repository"], identity["commit"], identity["run_id"], identity["attempt"],
        identity["snapshot_sha256"], shard,
    )
    container, exit_code, stdout, stderr = await _lane(
        stage["container"], command, lane_environment(identity["snapshot_sha256"], shard),
        privileged=shard in PRIVILEGED_PARTITIONS, scratch=_scratch(stage["platform"], f"shard-{shard}"),
        sweep_key=f"{identity['run_id']}-{identity['attempt']}",
    )
    await _require(f"shard-{shard}", exit_code, stdout, stderr)
    return container


async def _contracts(stage: dict) -> None:
    identity = stage["identity"]
    _, exit_code, stdout, stderr = await _lane(
        stage["container"], contract_command(), lane_environment(identity["snapshot_sha256"]),
        privileged="contracts" in PRIVILEGED_CHECKS, scratch=_scratch(stage["platform"], "contracts"),
        sweep_key=f"{identity['run_id']}-{identity['attempt']}",
    )
    await _require("contracts", exit_code, stdout, stderr)


async def _dependency_audit(stage: dict) -> None:
    identity = stage["identity"]
    _, exit_code, stdout, stderr = await _lane(
        stage["container"], dependency_audit_command(), lane_environment(identity["snapshot_sha256"]),
        scratch=_scratch(stage["platform"], "dependency-audit"),
        sweep_key=f"{identity['run_id']}-{identity['attempt']}",
    )
    await _require("dependency-audit", exit_code, stdout, stderr)


async def _lane_isolation(stage: dict, *, profile: str, check_name: str) -> Container:
    """Prove root and lane isolation inside the same capability mode and lane entry as partitions."""
    if profile not in LANE_ISOLATION_PROFILES:
        raise ValueError(f"unsupported lane-isolation profile: {profile}")
    identity = stage["identity"]
    privileged = check_name in PRIVILEGED_CHECKS
    container = stage["container"]
    for name, value in lane_environment(identity["snapshot_sha256"]).items():
        container = container.with_env_variable(name, value)
    container = container.with_mounted_cache(SCRATCH, dag.cache_volume(_scratch(stage["platform"], check_name)))
    container, swept = await _exec(
        container, [*PREPARE, "sweep", f"{identity['run_id']}-{identity['attempt']}"], privileged=privileged,
    )
    if swept:
        raise CheckFailed(f"the preparation before the lane exited {swept}")
    lane = (container.with_workdir(SOURCE).with_env_variable(LANE_HOME_ENV, LANE_HOME)
            .with_env_variable("USER", LANE_USER).with_env_variable("LOGNAME", LANE_USER))
    command = lane_isolation_command(
        profile, stage["platform"], identity["run_id"], identity["attempt"], identity["snapshot_sha256"],
    )
    lane, exit_code = await _exec(lane, command, privileged=privileged)
    stdout, stderr = await lane.stdout(), await lane.stderr()
    lane, swept = await _exec(lane, SWEEP, privileged=privileged)
    if swept and not exit_code:
        raise CheckFailed(f"the scratch sweep after the lane exited {swept}")
    await _require(check_name, exit_code, stdout, stderr)
    return lane


async def _rhel_smoke(stage: dict) -> None:
    if stage["platform"] != "linux/amd64":
        raise ValueError(f"rhel-smoke requires linux/amd64, not {stage['platform']}")
    identity = stage["identity"]
    container = stage["container"]
    for name, value in lane_environment(identity["snapshot_sha256"]).items():
        container = container.with_env_variable(name, value)
    container = container.with_mounted_cache(SCRATCH, dag.cache_volume(_scratch(stage["platform"], "rhel-smoke")))
    container, swept = await _exec(container, [*PREPARE, "sweep", f"{identity['run_id']}-{identity['attempt']}"])
    if swept:
        raise CheckFailed(f"the preparation before the lane exited {swept}")
    lane, exit_code = await _exec(container.with_workdir(SOURCE), rhel_smoke_command())
    stdout, stderr = await lane.stdout(), await lane.stderr()
    lane, swept = await _exec(lane, SWEEP)
    if swept and not exit_code:
        raise CheckFailed(f"the scratch sweep after the lane exited {swept}")
    await _require("rhel-smoke", exit_code, stdout, stderr)


async def _gather_checked(*coroutines: Coroutine[Any, Any, _T]) -> list[_T]:
    """Run independent lanes concurrently; cancel pending siblings cleanly on first failure."""
    tasks = [asyncio.create_task(coro) for coro in coroutines]
    try:
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
        first_error = next(
            (task.exception() for task in tasks
             if task in done and not task.cancelled() and task.exception() is not None),
            None,
        )
        if first_error is not None:
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
            raise first_error
        return [task.result() for task in tasks]
    except BaseException:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise


async def _aggregate(stage: dict) -> None:
    # Each partition has its own scratch CacheVolume (dotfiles-ci-scratch-<platform>-shard-<n>),
    # so running all eight partitions concurrently shares no mutable scratch state.
    containers = await _gather_checked(*(_partition(shard, stage) for shard in range(PARTITIONS)))
    container = stage["container"]
    for shard, part in enumerate(containers):
        container = container.with_mounted_directory(
            f"{RESULTS}/{artifact_name(shard)}", part.directory(f"{RESULTS}/{artifact_name(shard)}"),
        )
    identity = stage["identity"]
    _, exit_code, stdout, stderr = await _lane(
        container,
        aggregate_command(identity["repository"], identity["commit"], identity["run_id"],
                          identity["attempt"], identity["snapshot_sha256"]),
        lane_environment(identity["snapshot_sha256"]),
        scratch=_scratch(stage["platform"], "aggregate"),
        sweep_key=f"{identity['run_id']}-{identity['attempt']}",
    )
    await _require("aggregate", exit_code, stdout, stderr)


@object_type
class DotfilesCi:
    """Native CI checks for the Dotfiles AI repository."""

    @check
    @function
    async def contracts(self) -> None:
        """Publication and instruction contracts on the committed tree."""
        await _contracts(await _stage())

    @check
    @function(name="dependency-audit")
    async def dependency_audit(self) -> None:
        """Dependency-lane unit tests and duplicate-pin audit on the committed tree."""
        await _dependency_audit(await _stage())

    @check
    @function(name="lane-isolation")
    async def lane_isolation(self) -> None:
        """Workstation lane isolation proof on the committed tree."""
        await _lane_isolation(await _stage(), profile="workstation", check_name="lane-isolation")

    @check
    @function(name="lane-isolation-hosted")
    async def lane_isolation_hosted(self) -> None:
        """Hosted advisory lane isolation proof on the committed tree."""
        await _lane_isolation(await _stage(), profile="hosted", check_name="lane-isolation-hosted")

    @function(name="lane-isolation-proof")
    async def lane_isolation_proof(self, profile: str = "workstation") -> Directory:
        """One lane-isolation proof directory (lane-isolation-proof.json); fails like the check."""
        if profile not in LANE_ISOLATION_PROFILES:
            raise ValueError(f"unsupported lane-isolation profile: {profile}")
        check_name = "lane-isolation" if profile == "workstation" else "lane-isolation-hosted"
        container = await _lane_isolation(await _stage(), profile=profile, check_name=check_name)
        return container.directory(f"{RESULTS}/{check_name}")

    @check
    @function(name="rhel-smoke")
    async def rhel_smoke(self) -> None:
        """UBI 10 RHEL remote-user installer, drop-in and update smoke on linux/amd64."""
        await _rhel_smoke(await _stage())

    @check
    @function(name="shard-0")
    async def shard_0(self) -> None:
        """Partition 0 of the full suite on the committed tree."""
        await _partition(0, await _stage())

    @check
    @function(name="shard-1")
    async def shard_1(self) -> None:
        """Partition 1 of the full suite on the committed tree."""
        await _partition(1, await _stage())

    @check
    @function(name="shard-2")
    async def shard_2(self) -> None:
        """Partition 2 of the full suite on the committed tree."""
        await _partition(2, await _stage())

    @check
    @function(name="shard-3")
    async def shard_3(self) -> None:
        """Partition 3 of the full suite on the committed tree."""
        await _partition(3, await _stage())

    @check
    @function(name="shard-4")
    async def shard_4(self) -> None:
        """Partition 4 of the full suite on the committed tree."""
        await _partition(4, await _stage())

    @check
    @function(name="shard-5")
    async def shard_5(self) -> None:
        """Partition 5 of the full suite on the committed tree."""
        await _partition(5, await _stage())

    @check
    @function(name="shard-6")
    async def shard_6(self) -> None:
        """Partition 6 of the full suite on the committed tree."""
        await _partition(6, await _stage())

    @check
    @function(name="shard-7")
    async def shard_7(self) -> None:
        """Partition 7 of the full suite on the committed tree."""
        await _partition(7, await _stage())

    @function
    async def partition(self, shard: int) -> Directory:
        """One partition's evidence (manifest.json and junit.xml); fails like the check."""
        if shard not in range(PARTITIONS):
            raise ValueError(f"shard must be 0..{PARTITIONS - 1}")
        container = await _partition(shard, await _stage())
        return container.directory(f"{RESULTS}/{artifact_name(shard)}")

    @check
    @function
    async def aggregate(self) -> None:
        """The eight partition receipts cover the whole collection exactly once."""
        await _aggregate(await _stage())

    @check
    @function
    async def full(self) -> None:
        """Every check, for the workstation nightly run."""
        stage = await _stage()
        # contracts, dependency-audit, lane-isolation and shard-0..7 each use a disjoint scratch CacheVolume.
        await _gather_checked(
            _contracts(stage),
            _dependency_audit(stage),
            _lane_isolation(stage, profile="workstation", check_name="lane-isolation"),
            _aggregate(stage),
        )

    @check
    @function(name="full-hosted")
    async def full_hosted(self) -> None:
        """Every check using the hosted lane-isolation profile, for the advisory x86 nightly."""
        stage = await _stage()
        await _gather_checked(
            _contracts(stage),
            _dependency_audit(stage),
            _lane_isolation(stage, profile="hosted", check_name="lane-isolation-hosted"),
            _aggregate(stage),
        )
