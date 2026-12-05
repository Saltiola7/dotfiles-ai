#!/usr/bin/env bash
set -euo pipefail
test "$(uname -m)" = x86_64
repo="$(pwd)"
out="$repo/pilot-results"
mkdir -p "$out"
work=$(mktemp -d "$RUNNER_TEMP/ubi-pilot.XXXXXX")
mkdir -p "$work"/{tools,src,image,bin,cache}
source_sha=a505babe7c5f86fcd01ca92901726577a29b2479
ubi=registry.access.redhat.com/ubi10/ubi@sha256:c35bd543faff92bd8d651f5a918428086b70029f1c5833eaa0731ccc2bec19bb
ubuntu=docker.io/library/ubuntu@sha256:b7521181b30c566b297c6b60a0a59124213353c05552c67c76285ffef2866486
engine=registry.dagger.io/engine@sha256:25a2c721cb2a4c74e2c52b1b3a32b533b88ebbafdbd1ca0978a00b0959097933
exec > >(tee "$out/run.log") 2>&1
printf 'source=%s\npilot=%s\nubi=%s\nubuntu=%s\nengine=%s\n' "$source_sha" "$GITHUB_SHA" "$ubi" "$ubuntu" "$engine" >"$out/inputs.txt"
{
  uname -a
  nproc
  df -h "$RUNNER_TEMP"
  docker version
} >>"$out/inputs.txt"
timed() {
  local label=$1
  shift
  echo "phase=$label"
  { time -p "$@"; } 2>>"$out/$label.time"
}
download() {
  local url=$1 digest=$2 dest=$3
  curl --proto '=https' -fsSL --retry 2 --max-time 90 "$url" -o "$dest"
  echo "$digest  $dest" | sha256sum --check --strict
}
download https://github.com/astral-sh/uv/releases/download/0.13.13/uv-x86_64-unknown-linux-gnu.tar.gz f5721ccf97321af0b405ca7d615a830a332848e3dfb293bcd93e95c829ab37a9 "$work/uv.tgz"
tar -xzf "$work/uv.tgz" -C "$work/bin" --strip-components=1 uv-x86_64-unknown-linux-gnu/uv
download https://dl.dagger.io/dagger/releases/0.21.12/dagger_v0.21.12_linux_amd64.tar.gz 1c8a2949b461c488506e5e668d6e3a0ff3b90ad588fb151f9a8fe77845bc9d7f "$work/dagger.tgz"
tar -xzf "$work/dagger.tgz" -C "$work/bin" dagger
export PATH="$work/bin:$PATH" UV_PYTHON_INSTALL_DIR="$work/tools/python" UV_CACHE_DIR="$work/cache/provision" UV_NO_PROGRESS=1
timed python-setup uv python install 3.14.10
python_path=$(uv python find --managed-python 3.14.10)
cp -a "$(dirname "$(dirname "$(realpath "$python_path")")")" "$work/image/python"
cp "$work/bin/uv" "$work/image/uv"
export PATH="$work/image/python/bin:$PATH"
git init -q "$work/public"
git -C "$work/public" fetch -q --depth=1 https://github.com/Saltiola7/dotfiles-ai.git "$source_sha"
test "$(git -C "$work/public" rev-parse FETCH_HEAD)" = "$source_sha"
git -C "$work/public" rev-parse 'FETCH_HEAD^{tree}' >>"$out/inputs.txt"
git -C "$work/public" archive FETCH_HEAD | tar -x -C "$work/src"
cp "$repo/pilot/workload.sh" "$work/workload.sh"
printf 'FROM %s\nRUN apt-get update && apt-get install --yes --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*\n' "$ubuntu" >"$work/image/ubuntu"
printf 'FROM %s\nRUN dnf install -y git ca-certificates && dnf clean all\n' "$ubi" >"$work/image/ubi"
for os in ubuntu ubi; do
  cat >>"$work/image/$os" <<'DOCKERFILE'
COPY python /opt/pilot/python
COPY uv /opt/pilot/bin/uv
ENV PATH=/opt/pilot/python/bin:/opt/pilot/bin:/usr/bin:/bin
DOCKERFILE
  timed "$os-build" docker build --platform linux/amd64 --file "$work/image/$os" --tag "ubi-ci-pilot-$os:local" "$work/image"
  docker image inspect "ubi-ci-pilot-$os:local" --format '{{.Id}} {{.Architecture}} {{.Os}}' >>"$out/inputs.txt"
done
for trial in cold warm-edit; do
  snap="$work/src-$trial"
  mkdir "$snap"
  cp -a "$work/src/." "$snap"
  if test "$trial" = warm-edit; then printf 'pilot-only source marker\n' >"$snap/.pilot-cache-marker"; else touch "$snap/.pilot-cache-marker"; fi
  for lane in native ubuntu ubi; do
    dest="$out/$lane/$trial"
    mkdir -p "$dest" "$work/cache/$lane"
    if test "$lane" = native; then
      mkdir "$work/native-$trial" "$work/native-home-$trial"
      cp -a "$snap/." "$work/native-$trial"
      timed "$lane-$trial" env -i HOME="$work/native-home-$trial" PATH="$PATH" UV_CACHE_DIR="$work/cache/$lane" PILOT_BASETEMP="$work/b-$trial" bash "$work/workload.sh" "$work/native-$trial" "$dest"
    else
      timed "$lane-$trial" docker run --rm --pull=never --platform linux/amd64 \
        --mount "type=bind,src=$snap,dst=/source,readonly" \
        --mount "type=bind,src=$work/workload.sh,dst=/workload.sh,readonly" \
        --mount "type=bind,src=$dest,dst=/results" \
        --mount "type=bind,src=$work/cache/$lane,dst=/uv-cache" \
        -e UV_CACHE_DIR=/uv-cache "ubi-ci-pilot-$lane:local" \
        bash -ec 'mkdir /workspace; cp -a /source/. /workspace; bash /workload.sh /workspace /results'
      sudo chown -R "$(id -u):$(id -g)" "$dest"
    fi
  done
done
timed sdk-setup uv sync --python "$python_path" --frozen --project "$repo/pilot/dagger-lock"
timed image-export docker save "ubi-ci-pilot-ubi:local" -o "$work/ubi.oci.tar"
# Fail closed before invoking Dagger if the archive is not OCI.
tar -tf "$work/ubi.oci.tar" >"$out/image-archive-members.txt"
grep -qx 'oci-layout' "$out/image-archive-members.txt"
grep -qx 'index.json' "$out/image-archive-members.txt"
timed engine-pull docker pull --platform linux/amd64 "$engine"
timed engine-start docker run --detach --privileged --pull=never --name ubi-ci-pilot-engine "$engine"
trap 'docker rm -f -v ubi-ci-pilot-engine >/dev/null 2>&1 || true' EXIT
export _EXPERIMENTAL_DAGGER_RUNNER_HOST=docker-container://ubi-ci-pilot-engine _EXPERIMENTAL_DAGGER_CLI_BIN="$work/bin/dagger"
timed dagger-total "$repo/pilot/dagger-lock/.venv/bin/python" "$repo/pilot/dagger_run.py" "$work" ubi "$out/dagger"
python "$repo/pilot/parity.py" "$out"/{native,ubuntu,ubi,dagger}/{cold,warm-edit}/junit.xml | tee "$out/parity.txt"
# Test fixtures are not publication evidence. Only expose benchmark timing, identities and JUnit.
