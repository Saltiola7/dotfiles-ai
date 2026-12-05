import asyncio
from pathlib import Path
import sys
import time

import dagger


async def run():
    root, name, target = (Path(x).resolve() for x in sys.argv[1:])
    target.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    async with dagger.Connection(dagger.Config(load_workspace_modules=False)) as client:
        engine = await client.version()
        platform = str(await client.default_platform())
        if engine.removeprefix("v") != "0.21.12" or platform != "linux/amd64":
            raise RuntimeError(f"Unqualified engine: {engine}, {platform}")
        print(f"engine_connect_seconds={time.monotonic() - start:.3f}", flush=True)
        (target / "engine.txt").write_text(f"{engine} {platform}\n")
        base = (
            client.container(platform=dagger.Platform("linux/amd64"))
            .import_(client.host().file(str(root / "ubi.oci.tar")))
            .with_directory("/workspace", client.host().directory(str(root / "src")))
            .with_file("/workload.sh", client.host().file(str(root / "workload.sh")))
            .with_env_variable("PATH", "/opt/pilot/python/bin:/opt/pilot/bin:/usr/bin:/bin")
            .with_env_variable("UV_CACHE_DIR", "/uv-cache")
            .with_mounted_cache("/uv-cache", client.cache_volume("ubi-pilot-x86-python314-uv01313"))
        )
        for trial in ("cold", "warm-edit"):
            # The harmless marker changes the snapshot input so cached results cannot replace the warm run.
            marker = "" if trial == "cold" else "pilot-only source marker\n"
            start = time.monotonic()
            variant = base.with_new_file("/workspace/.pilot-cache-marker", marker)
            result = variant.with_exec(["bash", "/workload.sh", "/workspace", "/results"], expect=dagger.ReturnType.ANY)
            status = await result.exit_code()
            print(f"{trial}_dagger_workload_seconds={time.monotonic() - start:.3f} rc={status}", flush=True)
            directory = target / trial
            directory.mkdir()
            for file in ("identity.txt", "sync.log", "sync.time", "time.log", "tests.log", "junit.xml"):
                try:
                    await result.file(f"/results/{file}").export(str(directory / file))
                except dagger.QueryError as error:
                    if status == 0:
                        raise
                    print(f"missing {file}: {type(error).__name__}", flush=True)
            if status != 0:
                raise RuntimeError(f"{name.name} {trial} failed: {status}")


if __name__ == "__main__":
    asyncio.run(run())
