# Sewa Setu, agent-ready

An official channel that lets any AI assistant help a citizen apply for the Old Age Pension and follow it up, and lets a block officer's assistant review and decide cases, with the portal staying the system of record.

* Portal: https://laptop-854r9i4l.tail462359.ts.net
* Citizen MCP endpoint: `https://laptop-854r9i4l.tail462359.ts.net/mcp/citizen`
* Officer MCP endpoint: `https://laptop-854r9i4l.tail462359.ts.net/mcp/officer`
* Evaluation dashboard: https://laptop-854r9i4l.tail462359.ts.net/eval-dashboard
* Design note: [DESIGN-NOTE.md](DESIGN-NOTE.md)

The project lives in the folder `sewasetu-ai-handout/`. The first commit is the handout unchanged, so `git diff` against it shows exactly what was added or changed.

## How it works

Two separate MCP servers (streamable HTTP, OAuth 2.1) run as one service behind a small proxy that gives the portal and both endpoints one address. Sign-in is the portal's own: a citizen proves her mobile number with an OTP on the portal's page, an officer uses the departmental login. A token is accepted only at the endpoint it was issued for.

| Citizen tools | Officer tools |
|---|---|
| `get_scheme_info`, `check_eligibility` | `list_queue` |
| `get_age_proof_upload_link`, `attach_age_proof` | `get_application` |
| `submit_application` (preview first, then submit) | `approve_application` |
| `get_my_application`, `withdraw_my_application` | `reject_application` |
| `end_this_sign_in` | |

The servers do not copy any rule. They call the portal's own `validate_application()`, `create_application()`, `decide_application()` and `withdraw_pending()`. Applications made through an assistant and through the website are the same rows in the same tables.

## Run it

```
docker compose up --build db smsgw app mcp proxy        # portal, assistants, proxy
docker compose --profile evals run --rm evals            # invented people, DB checks
```

Settings go in a `.env` file next to `docker-compose.yml` (never committed): `PUBLIC_BASE_URL`, `ADMIN_PASSWORD`, `SECRET_KEY`. Optional: `ASSISTANT_PILOT_BLOCKS="Sonari,Namti"` switches the assistants on for some blocks only (default: all).

The nightly deemed-approval job is the `scheduler` service of the original handout.

## Reviewer access
Officer login: username `admin`, password `YOUR-ADMIN-PASSWORD`.
Citizens sign in with a mobile number and an OTP, read from the portal's SMS console at /__gateway/.
Note: the nightly deemed-approval job (the `scheduler` service) is left off in this demo deployment, so the demo queue stays as recorded. Start it with `docker compose up -d scheduler`.
