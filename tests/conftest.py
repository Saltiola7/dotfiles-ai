"""Extend the byte-pinned INT-014 HTTP double with a consumed-message store."""

import pytest


@pytest.fixture(autouse=True)
def wire_consumed_messages(request):
    if request.path.name != "test_initiative_wire_overlap.py":
        return
    # The historical double deletes an inbox entry on successful steer and
    # implements only the old ID-only history route. Model the new endpoint
    # using the actual queued item observed over that double, never a payload
    # reconstructed from the expected activation or an attempted POST.
    native = request.module.oc
    original = native.LoopbackTransport.request
    parked, consumed = {}, {}

    def exchange(self, method, path, payload=None):
        if method == "GET" and "/message/" in path:
            session, message = path.split("/message/")
            item = consumed.get((session, message))
            return native.Response(200, {"data": item}) if item else native.Response(404, {})
        response = original(self, method, path, payload)
        if method == "GET" and path.endswith("/inbox"):
            for item in response.value["data"]:
                parked[path.removesuffix("/inbox"), item["id"]] = item
        if method == "PATCH" and response.status == 204:
            key = tuple(path.split("/inbox/"))
            item = parked.pop(key)
            consumed[key] = {"id": item["id"], "type": item["type"], "time": {"created": 1000}, **item["payload"]}
        return response

    request.getfixturevalue("monkeypatch").setattr(native.LoopbackTransport, "request", exchange)
