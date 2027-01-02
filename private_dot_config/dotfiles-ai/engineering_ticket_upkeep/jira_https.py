"""One isolated HTTPS exchange. No ambient configuration or credential discovery."""
from http.client import HTTPSConnection
import json
import re
import sys


LIMIT = 1024 * 1024
CLOUD = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}")
TOKEN = re.compile(r"[A-Za-z0-9._~+/-]{1,8192}={0,2}")


def send(cloud: str, token: str, method: str, path: str, body: dict | None, timeout: float) -> bytes | None:
    """The supervising process also bounds DNS, TLS and the entire response."""
    if (not CLOUD.fullmatch(cloud) or not TOKEN.fullmatch(token) or not 0 < timeout <= 60
            or method not in {"GET", "POST"} or (body is None) != (method == "GET")
            or not path.startswith("/rest/api/3/") or not path.isascii() or not path.isprintable()
            or ".." in path or "\\" in path or "#" in path):
        return None
    if method == "POST" and not re.fullmatch(r"/rest/api/3/issue/[1-9][0-9]*/transitions", path):
        return None
    headers = {"Authorization": "Bearer " + token, "Accept": "application/json", "Connection": "close"}
    payload = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(body, allow_nan=False).encode()
    connection = HTTPSConnection("api.atlassian.com", timeout=timeout)
    try:
        connection.request(method, "/ex/jira/" + cloud + path, payload, headers)
        reply = connection.getresponse()
        if reply.status != (204 if method == "POST" else 200) or reply.getheader("Location") is not None:
            return None
        if method == "POST":
            return b""
        if (reply.getheader("Content-Type") or "").partition(";")[0].strip().lower() != "application/json":
            return None
        raw = reply.read(LIMIT + 1)
        length = reply.getheader("Content-Length")
        if not 0 < len(raw) <= LIMIT or (length is not None and length != str(len(raw))):
            return None
        return raw
    finally:
        connection.close()


if __name__ == "__main__":
    try:
        result = send(*json.loads(sys.stdin.buffer.read(32769)))
        if result is None:
            sys.exit(1)
        sys.stdout.buffer.write(result)
    except Exception:
        sys.exit(1)
