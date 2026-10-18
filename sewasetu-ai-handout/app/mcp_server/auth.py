# -*- coding: utf-8 -*-
"""Token checks for the two MCP servers (OAuth 2.1 resource servers).

A request is accepted only if the bearer token
  * was signed by the portal and has not expired (RS256, `iss` is the portal),
  * was issued for THIS server's own URL (`aud`, RFC 8707),
  * carries the role and scope of this server ("citizen" or "officer"),
  * belongs to a sign-in that has not been ended: the person can end a sign-in from
    the status portal / admin dashboard and it stops working at once, not 20 minutes later.
"""
from datetime import datetime

import anyio
from mcp.server.auth.provider import AccessToken, TokenVerifier

from . import common


class PortalTokenVerifier(TokenVerifier):
    def __init__(self, role, resource_url):
        self.role = role
        self.resource_url = resource_url

    async def verify_token(self, token):
        return await anyio.to_thread.run_sync(self._check, token)

    def _check(self, token):
        claims = common.oauth.verify_token(token, self.resource_url)
        if not claims:
            return None
        if claims.get("role") != self.role or claims.get("scope") != self.role:
            return None
        if not self._sign_in_active(claims):
            return None
        return AccessToken(token=token, client_id=str(claims.get("client_id", "")),
                           scopes=[claims["scope"]], expires_at=claims.get("exp"),
                           resource=claims.get("aud"), subject=claims.get("sub"),
                           claims=claims)

    def _sign_in_active(self, claims):
        now = datetime.now()
        with common.db() as (conn, cur):
            if claims.get("kind") == "program":
                cur.execute("SELECT 1 FROM oauth_program_tokens WHERE jti = %s "
                            "AND revoked_at IS NULL AND expires_at > %s",
                            (claims.get("jti"), now))
            else:
                cur.execute("SELECT 1 FROM oauth_refresh_tokens WHERE client_id = %s "
                            "AND subject = %s AND scope = %s AND resource = %s "
                            "AND revoked_at IS NULL AND expires_at > %s LIMIT 1",
                            (claims.get("client_id"), claims.get("sub"), claims.get("scope"),
                             claims.get("aud"), now))
            return cur.fetchone() is not None
