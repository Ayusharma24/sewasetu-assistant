# -*- coding: utf-8 -*-
"""One process, two separate MCP endpoints:

    /mcp/citizen   for applicants          (scope "citizen")
    /mcp/officer   for the block officer   (scope "officer")

They are separate apps with their own tools, own token checks and own discovery
documents (/.well-known/oauth-protected-resource/mcp/...). A citizen's assistant never
even sees the officer's tools, and a citizen token is refused on the officer endpoint.
Run:  uvicorn mcp_server.main:application --host 0.0.0.0 --port 8001
"""
import json
from contextlib import AsyncExitStack

from . import citizen, officer, common

citizen_app = citizen.mcp.streamable_http_app()
officer_app = officer.mcp.streamable_http_app()


async def _json(send, status, body):
    data = json.dumps(body).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"),
                            (b"access-control-allow-origin", b"*")]})
    await send({"type": "http.response.body", "body": data})


_plain = _json


async def application(scope, receive, send):
    if scope["type"] == "lifespan":
        async with AsyncExitStack() as stack:
            await stack.enter_async_context(citizen.mcp.session_manager.run())
            await stack.enter_async_context(officer.mcp.session_manager.run())
            while True:
                message = await receive()
                if message["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                elif message["type"] == "lifespan.shutdown":
                    await send({"type": "lifespan.shutdown.complete"})
                    return
    path = scope.get("path", "")
    for role, url in (("citizen", common.CITIZEN_URL), ("officer", common.OFFICER_URL)):
        if path == "/.well-known/oauth-protected-resource/mcp/" + role and scope["method"] in ("GET", "HEAD"):
            # Written by hand so the authorization server is named exactly as the portal
            # names itself (RFC 9728 / RFC 8414), and the scope is explicit for each endpoint.
            return await _json(send, 200, {
                "resource": url, "authorization_servers": [common.ISSUER],
                "scopes_supported": [role], "bearer_methods_supported": ["header"],
                "resource_name": "Sewa Setu - " + ("Citizen" if role == "citizen" else "Block Officer")})
    if path.startswith("/mcp/officer") or path.startswith("/.well-known/oauth-protected-resource/mcp/officer"):
        return await officer_app(scope, receive, send)
    if path.startswith("/mcp/citizen") or path.startswith("/.well-known/oauth-protected-resource/mcp/citizen"):
        return await citizen_app(scope, receive, send)
    if path == "/healthz":
        return await _plain(send, 200, {"ok": True})
    return await _plain(send, 404, {"error": "not found"})
