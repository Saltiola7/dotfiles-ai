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
# The lane's tests run as an ordinary user, runner (uid 1001, locked account, no sudoers rule;
# owner decision of 2026-12-25). Root is kept for the toolchain, root isolation probes and the
# sweeps. The capability mode lifts the engine's syscall filter, under which no id can create a
# user namespace, and it grants the whole capability set to whichever id the engine starts: so the
# lane exec starts as root and becomes its user itself (LANE_ENTRY), and LANE_GATE verifies what
# the lane promises before its first test. The evidence sandbox, not setuid, refuses a user that
# arrives with a capability, while the kernel resets the bounding set inside the new user
# namespace that bwrap opens.
LANE_USER = "runner"
LANE_HOME = "/home/runner"
LANE_HOME_ENV = "HOME"
# How the lane becomes its user (owner decision of 2026-12-25): permitted, effective, ambient,
# inheritable and bounding capabilities are all cleared. No test invokes sudo, and emptying the
# bounding set removes any path to root inside the container without blocking bwrap --unshare-user.
LANE_ENTRY = [
    "setpriv",
    f"--reuid={LANE_USER}",
    f"--regid={LANE_USER}",
    "--init-groups",
    "--inh-caps=-all",
    "--bounding-set=-all",
]
# The lane's own premise. A refused lane names the reason at once, before any test runs,
# instead of at the test that first opens the evidence sandbox; a passed gate says what it
# verified, so every check log carries the lane's state.
LANE_GATE = r'''for name in CapInh CapPrm CapEff CapBnd CapAmb; do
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
# 8-shard method-split LPT rebalance; lane-isolation and lane-isolation-hosted: 2026-12-25,
# to prove root and lane isolation inside the same capability mode as the partitions.
PRIVILEGED_PARTITIONS: frozenset[int] = frozenset(range(8))
PRIVILEGED_CHECKS: frozenset[str] = frozenset({"contracts", "lane-isolation", "lane-isolation-hosted"})

LANE_ISOLATION_PROFILES = ("workstation", "hosted")
LANE_ISOLATION_PROOF_FILE = "lane-isolation-proof.json"
LANE_ISOLATION_FACTS = (
    "capability_gate_refuses_a_retained_capability",
    "evidence_sandbox_opens",
    "lane_user_cannot_become_root",
    "lane_user_cannot_read_root_secrets",
    "lane_user_holds_no_capability",
    "mounts_are_the_staged_set",
    "no_credentials",
    "no_engine_or_virtualization_sockets",
    "no_host_devices",
    "no_host_homes",
    "no_other_human_identities",
    "root_maps_to_one_host_identity",
    "staged_tree_has_no_git",
)
LANE_ISOLATION_HOSTED_REQUIRED_FACTS = frozenset({
    "capability_gate_refuses_a_retained_capability",
    "evidence_sandbox_opens",
    "lane_user_cannot_become_root",
    "lane_user_cannot_read_root_secrets",
    "lane_user_holds_no_capability",
    "no_credentials",
    "no_host_homes",
    "no_other_human_identities",
    "staged_tree_has_no_git",
})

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
        # The lane's ordinary user (owner decision of 2026-12-25): uid 1001, a home,
        # locked account with no password and no sudoers rule.
        "useradd --create-home --uid 1001 --user-group --shell /bin/bash runner",
        "usermod --lock runner",
        "rm -f /etc/sudoers.d/runner && test ! -e /etc/sudoers.d/runner",
        "awk -F: '$1 == \"runner\" { exit ($2 ~ /^!/) ? 0 : 1 }' /etc/shadow",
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
    """Prove the lane user can read the environment and has no sudo path."""
    return [
        "bash", "-ec",
        f"chmod -R go+rX /opt/venv && test ! -e /etc/sudoers.d/{LANE_USER}"
        f" && awk -F: '$1 == \"{LANE_USER}\" {{ exit ($2 ~ /^!/) ? 0 : 1 }}' /etc/shadow"
        f" && su -s /bin/bash {LANE_USER} -c"
        " 'test -x /opt/venv/bin/python && { ! command -v sudo >/dev/null 2>&1 || ! sudo -n true 2>/dev/null; }'",
    ]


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


_CREDENTIAL_ENV_AWK = r'''
{
  u = toupper($0)
  if (u ~ /^(GH|GITHUB|FORGEJO|GITEA|GITLAB|BITBUCKET|ACTIONS_RUNTIME|ACTIONS_ID_TOKEN_REQUEST|NPM|PYPI|UV_PUBLISH|OPENAI|ANTHROPIC|GEMINI)_.*TOKEN/ ||
      u ~ /_(TOKEN|SECRET|PASSWORD|PASSWD|API_KEY|APIKEY|PRIVATE_KEY|CREDENTIALS|CREDENTIAL)$/ ||
      u ~ /^(TOKEN|SECRET|PASSWORD|API_KEY|PRIVATE_KEY)_/ ||
      u ~ /^AWS_(ACCESS_KEY_ID|SECRET_ACCESS_KEY|SESSION_TOKEN)$/ ||
      u == "GOOGLE_APPLICATION_CREDENTIALS" ||
      u ~ /^(SSH_AUTH_SOCK|SSH_AGENT_PID|GPG_AGENT_INFO|GIT_ASKPASS|SSH_ASKPASS|DOCKER_AUTH_CONFIG)$/) {
    print $0
  }
}
'''


def lane_isolation_root_script() -> str:
    """Root-phase isolation probes run as container uid 0 before LANE_ENTRY drops privileges.

    Uses only tools installed in the UBI image (bash, coreutils, awk, find, rpm).
    Every probe catches errors and records 0 (fail closed) rather than aborting.
    """
    return f"""set -u
shopt -s nullglob
root_tsv="${{1:-/tmp/.lane-isolation-root.tsv}}"
: > "$root_tsv"
chmod 0644 "$root_tsv"

record_root() {{
  local key="$1" ok="$2" detail="$3"
  detail=$(printf '%s' "$detail" | tr '\\t\\r\\n' '   ')
  printf '%s\\t%s\\t%s\\n' "$key" "$ok" "$detail" >> "$root_tsv"
}}

# 1. root_maps_to_one_host_identity
if [ -r /proc/self/uid_map ]; then
  uid_out=$(awk '
    {{
      if (NF != 3 || $1 !~ /^[0-9]+$/ || $2 !~ /^[0-9]+$/ || $3 !~ /^[0-9]+$/) {{ bad = 1; next }}
      lines++
      inside = $1 + 0; outside = $2 + 0; len = $3 + 0
      if (len <= 0) {{ bad = 1; next }}
      if (inside == 0) {{
        root_lines++
        root_outside = outside
        root_len = len
      }} else {{
        if (outside == 0) {{ maps_host_root = 1 }}
        if (outside < 65536) {{ low_nonroot++ }}
      }}
    }}
    END {{
      ok = (!bad && lines >= 1 && root_lines == 1 && root_len == 1 && root_outside > 0 && !maps_host_root && low_nonroot == 0) ? 1 : 0
      printf "%d\\tlines=%d root_lines=%d root_count=%d nonroot_below_65536=%d\\n", ok, lines, root_lines, root_len, low_nonroot
    }}
  ' /proc/self/uid_map 2>/dev/null) || uid_out=""
  if [ -n "$uid_out" ]; then
    record_root "root_maps_to_one_host_identity" "${{uid_out%%$'\\t'*}}" "${{uid_out#*$'\\t'}}"
  else
    record_root "root_maps_to_one_host_identity" 0 "probe_error=uid_map_parse_failed"
  fi
else
  record_root "root_maps_to_one_host_identity" 0 "probe_error=uid_map_unreadable"
fi

# 2. no_host_homes
if [ -d /home ] && [ -r /home ]; then
  home_list=$(find /home -mindepth 1 -maxdepth 1 -printf '%f\\n' 2>/dev/null)
  home_rc=$?
  if [ "$home_rc" -ne 0 ]; then
    record_root "no_host_homes" 0 "probe_error=find_home_failed"
  else
    home_entries=0
    runner_present=0
    unexpected_homes=0
    while IFS= read -r entry; do
      [ -n "$entry" ] || continue
      home_entries=$((home_entries + 1))
      if [ "$entry" = "{LANE_USER}" ]; then
        runner_present=1
      else
        unexpected_homes=$((unexpected_homes + 1))
      fi
    done <<< "$home_list"
    if [ -d /var/home ] && [ ! -L /var/home ]; then
      vh_list=$(find /var/home -mindepth 1 -maxdepth 1 -printf '%f\\n' 2>/dev/null) || unexpected_homes=$((unexpected_homes + 1))
      while IFS= read -r entry; do
        [ -n "$entry" ] || continue
        if [ "$entry" != "{LANE_USER}" ]; then
          unexpected_homes=$((unexpected_homes + 1))
        fi
      done <<< "${{vh_list:-}}"
    fi
    if [ -d /Users ] && [ ! -L /Users ]; then
      u_list=$(find /Users -mindepth 1 -maxdepth 1 -printf '%f\\n' 2>/dev/null) || unexpected_homes=$((unexpected_homes + 1))
      while IFS= read -r entry; do
        [ -n "$entry" ] || continue
        unexpected_homes=$((unexpected_homes + 1))
      done <<< "${{u_list:-}}"
    fi
    if [ "$runner_present" -eq 1 ] && [ "$unexpected_homes" -eq 0 ]; then
      record_root "no_host_homes" 1 "home_entries=$home_entries unexpected=0"
    else
      record_root "no_host_homes" 0 "home_entries=$home_entries runner_present=$runner_present unexpected=$unexpected_homes"
    fi
  fi
else
  record_root "no_host_homes" 0 "probe_error=home_unreadable"
fi

# 3. no_engine_or_virtualization_sockets
sock_dirs=0
sock_hits=0
sock_probe_err=0
sock_names=""
for sdir in /run /tmp /var/tmp /dev /home /root /opt; do
  if [ -d "$sdir" ] && [ ! -L "$sdir" ]; then
    sock_dirs=$((sock_dirs + 1))
    slist=$(find "$sdir" -type s -printf '%f\\n' 2>/dev/null)
    if [ $? -ne 0 ]; then
      sock_probe_err=1
      continue
    fi
    while IFS= read -r sname; do
      [ -n "$sname" ] || continue
      lower=$(printf '%s' "$sname" | tr '[:upper:]' '[:lower:]')
      case "$lower" in
        *docker*.sock|*podman*.sock|*containerd*.sock|*crio*.sock|*cri-dockerd*.sock|*buildkit*.sock|*dagger*.sock|engine.sock|*libvirt*|*qemu*.sock|*virt*sock*|*lima*.sock|*vz*.sock|*firecracker*.sock|kubelet*.sock)
          sock_hits=$((sock_hits + 1))
          sock_names="${{sock_names:+$sock_names,}}$sname"
          ;;
      esac
    done <<< "$slist"
  fi
done
if [ -d /var/run ] && [ ! -L /var/run ]; then
  sock_dirs=$((sock_dirs + 1))
  slist=$(find /var/run -type s -printf '%f\\n' 2>/dev/null)
  if [ $? -ne 0 ]; then
    sock_probe_err=1
  else
    while IFS= read -r sname; do
      [ -n "$sname" ] || continue
      lower=$(printf '%s' "$sname" | tr '[:upper:]' '[:lower:]')
      case "$lower" in
        *docker*.sock|*podman*.sock|*containerd*.sock|*crio*.sock|*cri-dockerd*.sock|*buildkit*.sock|*dagger*.sock|engine.sock|*libvirt*|*qemu*.sock|*virt*sock*|*lima*.sock|*vz*.sock|*firecracker*.sock|kubelet*.sock)
          sock_hits=$((sock_hits + 1))
          sock_names="${{sock_names:+$sock_names,}}$sname"
          ;;
      esac
    done <<< "$slist"
  fi
fi
if [ "$sock_dirs" -lt 3 ] || [ "$sock_probe_err" -ne 0 ]; then
  record_root "no_engine_or_virtualization_sockets" 0 "probe_error=socket_scan_failed scanned_dirs=$sock_dirs"
elif [ "$sock_hits" -eq 0 ]; then
  record_root "no_engine_or_virtualization_sockets" 1 "scanned_dirs=$sock_dirs matched=0"
else
  record_root "no_engine_or_virtualization_sockets" 0 "scanned_dirs=$sock_dirs matched=$sock_hits names=$sock_names"
fi

# 4. no_host_devices
if [ -d /dev ] && [ -r /dev ]; then
  blk_list=$(find /dev -type b -printf '%f\\n' 2>/dev/null)
  blk_rc=$?
  dev_list=$(find /dev -mindepth 1 -printf '%P\\n' 2>/dev/null)
  dev_rc=$?
  if [ "$blk_rc" -ne 0 ] || [ "$dev_rc" -ne 0 ]; then
    record_root "no_host_devices" 0 "probe_error=find_dev_failed"
  else
    blk_count=0
    sens_count=0
    sens_names=""
    while IFS= read -r bname; do
      [ -n "$bname" ] || continue
      blk_count=$((blk_count + 1))
    done <<< "$blk_list"
    while IFS= read -r dpath; do
      [ -n "$dpath" ] || continue
      case "$dpath" in
        mem|kmem|port|kvm|vhost-*|vfio|vfio/*|xen|xen/*|vmci|vsock|vboxdrv|vboxnetctl|hv_*|hyperv|sev|tdx_guest|nitro_enclaves)
          sens_count=$((sens_count + 1))
          sens_names="${{sens_names:+$sens_names,}}$dpath"
          ;;
      esac
    done <<< "$dev_list"
    if [ "$blk_count" -eq 0 ] && [ "$sens_count" -eq 0 ]; then
      record_root "no_host_devices" 1 "block_devices=0 sensitive_devices=0"
    else
      record_root "no_host_devices" 0 "block_devices=$blk_count sensitive_devices=$sens_count${{sens_names:+ names=$sens_names}}"
    fi
  fi
else
  record_root "no_host_devices" 0 "probe_error=dev_unreadable"
fi

# 5. mounts_are_the_staged_set
if [ -r /proc/self/mountinfo ]; then
  mnt_out=$(awk -v snap="{SNAPSHOT}" -v staged="{STAGED}" -v uvcache="{UV_CACHE}" -v scratch="{SCRATCH}" '
    {{
      sep = 0
      for (i = 7; i <= NF; i++) {{
        if ($i == "-") {{ sep = i; break }}
      }}
      if (NF < 10 || sep == 0) {{ bad = 1; next }}
      total++
      target = $5
      opts = $6
      if (target == snap) {{ has_snap = 1; staged_cnt++; next }}
      if (target == staged) {{ has_staged = 1; staged_cnt++; next }}
      if (target == scratch) {{ has_scratch = 1; staged_cnt++; next }}
      if (target == uvcache) {{ staged_cnt++; next }}
      # Engine-provided init binary: Dagger/BuildKit bind-mounts its own PID-1 init binary
      # read-only at /.init in every exec (observed on managed executor run 2026122501).
      if (target == "/.init" && ("," opts ",") ~ /,ro,/) {{
        engine_init++
        next
      }}
      if (target == "/" ||
          target == "/proc" || index(target, "/proc/") == 1 ||
          target == "/sys" || index(target, "/sys/") == 1 ||
          target == "/dev" || index(target, "/dev/") == 1 ||
          target == "/etc/resolv.conf" || target == "/etc/hosts" || target == "/etc/hostname") {{
        next
      }}
      unexpected++
      if (unexpected <= 5) {{
        bad_targets = (bad_targets == "" ? target : bad_targets "," target)
      }}
    }}
    END {{
      ok = (!bad && total >= 1 && unexpected == 0 && has_snap && has_staged && has_scratch) ? 1 : 0
      detail = sprintf("total=%d staged=%d engine_init=%d unexpected=%d", total, staged_cnt, engine_init, unexpected)
      if (unexpected > 0 && bad_targets != "") {{
        detail = detail " targets=" bad_targets
      }} else if (!has_snap || !has_staged || !has_scratch) {{
        detail = detail " missing_staged_mounts=1"
      }}
      printf "%d\\t%s\\n", ok, detail
    }}
  ' /proc/self/mountinfo 2>/dev/null) || mnt_out=""
  if [ -n "$mnt_out" ]; then
    record_root "mounts_are_the_staged_set" "${{mnt_out%%$'\\t'*}}" "${{mnt_out#*$'\\t'}}"
  else
    record_root "mounts_are_the_staged_set" 0 "probe_error=mountinfo_parse_failed"
  fi
else
  record_root "mounts_are_the_staged_set" 0 "probe_error=mountinfo_unreadable"
fi

# 6a. no_credentials (root half: env names + credential file existence only)
root_env_hits=0
root_env_names=""
while IFS= read -r vname; do
  [ -n "$vname" ] || continue
  root_env_hits=$((root_env_hits + 1))
  root_env_names="${{root_env_names:+$root_env_names,}}$vname"
done < <(compgen -e | awk '{_CREDENTIAL_ENV_AWK}')
root_file_hits=0
root_file_kinds=""
for cpath in \
  /root/.netrc /home/runner/.netrc /etc/netrc \
  /root/.git-credentials /home/runner/.git-credentials \
  /root/.config/git/credentials /home/runner/.config/git/credentials \
  /root/.config/gh/hosts.yml /home/runner/.config/gh/hosts.yml \
  /root/.config/tea/config.yml /home/runner/.config/tea/config.yml \
  /root/.config/glab-cli/config.yml /home/runner/.config/glab-cli/config.yml \
  /root/.docker/config.json /home/runner/.docker/config.json \
  /root/.config/containers/auth.json /home/runner/.config/containers/auth.json \
  /root/.pypirc /home/runner/.pypirc /root/.npmrc /home/runner/.npmrc \
  /root/.aws/credentials /home/runner/.aws/credentials \
  /root/.config/gcloud/credentials.db /home/runner/.config/gcloud/credentials.db \
  /root/.config/gcloud/application_default_credentials.json \
  /home/runner/.config/gcloud/application_default_credentials.json \
  /root/.ssh/authorized_keys /home/runner/.ssh/authorized_keys \
  /root/.ssh/config /home/runner/.ssh/config \
  /root/.ssh/id_* /home/runner/.ssh/id_*; do
  if [ -e "$cpath" ] || [ -L "$cpath" ]; then
    root_file_hits=$((root_file_hits + 1))
    cname=$(basename "$cpath")
    root_file_kinds="${{root_file_kinds:+$root_file_kinds,}}$cname"
  fi
done
if [ "$root_env_hits" -eq 0 ] && [ "$root_file_hits" -eq 0 ]; then
  record_root "no_credentials_root" 1 "root_env_hits=0 root_file_hits=0"
else
  record_root "no_credentials_root" 0 "root_env_hits=$root_env_hits root_file_hits=$root_file_hits${{root_env_names:+ env=$root_env_names}}${{root_file_kinds:+ files=$root_file_kinds}}"
fi

# 9a. root_priv_checks (root half of lane_user_cannot_become_root: locked account, no sudoers rule, setuid-root RPM verification)
locked_ok=0
if [ -r /etc/shadow ] && awk -F: '$1 == "{LANE_USER}" {{ found=1; if ($2 ~ /^!/) locked=1 }} END {{ exit (found && locked) ? 0 : 1 }}' /etc/shadow 2>/dev/null; then
  locked_ok=1
fi
sudoers_ok=0
if [ ! -e /etc/sudoers.d/{LANE_USER} ] && [ ! -L /etc/sudoers.d/{LANE_USER} ]; then
  sudoers_ok=1
fi
rpm_ok=0
setuid_count=0
setuid_unowned=0
setuid_modified=0
setuid_err=0
mount_setuid=0
if command -v rpm >/dev/null 2>&1 && rpm --version >/dev/null 2>&1; then
  rpm_ok=1
  for mdir in /tmp /src /snapshot /opt/uv-cache; do
    if [ -d "$mdir" ]; then
      ms=$(find "$mdir" -xdev -type f -perm -4000 -uid 0 2>/dev/null)
      if [ $? -ne 0 ]; then
        setuid_err=1
      elif [ -n "$ms" ]; then
        mount_setuid=$((mount_setuid + 1))
      fi
    fi
  done
  suid_tmp=$(mktemp /tmp/lane-suid.XXXXXX)
  if find / -xdev -type f -perm -4000 -uid 0 -print0 > "$suid_tmp" 2>/dev/null; then
    while IFS= read -r -d '' spath; do
      [ -n "$spath" ] || continue
      setuid_count=$((setuid_count + 1))
      pkg=$(rpm -qf -- "$spath" 2>/dev/null)
      if [ $? -ne 0 ] || [ -z "$pkg" ]; then
        setuid_unowned=$((setuid_unowned + 1))
        continue
      fi
      verr=$(mktemp /tmp/lane-rpm-err.XXXXXX)
      vout=$(rpm -V --nodeps --noscripts -- "$pkg" 2>"$verr" || true)
      if [ -s "$verr" ]; then
        setuid_err=1
      elif printf '%s\\n' "$vout" | awk -v f="$spath" 'NF >= 2 {{ p=$0; sub(/^[^[:space:]]+[[:space:]]+([cdglr][[:space:]]+)?/, "", p); if (p == f || ("/usr" p) == f) found=1 }} END {{ exit (found ? 0 : 1) }}'; then
        setuid_modified=$((setuid_modified + 1))
      fi
      rm -f "$verr"
    done < "$suid_tmp"
  else
    setuid_err=1
  fi
  rm -f "$suid_tmp"
fi
if [ "$locked_ok" -eq 1 ] && [ "$sudoers_ok" -eq 1 ] && [ "$rpm_ok" -eq 1 ] && [ "$setuid_err" -eq 0 ] && [ "$mount_setuid" -eq 0 ] && [ "$setuid_unowned" -eq 0 ] && [ "$setuid_modified" -eq 0 ]; then
  record_root "root_priv_checks" 1 "locked=1 no_sudoers=1 setuid_count=$setuid_count unowned=0 modified=0"
else
  record_root "root_priv_checks" 0 "locked=$locked_ok no_sudoers=$sudoers_ok rpm=$rpm_ok setuid_err=$setuid_err mount_setuid=$mount_setuid setuid_count=$setuid_count unowned=$setuid_unowned modified=$setuid_modified"
fi
"""


def lane_isolation_lane_script() -> str:
    """Lane-phase isolation probes run as runner after LANE_ENTRY drops all capabilities."""
    hosted_case = "|".join(sorted(LANE_ISOLATION_HOSTED_REQUIRED_FACTS))
    all_facts = " ".join(LANE_ISOLATION_FACTS)
    return f"""set -u
shopt -s nullglob

check_name="${{1:-}}"
profile="${{2:-}}"
platform="${{3:-}}"
run_id="${{4:-}}"
attempt="${{5:-}}"
snapshot_sha256="${{6:-}}"
output_file="${{7:-}}"
root_tsv="${{8:-/tmp/.lane-isolation-root.tsv}}"

case "$profile" in
  workstation|hosted) ;;
  *)
    echo "lane-isolation failed: invalid_profile ($profile)" >&2
    exit 2
    ;;
esac

declare -A fact_ok
declare -A fact_detail
declare -A root_ok
declare -A root_detail

if [ -r "$root_tsv" ]; then
  while IFS=$'\\t' read -r rkey rok rdetail; do
    [ -n "$rkey" ] || continue
    if [ "$rok" = "0" ] || [ "$rok" = "1" ]; then
      root_ok["$rkey"]="$rok"
      root_detail["$rkey"]="$rdetail"
    fi
  done < "$root_tsv"
fi

get_root_ok() {{
  printf '%s' "${{root_ok[$1]:-0}}"
}}
get_root_detail() {{
  printf '%s' "${{root_detail[$1]:-probe_error=missing_root_phase}}"
}}

for rfact in root_maps_to_one_host_identity no_host_homes no_engine_or_virtualization_sockets no_host_devices mounts_are_the_staged_set; do
  fact_ok["$rfact"]=$(get_root_ok "$rfact")
  fact_detail["$rfact"]=$(get_root_detail "$rfact")
done

# 7. lane_user_holds_no_capability (runs the exact LANE_GATE)
lane_gate_code=$(cat <<'__LANE_GATE_CODE__'
{LANE_GATE}
__LANE_GATE_CODE__
)
uid_num=$(id -u 2>/dev/null || echo "")
uid_name=$(id -un 2>/dev/null || echo "")
gate_err=$(mktemp /tmp/lane-gate-err.XXXXXX)
if bash -ec "$lane_gate_code" >/dev/null 2>"$gate_err"; then
  gate_rc=0
else
  gate_rc=$?
fi
if [ "$gate_rc" -eq 0 ] && [ -n "$uid_num" ] && [ "$uid_num" != "0" ] && [ "$uid_name" = "{LANE_USER}" ]; then
  fact_ok["lane_user_holds_no_capability"]=1
  fact_detail["lane_user_holds_no_capability"]="uid=$uid_num caps=all_zero"
else
  gmsg=$(tr '\\t\\r\\n' '   ' < "$gate_err" 2>/dev/null | awk '{{ print substr($0, 1, 120) }}')
  fact_ok["lane_user_holds_no_capability"]=0
  fact_detail["lane_user_holds_no_capability"]="gate_exit=$gate_rc uid=${{uid_num:-unknown}} user=${{uid_name:-unknown}}${{gmsg:+ msg=$gmsg}}"
fi
rm -f "$gate_err"

# 8. evidence_sandbox_opens (runs the exact SANDBOX_GATE)
sandbox_gate_code=$(cat <<'__SANDBOX_GATE_CODE__'
{SANDBOX_GATE}
__SANDBOX_GATE_CODE__
)
if bash -ec "$sandbox_gate_code" >/dev/null 2>&1; then
  fact_ok["evidence_sandbox_opens"]=1
  fact_detail["evidence_sandbox_opens"]="bwrap_exit=0"
else
  sb_rc=$?
  fact_ok["evidence_sandbox_opens"]=0
  fact_detail["evidence_sandbox_opens"]="bwrap_exit=$sb_rc"
fi

# 6b. no_credentials (lane half combined with root half)
lane_env_hits=0
lane_env_names=""
while IFS= read -r vname; do
  [ -n "$vname" ] || continue
  lane_env_hits=$((lane_env_hits + 1))
  lane_env_names="${{lane_env_names:+$lane_env_names,}}$vname"
done < <(compgen -e | awk '{_CREDENTIAL_ENV_AWK}')
lane_file_hits=0
lane_file_kinds=""
for cpath in \
  /home/runner/.netrc /etc/netrc \
  /home/runner/.git-credentials /home/runner/.config/git/credentials \
  /home/runner/.config/gh/hosts.yml /home/runner/.config/tea/config.yml \
  /home/runner/.config/glab-cli/config.yml /home/runner/.docker/config.json \
  /home/runner/.config/containers/auth.json /home/runner/.pypirc /home/runner/.npmrc \
  /home/runner/.aws/credentials /home/runner/.config/gcloud/credentials.db \
  /home/runner/.config/gcloud/application_default_credentials.json \
  /home/runner/.ssh/authorized_keys /home/runner/.ssh/config /home/runner/.ssh/id_*; do
  if [ -e "$cpath" ] || [ -L "$cpath" ]; then
    lane_file_hits=$((lane_file_hits + 1))
    cname=$(basename "$cpath")
    lane_file_kinds="${{lane_file_kinds:+$lane_file_kinds,}}$cname"
  fi
done
rcred_ok=$(get_root_ok "no_credentials_root")
rcred_detail=$(get_root_detail "no_credentials_root")
if [ "$rcred_ok" = "1" ] && [ "$lane_env_hits" -eq 0 ] && [ "$lane_file_hits" -eq 0 ]; then
  fact_ok["no_credentials"]=1
  fact_detail["no_credentials"]="$rcred_detail lane_env_hits=0 lane_file_hits=0"
else
  fact_ok["no_credentials"]=0
  fact_detail["no_credentials"]="$rcred_detail lane_env_hits=$lane_env_hits lane_file_hits=$lane_file_hits${{lane_env_names:+ lane_env=$lane_env_names}}${{lane_file_kinds:+ lane_files=$lane_file_kinds}}"
fi

# 9b. lane_user_cannot_become_root (sudo check combined with root_priv_checks)
if command -v sudo >/dev/null 2>&1; then
  if sudo -n true >/dev/null 2>&1; then
    sudo_ok=0
    sudo_state="sudo_allowed"
  else
    sudo_ok=1
    sudo_state="sudo_refused"
  fi
else
  sudo_ok=1
  sudo_state="sudo_absent"
fi
rpriv_ok=$(get_root_ok "root_priv_checks")
rpriv_detail=$(get_root_detail "root_priv_checks")
if [ "$sudo_ok" -eq 1 ] && [ "$rpriv_ok" = "1" ]; then
  fact_ok["lane_user_cannot_become_root"]=1
  fact_detail["lane_user_cannot_become_root"]="$sudo_state $rpriv_detail"
else
  fact_ok["lane_user_cannot_become_root"]=0
  fact_detail["lane_user_cannot_become_root"]="$sudo_state $rpriv_detail"
fi

# 10. staged_tree_has_no_git
if [ -d {STAGED} ] && [ -r {STAGED} ] && [ -d {SOURCE} ] && [ -r {SOURCE} ] && [ -d {SNAPSHOT} ] && [ -r {SNAPSHOT} ]; then
  git_hits=$(find {STAGED} {SOURCE} {SNAPSHOT} -name .git 2>/dev/null)
  git_rc=$?
  if [ "$git_rc" -ne 0 ]; then
    fact_ok["staged_tree_has_no_git"]=0
    fact_detail["staged_tree_has_no_git"]="probe_error=find_git_failed"
  else
    git_count=0
    while IFS= read -r gline; do
      [ -n "$gline" ] || continue
      git_count=$((git_count + 1))
    done <<< "$git_hits"
    if [ "$git_count" -eq 0 ]; then
      fact_ok["staged_tree_has_no_git"]=1
      fact_detail["staged_tree_has_no_git"]="git_entries=0"
    else
      fact_ok["staged_tree_has_no_git"]=0
      fact_detail["staged_tree_has_no_git"]="git_entries=$git_count"
    fi
  fi
else
  fact_ok["staged_tree_has_no_git"]=0
  fact_detail["staged_tree_has_no_git"]="probe_error=staged_dirs_unreadable"
fi

# 11. no_other_human_identities
pw_list=$(getent passwd 2>/dev/null)
pw_rc=$?
if [ "$pw_rc" -ne 0 ] || [ -z "$pw_list" ]; then
  fact_ok["no_other_human_identities"]=0
  fact_detail["no_other_human_identities"]="probe_error=getent_passwd_failed"
else
  id_out=$(printf '%s\\n' "$pw_list" | awk -F: -v lane="{LANE_USER}" '
    {{
      if (NF < 7) {{ bad = 1; next }}
      entries++
      user = $1; uid = $3 + 0; shell = $7
      nonlogin = (shell == "" || shell == "/sbin/nologin" || shell == "/usr/sbin/nologin" ||
                  shell == "/bin/false" || shell == "/usr/bin/false" ||
                  shell == "/bin/sync" || shell == "/usr/bin/sync" ||
                  shell == "/sbin/shutdown" || shell == "/usr/sbin/shutdown" ||
                  shell == "/sbin/halt" || shell == "/usr/sbin/halt")
      if (!nonlogin) {{
        if (user == "root") {{ has_root = 1 }}
        else if (user == lane) {{ has_lane = 1 }}
        else {{ unexpected_login++ }}
      }}
      if (uid >= 1000 && uid != 65534 && user != lane) {{
        unexpected_uid++
      }}
    }}
    END {{
      ok = (!bad && entries >= 1 && has_root && has_lane && unexpected_login == 0 && unexpected_uid == 0) ? 1 : 0
      printf "%d\\tentries=%d unexpected_login=%d unexpected_uid=%d\\n", ok, entries, unexpected_login, unexpected_uid
    }}
  ')
  fact_ok["no_other_human_identities"]="${{id_out%%$'\\t'*}}"
  fact_detail["no_other_human_identities"]="${{id_out#*$'\\t'}}"
fi

# 12. lane_user_cannot_read_root_secrets
if [ -e /etc/shadow ] && [ -d /root ]; then
  shadow_denied=0
  root_denied=0
  if ! cat /etc/shadow >/dev/null 2>&1; then
    shadow_denied=1
  fi
  if ! ls -A /root >/dev/null 2>&1; then
    root_denied=1
  fi
  if [ "$shadow_denied" -eq 1 ] && [ "$root_denied" -eq 1 ]; then
    fact_ok["lane_user_cannot_read_root_secrets"]=1
    fact_detail["lane_user_cannot_read_root_secrets"]="shadow=unreadable root_home=unreadable"
  else
    fact_ok["lane_user_cannot_read_root_secrets"]=0
    fact_detail["lane_user_cannot_read_root_secrets"]="shadow_denied=$shadow_denied root_home_denied=$root_denied"
  fi
else
  fact_ok["lane_user_cannot_read_root_secrets"]=0
  fact_detail["lane_user_cannot_read_root_secrets"]="probe_error=root_secret_paths_missing"
fi

# 13. capability_gate_refuses_a_retained_capability (negative control)
neg_file=$(mktemp /tmp/lane-isolation-neg.XXXXXX)
neg_err=$(mktemp /tmp/lane-isolation-neg-err.XXXXXX)
neg_target='/proc/self/status'
neg_gate=$(awk -v src="$neg_target" -v dst="$neg_file" '{{ idx = index($0, src); if (idx) {{ $0 = substr($0, 1, idx - 1) dst substr($0, idx + length(src)) }} print }}' <<< "$lane_gate_code")
printf 'Uid:\\t1001\\t1001\\t1001\\t1001\\nCapInh:\\t0000000000000000\\nCapPrm:\\t0000000000000000\\nCapEff:\\t0000000080000000\\nCapBnd:\\t0000000000000000\\nCapAmb:\\t0000000000000000\\n' > "$neg_file"
if bash -ec "$neg_gate" >/dev/null 2>"$neg_err"; then eff_rc=0; else eff_rc=$?; fi
eff_msg=$(cat "$neg_err" 2>/dev/null || true)
printf 'Uid:\\t1001\\t1001\\t1001\\t1001\\nCapInh:\\t0000000000000000\\nCapPrm:\\t0000000000000000\\nCapEff:\\t0000000000000000\\nCapBnd:\\t0000000080000000\\nCapAmb:\\t0000000000000000\\n' > "$neg_file"
if bash -ec "$neg_gate" >/dev/null 2>"$neg_err"; then bnd_rc=0; else bnd_rc=$?; fi
bnd_msg=$(cat "$neg_err" 2>/dev/null || true)
rm -f "$neg_file" "$neg_err"
if [ "$eff_rc" -eq 3 ] && [ "$bnd_rc" -eq 3 ] &&
   [[ "$eff_msg" == *"lane refused: the lane user holds CapEff=0000000080000000"* ]] &&
   [[ "$bnd_msg" == *"lane refused: the lane user holds CapBnd=0000000080000000"* ]]; then
  fact_ok["capability_gate_refuses_a_retained_capability"]=1
  fact_detail["capability_gate_refuses_a_retained_capability"]="cap_eff_exit=3 cap_bnd_exit=3"
else
  fact_ok["capability_gate_refuses_a_retained_capability"]=0
  fact_detail["capability_gate_refuses_a_retained_capability"]="cap_eff_exit=$eff_rc cap_bnd_exit=$bnd_rc"
fi

# Evaluate profile obligations (workstation requires all 13; hosted requires the 9 hosted facts).
overall_ok=1
first_failed=""
first_detail=""
for fname in {all_facts}; do
  fok="${{fact_ok[$fname]:-0}}"
  req=1
  if [ "$profile" = "hosted" ]; then
    case "$fname" in
      {hosted_case}) req=1 ;;
      *) req=0 ;;
    esac
  fi
  if [ "$req" -eq 1 ] && [ "$fok" != "1" ]; then
    overall_ok=0
    if [ -z "$first_failed" ]; then
      first_failed="$fname"
      first_detail="${{fact_detail[$fname]:-failed}}"
    fi
  fi
done

json_escape() {{
  LC_ALL=C awk 'BEGIN {{
    s = ARGV[1]
    out = ""
    n = length(s)
    for (i = 1; i <= n; i++) {{
      c = substr(s, i, 1)
      if (c == "\\\\") out = out "\\\\\\\\"
      else if (c == "\\"") out = out "\\\\\\""
      else if (c ~ /[\\x20-\\x7e]/) out = out c
      else out = out " "
    }}
    printf "%s", out
  }}' "$1"
}}

facts_json=""
for fname in {all_facts}; do
  fok="${{fact_ok[$fname]:-0}}"
  fbool="false"
  [ "$fok" = "1" ] && fbool="true"
  fdet=$(json_escape "${{fact_detail[$fname]:-probe_error=unset}}")
  facts_json="${{facts_json:+$facts_json,}}\\"$fname\\":{{\\"detail\\":\\"$fdet\\",\\"ok\\":$fbool}}"
done

ok_bool="false"
[ "$overall_ok" -eq 1 ] && ok_bool="true"

j_check=$(json_escape "$check_name")
j_profile=$(json_escape "$profile")
j_platform=$(json_escape "$platform")
j_run_id=$(json_escape "$run_id")
j_attempt=$(json_escape "$attempt")
j_snap=$(json_escape "$snapshot_sha256")

body_tail="\\"facts\\":{{$facts_json}},\\"identity\\":{{\\"attempt\\":\\"$j_attempt\\",\\"run_id\\":\\"$j_run_id\\",\\"snapshot_sha256\\":\\"$j_snap\\"}},\\"ok\\":$ok_bool,\\"platform\\":\\"$j_platform\\",\\"profile\\":\\"$j_profile\\",\\"schema_version\\":1}}"
body="{{\\"check\\":\\"$j_check\\",$body_tail"
digest=$(printf '%s' "$body" | sha256sum | awk '{{print $1}}')
if ! [[ "$digest" =~ ^[0-9a-f]{{64}}$ ]]; then
  echo "lane-isolation failed: digest_computation_failed" >&2
  exit 1
fi
record="{{\\"check\\":\\"$j_check\\",\\"digest\\":\\"$digest\\",$body_tail"

mkdir -p "$(dirname "$output_file")"
printf '%s\\n' "$record" > "$output_file"
for fname in {all_facts}; do
  fok="${{fact_ok[$fname]:-0}}"
  fbool="false"
  [ "$fok" = "1" ] && fbool="true"
  fdet_line=$(printf '%s' "${{fact_detail[$fname]:-probe_error=unset}}" | tr '\\t\\r\\n' '   ' | awk '{{ print substr($0, 1, 160) }}')
  printf 'lane-isolation fact %s ok=%s %s\\n' "$fname" "$fbool" "$fdet_line"
done
printf 'lane-isolation: check=%s profile=%s ok=%s digest=%s\\n' "$check_name" "$profile" "$ok_bool" "$digest"

if [ "$overall_ok" -ne 1 ]; then
  echo "lane-isolation failed: $first_failed ($first_detail)" >&2
  exit 1
fi
"""


def lane_isolation_script() -> str:
    """Combined root-then-lane proof script executed in one privileged exec."""
    entry = " ".join(LANE_ENTRY)
    return (
        "set -u\n"
        'root_tsv="/tmp/.lane-isolation-root.tsv"\n'
        "root_script=$(cat <<'__LANE_ISOLATION_ROOT__'\n"
        + lane_isolation_root_script()
        + "__LANE_ISOLATION_ROOT__\n)\n"
        'bash -c "$root_script" lane-isolation-root "$root_tsv" || true\n'
        "lane_script=$(cat <<'__LANE_ISOLATION_LANE__'\n"
        + lane_isolation_lane_script()
        + "__LANE_ISOLATION_LANE__\n)\n"
        f'exec {entry} bash -c "$lane_script" lane-isolation-lane "$1" "$2" "$3" "$4" "$5" "$6" "$7" "$root_tsv"\n'
    )


def lane_isolation_command(profile: str, platform: str, run_id: str, attempt: str, snapshot_sha256: str) -> list[str]:
    """Command vector for the lane-isolation check with a closed, explicit profile."""
    if profile not in LANE_ISOLATION_PROFILES:
        raise ValueError(f"unsupported lane-isolation profile: {profile}")
    if platform not in QUALIFIED_PLATFORMS:
        raise ValueError(f"unsupported platform: {platform}")
    if not run_id or not attempt or not snapshot_sha256:
        raise ValueError("lane-isolation requires run_id, attempt and snapshot_sha256")
    check_name = "lane-isolation" if profile == "workstation" else "lane-isolation-hosted"
    output_file = f"{RESULTS}/{check_name}/{LANE_ISOLATION_PROOF_FILE}"
    return [
        "bash", "-c", lane_isolation_script(), check_name,
        check_name, profile, platform, run_id, attempt, snapshot_sha256, output_file,
    ]


def check_names() -> list[str]:
    """The module's check names in execution order."""
    return [
        "contracts",
        "dependency-audit",
        "lane-isolation",
        "lane-isolation-hosted",
        "rhel-smoke",
        *[f"shard-{shard}" for shard in range(PARTITIONS)],
        "aggregate",
        "full",
        "full-hosted",
    ]
