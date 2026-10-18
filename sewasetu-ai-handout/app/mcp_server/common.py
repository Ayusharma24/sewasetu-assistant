# -*- coding: utf-8 -*-
"""Shared helpers for the two MCP servers.

The servers do not re-implement any scheme rule. They import the portal itself
(`app.py`) and call its functions: validate_application(), create_application(),
decide_application(), withdraw_pending(), active_application(). An application made
through an assistant is therefore checked by exactly the code that checks the web form,
and lands in the same database tables, visible on the status portal and the admin pages.
"""
import os
import contextlib
from datetime import datetime, date, timedelta

import app as portal          # the portal: rules, config and database access
import oauth                  # the portal's OAuth server (token checks, sign-in end)

ISSUER = oauth.ISSUER
CITIZEN_URL = ISSUER + "/mcp/citizen"
OFFICER_URL = ISSUER + "/mcp/officer"

PENSION_RUPEES = 250
DOCUMENT_TYPES = "birth certificate, school leaving certificate or Voter ID"


def pilot_blocks():
    """Blocks where the assistants are switched on. Default: all blocks.
    Set ASSISTANT_PILOT_BLOCKS="Sonari,Namti" to restrict a pilot to some blocks."""
    raw = os.environ.get("ASSISTANT_PILOT_BLOCKS", "").strip()
    if not raw or raw.upper() == "ALL":
        return list(portal.BLOCKS)
    wanted = [b.strip() for b in raw.split(",") if b.strip()]
    return [b for b in portal.BLOCKS if b.lower() in [w.lower() for w in wanted]]


@contextlib.contextmanager
def db():
    conn = portal.get_db()
    cur = conn.cursor()
    try:
        yield conn, cur
    finally:
        cur.close()
        conn.close()


def mask_account(acc):
    acc = acc or ""
    return ("X" * max(len(acc) - 4, 0)) + acc[-4:] if acc else ""


def parse_any_dob(raw):
    """Accept the date formats a person or an assistant is likely to use."""
    raw = (raw or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def add_years(d, years):
    try:
        return d.replace(year=d.year + years)
    except ValueError:                      # 29 February
        return d.replace(year=d.year + years, day=28)


def iso(dt):
    return dt.isoformat(timespec="minutes") if dt else None


def client_label(client_id):
    try:
        with db() as (conn, cur):
            cur.execute("SELECT client_name FROM oauth_clients WHERE client_id = %s", (client_id,))
            row = cur.fetchone()
            return (row[0] if row and row[0] else client_id)[:60]
    except Exception:
        return str(client_id)[:60]
