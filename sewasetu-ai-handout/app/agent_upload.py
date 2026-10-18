# -*- coding: utf-8 -*-
"""Age-proof upload for applications started through an AI assistant.

An assistant can talk to the citizen but it cannot carry a photo of a certificate.
So the assistant asks this page for a short-lived link, the citizen (or the grandson)
opens the link on the phone, picks the photo and uploads it. The file is stored in the
same upload directory the web form uses, and linked to the mobile number the link was
issued for. The assistant then submits the application, which picks the file up.

The link is signed with the portal's secret key, is valid for 30 minutes and is tied
to one mobile number. It carries no other personal data.
"""

import os
import time
from datetime import datetime

from flask import Blueprint, request, render_template_string
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

import app as portal

agent_upload = Blueprint("agent_upload", __name__)

LINK_MINUTES = 30
MAX_BYTES = 5 * 1024 * 1024
MAGIC = {                      # file extension -> what the first bytes must look like
    "pdf": (b"%PDF",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    "png": (b"\x89PNG\r\n\x1a\n",),
}

PAGE = """{% extends "base.html" %}
{% block content %}
<h2>Upload age proof</h2>
{% if done %}
  <p><b>Thank you. Your document has been received.</b></p>
  <p>Please go back to your chat with the assistant and tell it the document is uploaded.</p>
{% else %}
  <p class="note">Accepted documents: birth certificate, school leaving certificate or
  Voter ID. Accepted formats: <b>JPG, PNG or PDF, up to 5 MB</b>.
  This link works for {{ minutes }} minutes and only for the mobile number ending
  <b>{{ tail }}</b>.</p>
  {% if error %}<div class="flash">{{ error }}</div>{% endif %}
  <form method="post" enctype="multipart/form-data">
    <label>Select document</label>
    <input type="file" name="document" accept=".jpg,.jpeg,.png,.pdf,image/*,application/pdf">
    <p><button class="btn" type="submit">Upload</button></p>
  </form>
{% endif %}
{% endblock %}
"""

BAD_LINK = """{% extends "base.html" %}{% block content %}
<h2>This link is not valid</h2>
<p>The link has expired or is incorrect. Please ask the assistant for a new upload link.</p>
{% endblock %}"""


def _serializer():
    return URLSafeTimedSerializer(portal.app.secret_key, salt="agent-upload")


def make_upload_token(mobile):
    return _serializer().dumps({"m": mobile})


def read_upload_token(token):
    """Returns the mobile number the link was issued for, or None."""
    try:
        return _serializer().loads(token, max_age=LINK_MINUTES * 60)["m"]
    except (BadSignature, SignatureExpired, KeyError, TypeError):
        return None


_READY = False


def ensure_agent_tables():
    """Created on first use (and tried at start-up) so an existing database needs no
    manual migration, and a database that starts late does not break uploads."""
    global _READY
    if _READY:
        return
    try:
        conn = portal.get_db()
        cur = conn.cursor()
        cur.execute("""CREATE TABLE IF NOT EXISTS agent_uploads (
                         id SERIAL PRIMARY KEY,
                         mobile VARCHAR(15),
                         path VARCHAR(200),
                         original_name VARCHAR(100),
                         uploaded_at TIMESTAMP,
                         used_by_application INTEGER)""")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_agent_uploads_mobile "
                    "ON agent_uploads(mobile)")
        conn.commit()
        cur.close(); conn.close()
        _READY = True
    except Exception as e:             # the database may still be starting up
        portal.app.logger.error("agent tables not ready: %s" % e)


def latest_unused_upload(cur, mobile):
    ensure_agent_tables()
    cur.execute("SELECT id, path, original_name, uploaded_at FROM agent_uploads "
                "WHERE mobile = %s AND used_by_application IS NULL "
                "ORDER BY uploaded_at DESC LIMIT 1", (mobile,))
    return cur.fetchone()


@agent_upload.route("/agent-upload/<token>", methods=["GET", "POST"])
def upload_page(token):
    mobile = read_upload_token(token)
    if not mobile:
        return render_template_string(BAD_LINK), 400
    ctx = {"minutes": LINK_MINUTES, "tail": mobile[-4:], "done": False, "error": None}
    if request.method == "POST":
        f = request.files.get("document")
        if f is None or not f.filename:
            ctx["error"] = "Please choose a file to upload."
            return render_template_string(PAGE, **ctx)
        name = os.path.basename(f.filename.replace("\\", "/")).lower()
        ext = name.rsplit(".", 1)[-1] if "." in name else ""
        content = f.read(MAX_BYTES + 1)
        if ext not in MAGIC:
            ctx["error"] = "Please upload a JPG, PNG or PDF file."
        elif len(content) > MAX_BYTES:
            ctx["error"] = "The file is larger than 5 MB. Please upload a smaller file."
        elif not any(content.startswith(m) for m in MAGIC[ext]):
            ctx["error"] = "This file does not look like a real %s. Please upload the photo or PDF again." % ext.upper()
        if ctx["error"]:
            return render_template_string(PAGE, **ctx)
        ensure_agent_tables()
        os.makedirs(portal.UPLOAD_DIR, exist_ok=True)
        stored = "%s_%d_%s" % (mobile, int(time.time()), "".join(
            c for c in name if c.isalnum() or c in "._-")[-60:] or "document." + ext)
        path = os.path.join(portal.UPLOAD_DIR, stored)
        with open(path, "wb") as out:
            out.write(content)
        conn = portal.get_db()
        cur = conn.cursor()
        cur.execute("INSERT INTO agent_uploads (mobile, path, original_name, uploaded_at) "
                    "VALUES (%s, %s, %s, %s)", (mobile, path, name[:100], datetime.now()))
        conn.commit()
        cur.close(); conn.close()
        ctx["done"] = True
    return render_template_string(PAGE, **ctx)
