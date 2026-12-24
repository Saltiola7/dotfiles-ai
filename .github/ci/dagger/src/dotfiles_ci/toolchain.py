"""Pinned toolchain and command lines for the native checks.

Pure data and string builders: nothing here imports the Dagger SDK, so the
repository's own tests can verify every pin, the workspace lock and each
command without an engine. The module in ``main.py`` only wires these to Dagger.
"""

from __future__ import annotations

import json
from typing import NotRequired, TypedDict

# Images are tag references on purpose. The workspace lock in ``.dagger/lock``
# is what pins each tag to a digest, and ``dagger --lock=frozen`` refuses a
# missing entry, so a tag can never resolve to different bytes unnoticed.
UBI_IMAGE = "registry.access.redhat.com/ubi10/ubi:10.1-1779773234"
UBI_INDEX_DIGEST = "sha256:15f0a6e2b448ac7aa24425c9ab541e6402dc32b782844a285ccaeffb1c938fe1"
# The module runtime's own uv. The SDK swaps its bundled 0.10.3 for this tag
# through ``[tool.dagger] uv-version`` in pyproject.toml, which also makes it
# flow through ``container.from`` and therefore through the lock.
UV_IMAGE = "ghcr.io/astral-sh/uv:0.13.15"
UV_INDEX_DIGEST = "sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027"

PYTHON = "3.14.10"
LANE_PYTHON = "3.14"
WORKTRUNK = "0.83.0"
NODE = "26.12.1"
BUN = "1.4.4"
CHEZMOI = "2.74.1"
OPENCODE = "1.19.4"
# The hosted runner gets bubblewrap from Ubuntu (0.9.0) and this repository's
# evidence isolation needs it at /usr/bin/bwrap. No UBI 10 repository ships it,
# so the toolchain builds the same upstream release.
BUBBLEWRAP = "0.9.0"
# The hosted runner image carries Git 2.56.1, and the Forgejo transport requires at
# least 2.56.0 with `git credential capability`. UBI 10 ships 2.52.1, so the toolchain
# builds the same release into /usr/local, the first trusted path the transport reads.
GIT = "2.56.1"

# Platforms the module qualifies. Any other platform fails closed until its own
# lock entries and real qualification are added.
QUALIFIED_PLATFORMS = ("linux/arm64", "linux/amd64")

# Each release names its architectures its own way.
ASSET_ARCH = {
    "arm64": {"node": "arm64", "bun": "aarch64", "chezmoi": "arm64", "worktrunk": "aarch64"},
    "amd64": {"node": "x64", "bun": "x64", "chezmoi": "amd64", "worktrunk": "x86_64"},
}

class Download(TypedDict):
    url: str
    sha256: dict[str, str]
    strip: NotRequired[int]


# Digests come from each project's published checksum file for the same release.
# The chezmoi amd64 and both Worktrunk values equal the ones test.yml pins.
DOWNLOADS: dict[str, Download] = {
    "node": {
        "url": "https://nodejs.org/dist/v{version}/node-v{version}-linux-{asset}.tar.xz",
        "sha256": {
            "arm64": "42aa04922591ee5d4dbc7740d452621acf28508239daa512f5ee8c47ee224fdb",
            "amd64": "6170b2d474e1c626f43cff3adc118df9fe3b573258a4fc3d850c8dbc6b079bbd",
        },
        "strip": 1,
    },
    "bun": {
        "url": "https://github.com/oven-sh/bun/releases/download/bun-v{version}/bun-linux-{asset}.zip",
        "sha256": {
            "arm64": "baa6bb36f51d6e58561e02bbea825038a9df454f673d6d776e8bbf86f8c7850e",
            "amd64": "bf8ccbfb2b0b80159e0f9a6d15c55317add8077534dbc6130a3edb52fccb395c",
        },
    },
    "chezmoi": {
        "url": "https://github.com/twpayne/chezmoi/releases/download/v{version}/chezmoi_{version}_linux_{asset}.tar.gz",
        "sha256": {
            "arm64": "8c62619c4303770342e7c7e75d168b6cc6efee4ad5e4b994980de7cf794d68e2",
            "amd64": "ae01c66b1a6dbf563667c63fbbd9986b3cfa3c98dd266ddee732f63e8af2e9d1",
        },
    },
    "worktrunk": {
        "url": "https://github.com/max-sixty/worktrunk/releases/download/v{version}/worktrunk-{asset}-unknown-linux-musl.tar.xz",
        "sha256": {
            "arm64": "92c68827a18b037c608b7728bcf7ce1d594771ac814bec7412a35129f276d4ae",
            "amd64": "e0dd5e5eb365890ddc7b255183c227e441fbb7da04cab5b72e54fa80fd21818b",
        },
        "strip": 1,
    },
}

# Every name below is published for aarch64 in the three repositories the
# pinned image enables (baseos, appstream, codeready-builder). The image
# already carries dnf, python3, curl, tar, gzip, find and which, and neither perl
# nor a Rust toolchain. gcc and make build Git; meson, ninja-build and libcap-devel
# build bubblewrap; catatonit is the lane's init; perl, patch, jq and Podman are what
# the hosted image already carries (Podman for its Quadlet generator); the hosted
# workflow installs libseccomp's counterpart itself.
DNF_PACKAGES = (
    "libseccomp",
    "ca-certificates", "git-core", "unzip",
    "diffutils", "findutils", "lsof", "xz", "util-linux", "procps-ng",
    "gcc", "make", "openssh-clients", "shadow-utils", "sudo", "hostname",
    "meson", "ninja-build", "libcap-devel",
    "zlib-devel", "curl-devel", "openssl-devel", "expat-devel", "pcre2-devel",
    "catatonit", "perl", "patch", "jq", "podman", "python3-pyyaml",
)

class Source(TypedDict):
    url: str
    sha256: str


# Built in the toolchain rather than unpacked. Upstream publishes a detached
# signature and no checksum file; each digest was recorded after that signature
# verified against the signer's key: bubblewrap on 2026-12-15, Git on 2026-12-16.
# The Git signature covers the uncompressed tar, and the key was read from two
# directories (keyserver.ubuntu.com and the block GitHub publishes for the signer).
SOURCES: dict[str, Source] = {
    "bubblewrap": {
        "url": "https://github.com/containers/bubblewrap/releases/download/"
                "v{version}/bubblewrap-{version}.tar.xz",
        "sha256": "c6347eaced49ac0141996f46bba3b089e5e6ea4408bc1c43bab9f2d05dd094e1",
    },
    "git": {
        "url": "https://www.kernel.org/pub/software/scm/git/git-{version}.tar.gz",
        "sha256": "fd0c0495427dc9ac445fdced8e36bb5eb6f233a14da5db3c6dfd8dcfa7f85761",
    },
}

TOOLS = "/opt/tools"
PATH = ":".join((
    f"{TOOLS}/node/bin", f"{TOOLS}/bun/bin", f"{TOOLS}/chezmoi", f"{TOOLS}/worktrunk",
    "/usr/local/sbin", "/usr/local/bin", "/usr/sbin", "/usr/bin", "/sbin:/bin",
))
OPENCODE_EXECUTABLE = f"{TOOLS}/bun/bin/opencode"

# The project's own environment lives outside the mounted source, so a run
# leaves the committed tree as it found it.
PROJECT_ENVIRONMENT = "/opt/venv"
PYTHON_INSTALL_DIR = "/opt/uv/python"
# The committed tree is mounted here, read-only and owned by root.
STAGED = "/src"
SNAPSHOT = "/snapshot"
RESULTS = "/ci-results"
# The dependency step's cache volume. It is mounted where the lane user can stat it, and it is
# named only for that step: lsof warns about a mounted file system it cannot stat, and the
# workspace removal checker then refuses to trust its inventory inside a container (one test of
# partition 2 skipped in the executor census while the cache sat under /root).
UV_CACHE = "/opt/uv-cache"
UV_CACHE_ENV = "UV_CACHE_DIR"
# The lane runs under UBI's container init: as PID 1 a plain command never reaps exited children.
INIT_ARGS = ("/usr/libexec/catatonit/catatonit", "--")
# Test temporary files live on a cache volume at this path, emptied before and after each lane.
SCRATCH = "/tmp"
# The lane user owns its own copy of the committed tree, as the hosted runner owns its checkout:
# the lifecycle helper refuses an adapter or a runtime file owned by another user. The copy
# lives on the scratch volume and leaves with it.
SOURCE = f"{SCRATCH}/source"
SWEEP = ["bash", "-c", "rm -rf -- /tmp/* /tmp/.[!.]* || true"]
# The lane's tests run as an ordinary user, as on the hosted image (uid 1001, passwordless
# sudo). Root is kept for the toolchain and the sweeps. The capability mode lifts the engine's
# syscall filter, under which no id can create a user namespace, and it grants the whole
# capability set to whichever id the engine starts: so the lane exec starts as root and becomes
# its user itself (LANE_ENTRY), and LANE_GATE verifies what the lane promises before its first
# test. The evidence sandbox, not setuid, refuses a user that arrives with a capability.
LANE_USER = "runner"
LANE_HOME = "/home/runner"
LANE_HOME_ENV = "HOME"
# How the lane becomes its user: permitted, effective, ambient and inheritable capabilities
# are cleared, and the bounding set stays so that the user's sudo works, as on the hosted runner.
LANE_ENTRY = ["setpriv", f"--reuid={LANE_USER}", f"--regid={LANE_USER}", "--init-groups", "--inh-caps=-all"]
# The lane's own premise. A refused lane names the reason at once, before any test runs,
# instead of at the test that first opens the evidence sandbox; a passed gate says what it
# verified, so every check log carries the lane's state.
LANE_GATE = r'''for name in CapInh CapPrm CapEff CapAmb; do
  value=$(awk -v name="$name" '$1 == name ":" {print $2}' /proc/self/status)
  if [ "$value" != 0000000000000000 ]; then
    echo "lane refused: the lane user holds $name=$value; the tests run as an ordinary user" >&2
    exit 3
  fi
done
echo "lane gate: the lane user holds no capability"'''
# Promised by a lane that runs with root capabilities on its exec: the evidence sandbox opens
# for the lane user. bwrap's own message precedes the refusal.
SANDBOX_PROBE = ("bwrap --unshare-user --disable-userns --unshare-pid --unshare-net --unshare-ipc"
                 " --die-with-parent --cap-drop ALL --ro-bind / / --proc /proc --dev /dev -- /bin/true")
SANDBOX_GATE = f"""if ! /usr/bin/{SANDBOX_PROBE}; then
  echo "lane refused: the evidence sandbox does not open for the lane user" >&2
  exit 3
fi
echo 'lane gate: the evidence sandbox opens for the lane user'"""
# Before a lane, as root: an empty, world-writable scratch, a results directory the lane user
# owns, and the lane user's copy of the verified tree with precompiled bytecode for the lifecycle
# helper, test suite and CI adapter (never private_dot_config or dot_agents, where chezmoi managed
# would surface nested __pycache__ directories). Any failure fails the lane.
PREPARE = ["bash", "-c", "set -e; " + SWEEP[2] + f"; chmod 1777 {SCRATCH}; mkdir -p {RESULTS};"
           f" chown {LANE_USER}:{LANE_USER} {RESULTS};"
           f" cp -a {STAGED} {SOURCE}"
           f" && {PROJECT_ENVIRONMENT}/bin/python -m compileall -q"
           f" {SOURCE}/dot_local/share/dotfiles-ai/dbsctrctl_core.py"
           f" {SOURCE}/tests {SOURCE}/.github"
           f" && chown -R {LANE_USER}:{LANE_USER} {SOURCE}"]
PARTITIONS = 8

# A check runs with root capabilities on its exec only after the capability census showed
# a need and the owner approved it. Each addition is a reviewed data change with an
# escalation record in the contract, not new code. The mode is what lifts the engine's
# syscall filter, under which no id can create a user namespace; it also hands the whole
# capability set to whichever id the engine starts, so the lane enters as root, drops to its
# user inside the exec, and its gate refuses to start until the user holds no capability.
# Partition 0: 2026-12-16, for one qualification run; partitions 1 to 3 and the contracts
# check: 2026-12-16, on the census of the replica; partitions 4 to 7: 2026-12-24, on the
# 8-shard method-split LPT rebalance.
PRIVILEGED_PARTITIONS: frozenset[int] = frozenset(range(8))
PRIVILEGED_CHECKS: frozenset[str] = frozenset({"contracts"})

CONTRACT_TESTS = (
    "tests/test_portable_distribution.py::test_public_tree_has_no_maintainer_identifiers",
    "tests/test_opencode_control_plane.py",
    "tests/test_dbsctr_lifecycle.py",
    "tests/test_dbsctrctl.py::DbsctrctlTest::test_evidence_descendants_cannot_write_original_paths",
    "tests/test_dbsctrctl.py::DbsctrctlTest::test_formatter_cannot_pass_by_rewriting_the_validation_candidate",
)


def asset_arch(arch: str) -> dict[str, str]:
    if arch not in ASSET_ARCH:
        raise ValueError(f"unsupported platform architecture: {arch}")
    return ASSET_ARCH[arch]


def artifact_name(shard: int, python: str = LANE_PYTHON, worktrunk: str = WORKTRUNK) -> str:
    """The directory name ``tests/ci_shard.py verify`` expects for one partition."""
    return f"pytest-{python}-{worktrunk}-{shard}"


def lock_entries(platforms: str | tuple[str, ...] = QUALIFIED_PLATFORMS) -> list[tuple]:
    """The workspace lock as data: one ``container.from`` entry per pinned tag and qualified platform."""
    selected = (platforms,) if isinstance(platforms, str) else tuple(platforms)
    if not selected or any(platform not in QUALIFIED_PLATFORMS for platform in selected):
        raise ValueError(f"unsupported platform: {platforms}")
    return sorted(
        (("", "container.from", [image, platform], digest, "pin")
         for platform in selected
         for image, digest in ((UBI_IMAGE, UBI_INDEX_DIGEST), (UV_IMAGE, UV_INDEX_DIGEST))),
        key=lambda entry: entry[2],
    )


def lock_lines(platforms: str | tuple[str, ...] = QUALIFIED_PLATFORMS) -> str:
    """Exactly the bytes the Dagger CLI writes for ``lock_entries``.

    The first line is a one-element array holding the version pair. The reader
    decodes that line as an array, requires exactly one element, and only then
    reads that element as the ``["version", "1"]`` pair.
    """
    rows = [[["version", "1"]], *[list(entry) for entry in lock_entries(platforms)]]
    return "\n".join(json.dumps(row, separators=(",", ":")) for row in rows)


def _download(name: str, version: str, arch: str) -> list[str]:
    spec = DOWNLOADS[name]
    asset = asset_arch(arch)[name]
    url = spec["url"].format(version=version, asset=asset)
    archive = url.rsplit("/", 1)[1]
    lines = [
        f'curl --fail --location --silent --show-error --retry 3 --proto "=https" --tlsv1.2 "{url}" --output "{archive}"',
        f'printf \'%s  %s\\n\' "{spec["sha256"][arch]}" "{archive}" | sha256sum --check --strict -',
    ]
    directory = f"{TOOLS}/{name}"
    if name == "bun":
        lines += [
            f'unzip -q "{archive}" -d "{directory}/unpack"',
            f'install -m 0755 "{directory}"/unpack/*/bun "{directory}/bin/bun"',
            f'rm -rf "{directory}/unpack"',
            f'ln -s bun "{directory}/bin/bunx"',
        ]
    elif name == "chezmoi":
        lines += [f'tar -xzf "{archive}" -C "{directory}"', f'chmod 0755 "{directory}/chezmoi"']
    else:
        lines += [f'tar -xJf "{archive}" -C "{directory}" --strip-components={spec["strip"]}',
                  f'chmod -R go+rX "{directory}"']
    return lines


def _build_bubblewrap() -> list[str]:
    """Fetch, verify and build bubblewrap into /usr/bin, non-setuid."""
    source = SOURCES["bubblewrap"]
    url = source["url"].format(version=BUBBLEWRAP)
    archive = url.rsplit("/", 1)[1]
    tree = f"bubblewrap-{BUBBLEWRAP}"
    return [
        f'curl --fail --location --silent --show-error --retry 3 --proto "=https" --tlsv1.2 "{url}" --output "{archive}"',
        f'printf \'%s  %s\\n\' "{source["sha256"]}" "{archive}" | sha256sum --check --strict -',
        f'tar -xJf "{archive}"',
        # 0.9.0 declares `typedef int bool`, which C23 rejects: pin the standard it was written for.
        # Build directory and source directory are both named: the script does not run inside the tree.
        f'CFLAGS=-std=gnu17 meson setup "{tree}/build" "{tree}" --prefix=/usr --buildtype=release -Dman=disabled'
        ' -Dtests=false -Dbash_completion=disabled -Dzsh_completion=disabled -Dselinux=disabled',
        f'ninja -C "{tree}/build"',
        f'ninja -C "{tree}/build" install',
        f'test "$(/usr/bin/bwrap --version)" = "bubblewrap {BUBBLEWRAP}"',
        # The evidence isolation contract requires a non-setuid, root-owned bwrap.
        'test -z "$(find /usr/bin/bwrap -perm -4000)" && test -z "$(find /usr/bin/bwrap -perm -022)"',
    ]


def _build_git() -> list[str]:
    """Fetch, verify and build Git into /usr/local, above the distribution's Git in PATH."""
    source = SOURCES["git"]
    url = source["url"].format(version=GIT)
    archive = url.rsplit("/", 1)[1]
    tree = f"git-{GIT}"
    # The Rust parts are optional until Git 3.0, and the image carries no Cargo. The system
    # file exists and is empty, as on a fresh distribution.
    flags = "prefix=/usr/local NO_TCLTK=YesPlease NO_GETTEXT=YesPlease NO_RUST=YesPlease NO_INSTALL_HARDLINKS=1"
    return [
        f'curl --fail --location --silent --show-error --retry 3 --proto "=https" --tlsv1.2 "{url}" --output "{archive}"',
        f'printf \'%s  %s\\n\' "{source["sha256"]}" "{archive}" | sha256sum --check --strict -',
        f'tar -xzf "{archive}"',
        f'make -C "{tree}" -j"$(nproc)" {flags} all',
        f'make -C "{tree}" {flags} install',
        'install -d -m 0755 /usr/local/etc && install -m 0644 /dev/null /usr/local/etc/gitconfig',
        f'test "$(/usr/local/bin/git --version)" = "git version {GIT}"',
        '/usr/local/bin/git credential capability',
        # The Forgejo transport trusts a Git at a fixed path only when it is root-owned
        # and not writable by group or others.
        'test -z "$(find /usr/local/bin/git -perm -4000)" && test -z "$(find /usr/local/bin/git -perm -022)"',
    ]

def toolchain_script(arch: str = "arm64") -> str:
    """Install and verify every pinned tool in the UBI base image."""
    asset_arch(arch)
    script = [
        "set -euo pipefail",
        f'dnf -y install {" ".join(DNF_PACKAGES)}',
        "dnf -y clean all",
        f"test -x {INIT_ARGS[0]}",
        # A machine ID, as every real system has: evidence bindings derive from it.
        "[ -s /etc/machine-id ] || systemd-machine-id-setup >/dev/null 2>&1",
        "grep -Eq '^[0-9a-f]{32}$' /etc/machine-id",
        # The lane's ordinary user, as on the hosted image: uid 1001, a home, passwordless sudo.
        "useradd --create-home --uid 1001 --user-group --shell /bin/bash runner",
        "printf 'runner ALL=(ALL) NOPASSWD:ALL\\n' > /etc/sudoers.d/runner && chmod 0440 /etc/sudoers.d/runner",
        f"mkdir -p {RESULTS} && chown {LANE_USER}:{LANE_USER} {RESULTS}",
        f'mkdir -p {TOOLS}/node {TOOLS}/bun/bin {TOOLS}/chezmoi {TOOLS}/worktrunk {PYTHON_INSTALL_DIR}',
        "cd /tmp",
    ]
    script += _download("node", NODE, arch)
    script += [f'test "$({TOOLS}/node/bin/node --version)" = "v{NODE}"']
    script += _download("bun", BUN, arch)
    script += [
        f'test "$({TOOLS}/bun/bin/bun --version)" = "{BUN}"',
        f'test "$(BUN_INSTALL={TOOLS}/bun {TOOLS}/bun/bin/bun pm bin -g)" = "{TOOLS}/bun/bin"',
    ]
    script += _download("chezmoi", CHEZMOI, arch)
    # The release binary also prints its commit, build time and builder, as test.yml knows.
    script += [f'"{TOOLS}/chezmoi/chezmoi" --version | grep -q "chezmoi version v{CHEZMOI}"']
    script += _download("worktrunk", WORKTRUNK, arch)
    script += [f'test "$({TOOLS}/worktrunk/wt --version)" = "wt v{WORKTRUNK}"']
    script += _build_bubblewrap()
    script += _build_git()
    script += [
        f'BUN_INSTALL={TOOLS}/bun {TOOLS}/bun/bin/bun install --global opencode-ai@{OPENCODE}',
        # OpenCode 1.19.4 prints a bare version, as tests/test_dbsctr_rnd.py expects
        # from the same binary; the "opencode v" prefix belongs to the 2.x line.
        f'test "$({OPENCODE_EXECUTABLE} --version)" = "{OPENCODE}"',
        f'UV_PYTHON_DOWNLOADS=manual UV_PYTHON_INSTALL_DIR={PYTHON_INSTALL_DIR} uv python install {PYTHON}',
        f'test "$(UV_PYTHON_INSTALL_DIR={PYTHON_INSTALL_DIR} uv python find {PYTHON})" != ""',
        # The lane user reads the toolchain and owns its results directory. The environment
        # does not exist yet: lane_user_check proves the user can read it once it does.
        "chmod -R go+rX /opt/tools /opt/uv",
        f"su -s /bin/bash {LANE_USER} -c 'test -w {RESULTS} && test -x /opt/tools/worktrunk/wt'",
        # The hosted image keeps the Quadlet generator at /usr/lib/podman/quadlet; UBI keeps it
        # under /usr/libexec. Link the hosted path, so the same test runs against the same units.
        "mkdir -p /usr/lib/podman && ln -sfn /usr/libexec/podman/quadlet /usr/lib/podman/quadlet",
        "test -x /usr/lib/podman/quadlet",
        "rm -rf /tmp/*",
    ]
    return "\n".join(script) + "\n"


def base_environment() -> dict[str, str]:
    return {
        "PATH": PATH,
        "LANG": "C.UTF-8",
        "BUN_INSTALL": f"{TOOLS}/bun",
        "UV_PYTHON_INSTALL_DIR": PYTHON_INSTALL_DIR,
        "UV_PYTHON_DOWNLOADS": "never",
        "UV_PROJECT_ENVIRONMENT": PROJECT_ENVIRONMENT,
        "UV_LINK_MODE": "copy",
        "UV_NO_PROGRESS": "1",
    }


def dependency_command() -> list[str]:
    """Install the repository's locked test group; the same command test.yml runs."""
    return ["uv", "sync", "--frozen", "--group", "test", "--python", PYTHON]


def lane_user_check() -> list[str]:
    """Prove the lane user can read the environment that was just installed."""
    return ["bash", "-ec", f"chmod -R go+rX /opt/venv && su -s /bin/bash {LANE_USER} -c 'test -x /opt/venv/bin/python'"]


def dependency_check() -> list[str]:
    """Prove the installed interpreter is the exact stable CPython the lane names."""
    code = "import sys; print('.'.join(map(str, sys.version_info[:3])))"
    return ["bash", "-ec", f'test "$({PROJECT_ENVIRONMENT}/bin/python -I -B -c "{code}")" = "{PYTHON}"']


def as_lane_user(command: list[str], *, sandbox: bool) -> list[str]:
    """The lane's entry: become the ordinary user, prove the lane's premise, then run its command.

    The lane exec starts as root, because under the capability mode the engine grants the
    whole capability set to whichever id it starts (with_user would hand all of it to the
    user). The entry drops every capability the user could hold, the gate refuses the lane
    unless it holds none and, where the lane promises it, unless the evidence sandbox opens.
    """
    gate = LANE_GATE + (f"\n{SANDBOX_GATE}" if sandbox else "")
    return [*LANE_ENTRY, "bash", "-ec", gate + '\nexec "$@"', "lane", *command]


def lane_environment(snapshot_sha256: str, shard: int | None = None) -> dict[str, str]:
    # Leave PYTHONPYCACHEPREFIX unset: continuous_validation.generation forbids
    # Python import/cache environment variables, and /tmp/source already lives on
    # the engine-backed SCRATCH volume while /opt/venv is read-only to runner.
    environment = {
        "CI_SNAPSHOT_MANIFEST": f"{SNAPSHOT}/snapshot.json",
        "CI_SNAPSHOT_SHA256": snapshot_sha256,
        "PYTEST_ADDOPTS": "",
        "PYTEST_PLUGINS": "",
        "TMPDIR": SCRATCH,
    }
    if shard is not None:
        environment.update({
            "CI_PYTHON_VERSION": LANE_PYTHON,
            "CI_WORKTRUNK_VERSION": WORKTRUNK,
            "CI_SHARD": str(shard),
            "DBSCTR_OPENCODE_NATIVE_TEST_EXECUTABLE": OPENCODE_EXECUTABLE,
        })
    return environment


def uv_run(*arguments: str) -> list[str]:
    return ["uv", "run", "--frozen", "--python", LANE_PYTHON, "--group", "test", *arguments]


def contract_command() -> list[str]:
    """The publication and instruction contracts, as the hosted workflow runs them."""
    return uv_run("pytest", *CONTRACT_TESTS, "-q")


def dependency_audit_command() -> list[str]:
    """The dependency-lane audit unit tests and duplicate-pin check, offline."""
    return [
        "bash", "-ec",
        "/usr/bin/python3 -I -B -m unittest discover -s .github/ci -v"
        " && /usr/bin/python3 -I -B .github/ci/audit-dependency-lanes.py",
    ]


def rhel_smoke_command() -> list[str]:
    """The UBI 10 RHEL remote-user install, render and update smoke on linux/amd64."""
    script = (
        "set -euo pipefail; "
        + " ".join(uv_run("pytest", "tests/test_codex_runtime_state.py", "-q"))
        + "; public=/tmp/dotfiles-ai-public; rm -rf \"$public\"; install -d -m 0755 \"$public\"; "
        "tar -cf - . | tar --no-same-owner -xf - -C \"$public\"; "
        "env -i PATH=\"$PATH\" git init -q --initial-branch=main \"$public\"; "
        "git -C \"$public\" -c user.name=CI -c user.email=ci@example.invalid add -A; "
        "git -C \"$public\" -c user.name=CI -c user.email=ci@example.invalid commit -q -m baseline; "
        "env -i PATH=\"$PATH\" GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0='*' "
        "\"$public/tests/rhel_target_smoke.sh\" \"$public\"; "
        "PATH=\"/home/you/.local/bin:$PATH\" "
        + " ".join(uv_run(
            "pytest",
            "tests/test_rhel_target.py",
            "tests/test_remote_user_environment.py",
            "tests/test_remote_agent_hold.py",
            "tests/test_remote_agent_watchdog.py",
            "-q",
        ))
    )
    return ["bash", "-c", script]


def _shard_arguments(kind: str, repository: str, commit: str, run_id: str, attempt: str,
                     snapshot_sha256: str, shard: int | None) -> list[str]:
    arguments = [
        "python", "tests/ci_shard.py", kind,
        "--python-version", LANE_PYTHON, "--worktrunk-version", WORKTRUNK,
        "--repository", repository, "--commit", commit, "--run-id", run_id, "--attempt", attempt,
        "--snapshot", f"{SNAPSHOT}/snapshot.json", "--snapshot-sha256", snapshot_sha256,
        "--source", SOURCE,
    ]
    if shard is None:
        return arguments + ["--output", RESULTS, "--workers-result", "success"]
    return arguments + ["--shard", str(shard), "--output", f"{RESULTS}/{artifact_name(shard)}"]


def partition_command(repository: str, commit: str, run_id: str, attempt: str,
                      snapshot_sha256: str, shard: int) -> list[str]:
    return uv_run(*_shard_arguments("run", repository, commit, run_id, attempt, snapshot_sha256, shard))


def aggregate_command(repository: str, commit: str, run_id: str, attempt: str,
                      snapshot_sha256: str) -> list[str]:
    return uv_run(*_shard_arguments("verify", repository, commit, run_id, attempt, snapshot_sha256, None))


def check_names() -> list[str]:
    """The module's check names in execution order."""
    return [
        "contracts",
        "dependency-audit",
        "rhel-smoke",
        *[f"shard-{shard}" for shard in range(PARTITIONS)],
        "aggregate",
        "full",
    ]
