"""Opt-in V2 proof in a disposable Linux network namespace with only loopback."""
import json
import os
from pathlib import Path
import select
import shlex
import socket
import subprocess
import sys
import time

import pytest

from test_opencode_vertex import ADC, CONFIG, PACKAGE, chezmoi, install


pytestmark = pytest.mark.skipif(not os.environ.get("OPENCODE_V2_BINARY"), reason="exact V2 candidate not selected")

# The first package substitutes only the token exchange. The last discards
# model requests before transport and simulates a provider rejection.
BEFORE = """
    await ctx.session.hook("http.request", e => {
      if (e.kind === "title") mark("native title " + e.model.variant)
    }, {providerID:"google-vertex"})
    const original = globalThis.fetch
    globalThis.fetch = (url, options) => {
      if (url !== "https://oauth2.googleapis.com/token") return original(url, options)
      const form = new URLSearchParams(String(options.body))
      const id = form.get("refresh_token")
      if (!["first", "second", "rejected"].includes(id) || form.get("rapt") !== "fixture-proof" ||
          form.get("scope") !== "https://www.googleapis.com/auth/cloud-platform" ||
          options.method !== "POST" || options.redirect !== "error") throw new Error("wrong exchange")
      mark("exchange " + id)
      if (id === "rejected") return Promise.resolve(Response.json({error:"invalid_grant"}, {status:400}))
      return Promise.resolve(Response.json({token_type:"Bearer", expires_in:3500, access_token:"synthetic-" + id}))
    }
    return () => { globalThis.fetch = original }
"""
AFTER = """
    await ctx.session.hook("http.request", async e => {
      const a = e.request.headers.get("authorization")
      if (a === "Bearer dotfiles-ai.isolated-vertex.v1") {
        mark("marker only")
        throw new Error("fixture stopped before transport")
      }
      const id = ["first", "second"].find(i => a === "Bearer synthetic-" + i)
      if (!id || e.request.redirect !== "error" || e.request.headers.get("x-goog-user-project") !== "fixture-ai")
        throw new Error("wrong authorization")
      if (e.request.method !== "POST" || !(await e.request.text()).includes("offline fixture"))
        throw new Error("lost request body")
      execFileSync(process.env.FIXTURE_PYTHON, ["-IB", process.env.HOME + "/work.py", "child"])
      mark(e.kind + " " + e.model.id + " " + id)
      e.request = new Request("data:application/json,{}")
    }, {providerID:"google-vertex"})
    await ctx.session.hook("http.response", e => {
      e.response = Response.json({error:{message:"fixture rejected",code:401,status:"UNAUTHENTICATED"}},{status:401})
    }, {providerID:"google-vertex"})
"""
WORK = """
import json, os, sys
from pathlib import Path
home = Path.home()
assert os.environ["GOOGLE_CLOUD_PROJECT"] == "fixture-work" and "CLOUDSDK_CONFIG" not in os.environ
override = home / "override.json"
assert os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") == (str(override) if override.exists() else None)
adc = Path(os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", home / ".config/gcloud/application_default_credentials.json"))
assert json.loads(adc.read_text())["refresh_token"] == ("override" if override.exists() else "ordinary")
assert not any("synthetic-" in value or "fixture-proof" in value for value in os.environ.values())
(home / sys.argv[1]).touch()
if sys.argv[1] == "mcp":
    for line in sys.stdin:
        req = json.loads(line)
        if "id" not in req:
            continue
        result = {}
        if req["method"] == "initialize":
            result = {"protocolVersion":req["params"]["protocolVersion"],"capabilities":{"tools":{}},
                      "serverInfo":{"name":"fixture","version":"1"}}
        elif req["method"] == "tools/list":
            result = {"tools":[]}
        print(json.dumps({"jsonrpc":"2.0","id":req["id"],"result":result}), flush=True)
"""


def package(home, name, body):
    root = home / name
    root.mkdir()
    (root / "package.json").write_text(json.dumps({"name": name, "type": "module", "exports": "./index.ts"}))
    template = """
import {Plugin} from "@opencode/plugin"
import {appendFileSync} from "node:fs"
import {execFileSync} from "node:child_process"
const mark = line => appendFileSync(process.env.HOME + "/observed", line + "\\n")
export default Plugin.define({id:"fixture.NAME", async setup(ctx) {
BODY
}})
"""
    (root / "index.ts").write_text(template.replace("NAME", name).replace("BODY", body))
    return {"package": str(root)}


def ready(server, address):
    deadline = time.monotonic() + 12
    banner = b""
    while address.encode() not in banner:
        assert select.select([server.stdout], [], [], max(0, deadline - time.monotonic()))[0]
        part = os.read(server.stdout.fileno(), 4096)
        assert part
        banner += part
        assert len(banner) < 16384
    return banner


@pytest.mark.parametrize("remote", [False, True])
@pytest.mark.parametrize("location,explicit", [("global", False), ("us-central1", True)])
def test_retained_and_fresh_vertex_with_ordinary_work_tools(tmp_path, location, explicit, remote):
    assert sys.platform == "linux" and {name for _, name in socket.if_nameindex()} == {"lo"}
    binary = Path(os.environ["OPENCODE_V2_BINARY"]).resolve(strict=True)
    home = tmp_path
    cwd = home / "workspace"
    cwd.mkdir()
    env = {"HOME": str(home), "OPENCODE_TEST_HOME": str(home), "PATH": os.defpath,
           "OPENCODE_DISABLE_MODELS_FETCH": "true", "NO_COLOR": "1", "SHELL": "/bin/bash",
           "OPENCODE_PASSWORD": "fixture-local-only", "GOOGLE_CLOUD_PROJECT": "fixture-work",
           "FIXTURE_PYTHON": sys.executable, "TMPDIR": str(home)}
    machine = {"GOOGLE_VERTEX_PROJECT": "fixture-ai", "GOOGLE_VERTEX_LOCATION": location} if remote else {}
    env.update(machine)
    isolated = home / ("custom/application_default_credentials.json" if explicit and remote else ADC)
    options = dict(remote=remote, workstation=not remote, idle=remote, machine=machine,
                   project="local-ai" if remote else "fixture-ai", location="global" if remote else location,
                   credentials="" if remote and not explicit else str(isolated))
    config = install(home, **options)
    if remote:
        chezmoi(home, "apply", str(home / PACKAGE.with_name("opencode-idle-hold")), **options)
    (home / "work.py").write_text(WORK)
    config["mcp"] = {"servers": {"fixture": {"type": "local", "disabled": False,
                      "command": [sys.executable, "-IB", str(home / "work.py"), "mcp"]}}}
    config["plugins"] = [package(home, "before", BEFORE), *config["plugins"], package(home, "after", AFTER)]
    (home / CONFIG).write_text(json.dumps(config))
    ordinary = home / ".config/gcloud/application_default_credentials.json"
    for path in (ordinary, isolated):
        path.parent.mkdir(parents=True)
    user = {"type": "authorized_user", "client_id": "fixture", "client_secret": "fixture-secret",
            "quota_project_id": "fixture-ai", "rapt_token": "fixture-proof"}
    ordinary.write_text(json.dumps({**user, "refresh_token": "ordinary"}))
    if explicit:
        override = home / "override.json"
        override.write_text(json.dumps({**user, "refresh_token": "override"}))
        env["GOOGLE_APPLICATION_CREDENTIALS"] = str(override)

    def replace(identity, quota="fixture-ai"):
        next_file = home / "next"
        next_file.write_text(json.dumps({**user, "refresh_token": identity, "quota_project_id": quota}))
        next_file.chmod(0o600)
        next_file.replace(isolated)

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    base = f"http://127.0.0.1:{port}"
    model = "gemini-3.5-flash"
    claude = "claude-sonnet-5-5@default"
    sensitive = ("synthetic-first", "synthetic-second", "fixture-secret", "fixture-proof", str(isolated))

    def run(*args):
        p = subprocess.run([str(binary), *args], env=env, cwd=cwd, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=20)
        assert all(value not in p.stdout + p.stderr for value in sensitive)
        return p

    def api(suffix, data):
        p = run("api", "--server", base, "post", "/api/session" + suffix, "--data", json.dumps(data))
        assert p.returncode == 0, p.stderr
        if not suffix:
            result = json.loads(p.stdout)
            return result.get("data", result)["id"]

    def session():
        return api("", {"title": "Fixture", "location": {"directory": str(cwd)},
                        "model": {"providerID": "google-vertex", "id": model}})

    def submit(sid, selected=model, expected="fixture rejected"):
        p = run("run", "--server", base, "-s", sid, "-m", "google-vertex/" + selected, "offline fixture")
        assert p.returncode and expected in p.stderr, p.stderr

    with subprocess.Popen([str(binary), "serve", "--hostname", "127.0.0.1", "--port", port],
                          env=env, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as server:
        try:
            banner = ready(server, base)
            retained = session()
            retained_claude = session()
            replace("first")
            submit(retained)
            submit(retained_claude, claude)
            replace("second")
            submit(retained)
            submit(retained_claude, claude)
            command = shlex.join([sys.executable, "-IB", str(home / "work.py"), "shell"])
            api(f"/{retained}/shell", {"command": command})
            submit(session())
            submit(session(), claude)
            replace("second", quota="fixture-work")
            submit(retained_claude, claude, expected="Vertex: credential unavailable")
            isolated.unlink()
            submit(retained, expected="Vertex: credential unavailable")
            isolated.write_text("{")
            isolated.chmod(0o600)
            submit(session(), expected="Vertex: credential unavailable")
            replace("rejected")
            submit(retained, expected="Vertex: sign-in required")
        finally:
            server.terminate()
            try:
                tail, _ = server.communicate(timeout=4)
            except subprocess.TimeoutExpired:
                server.kill()
                tail, _ = server.communicate(timeout=4)
    assert all(value.encode() not in banner + tail for value in sensitive)
    assert all((home / name).exists() for name in ("child", "shell", "mcp"))
    observed = home / "observed"
    server_calls = observed.read_text().splitlines()
    assert server_calls == [
        "exchange first", f"primary {model} first", "exchange first", f"primary {claude} first",
        "exchange second", f"primary {model} second", "exchange second", f"primary {claude} second",
        "exchange second", f"primary {model} second", "exchange second", f"primary {claude} second",
        "exchange rejected",
    ]
    # V2 2.5.0 tries a minimal title then its default variant after the synthetic
    # 401. Count native title dispatches *before* the adapter. Only one exchange
    # per incoming request, including the one primary call, in any order.
    replace("second")
    config["small_model"] = "google-vertex/" + model
    (home / CONFIG).write_text(json.dumps(config))
    p = run("--standalone", "run", "-m", "google-vertex/" + model, "offline fixture")
    assert p.returncode and "fixture rejected" in p.stderr, p.stderr
    auxiliary = observed.read_text().splitlines()[len(server_calls):]
    assert sorted(auxiliary) == [
        "exchange second", "exchange second", "exchange second", "native title default", "native title minimal",
        f"primary {model} second", f"title {model} second", f"title {model} second",
    ]
    if remote:
        def refused():
            p = run("--standalone", "run", "--title", "Fixture", "-m", "google-vertex/" + model, "offline fixture")
            assert p.returncode and "Vertex: route refused" in p.stderr, p.stderr
            assert observed.read_text().splitlines() == [*server_calls, *auxiliary]

        del env["GOOGLE_VERTEX_LOCATION"]
        refused()
        env.update(machine)
        env["GOOGLE_VERTEX_PROJECT"] = "changed-ai"
        refused()
        # A workspace literal must not hide drift in a referenced machine input.
        workspace = cwd / "opencode.json"
        workspace.write_text(json.dumps({"providers": {"google-vertex": {"settings": {"project": "fixture-ai"}}}}))
        refused()
        env.update(machine)
        workspace.write_text(json.dumps({"providers": {"google-vertex": {"settings": {"project": "other-ai"}}}}))
        refused()
        workspace.unlink()
    # Without the adapter, the native provider must still send only the inert marker.
    del config["plugins"][1]
    (home / CONFIG).write_text(json.dumps(config))
    p = run("--standalone", "run", "--title", "Fixture", "-m", "google-vertex/" + model, "offline fixture")
    assert p.returncode and "fixture stopped before transport" in p.stderr, p.stderr
    assert observed.read_text().splitlines() == [*server_calls, *auxiliary, "marker only"]
    for directory in (".local/share/opencode", ".local/state/opencode", ".cache/opencode"):
        for file in (home / directory).rglob("*"):
            if file.is_file():
                data = file.read_bytes()
                assert all(value not in data for value in (
                    b"synthetic-first", b"synthetic-second", b"fixture-secret", b"fixture-proof",
                ))
