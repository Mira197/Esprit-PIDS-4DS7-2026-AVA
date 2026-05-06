"""Send a marketing email via the existing SMTP helper.

Usage: python send_marketing_email.py '<json_payload>'
Payload keys: to, cc, subject, body
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv


def _bootstrap_paths() -> None:
    script_dir = Path(__file__).resolve().parent
    project_root = script_dir.parent.parent.parent
    load_dotenv(project_root / ".env", override=True)
    for path in (project_root, script_dir.parent, script_dir):
        path_str = str(path)
        if path_str not in sys.path:
            sys.path.insert(0, path_str)


def main() -> int:
    if len(sys.argv) < 2:
        print("Payload JSON required", file=sys.stderr)
        return 1

    _bootstrap_paths()

    try:
        payload = json.loads(sys.argv[1])
    except Exception as exc:
        print(f"Invalid payload JSON: {exc}", file=sys.stderr)
        return 1

    to = str(payload.get("to", "")).strip()
    cc = payload.get("cc") or []
    subject = str(payload.get("subject", "")).strip()
    body = str(payload.get("body", "")).strip()

    if not to:
        print("Le champ To est requis.", file=sys.stderr)
        return 1
    if not body:
        print("Le contenu de l'email est requis.", file=sys.stderr)
        return 1

    try:
        from BO4.email_sender import send_email

        result = send_email(
            to_email=to,
            subject=subject or "Marketing Email",
            body=body,
            cc_emails=[str(email).strip() for email in cc if str(email).strip()],
        )

        if result is True:
            print(json.dumps({"success": True, "message": "Email envoyé avec succès"}, ensure_ascii=False))
            return 0

        print(str(result), file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Erreur envoi email: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())