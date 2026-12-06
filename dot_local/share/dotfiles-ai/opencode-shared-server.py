"""Start the native shared service at a stable, user-local loopback address."""
import os
import socket
import sys


def port_for_user(uid: int, configured: str | None) -> int:
    if configured is None:
        # ponytail: deterministic default, not a port allocator. If UIDs map to
        # the same port or another service owns it, assign distinct local ports.
        return 20_000 + uid % 10_000
    if not (1 <= len(configured) <= 5 and configured.isascii() and configured.isdecimal()):
        raise ValueError("invalid port")
    port = int(configured)
    if not 1024 <= port <= 65535:
        raise ValueError("invalid port")
    return port


def main() -> int:
    try:
        port = port_for_user(os.getuid(), os.environ.get("DOTFILES_AI_OPENCODE_SHARED_PORT"))
    except ValueError:
        print("OpenCode shared service requires a port from 1024 through 65535", file=sys.stderr)
        return 78
    try:
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            probe.bind(("127.0.0.1", port))
    except OSError:
        print("OpenCode shared service loopback port is unavailable", file=sys.stderr)
        return 75
    # Native owns the actual bind. If another listener wins the handoff race,
    # authenticated readiness must still refuse it; never retry with port 0.
    target = sys.argv[1]
    os.execv(target, [target, "serve", "--service", "--hostname", "127.0.0.1", "--port", str(port)])


if __name__ == "__main__":
    sys.exit(main())
