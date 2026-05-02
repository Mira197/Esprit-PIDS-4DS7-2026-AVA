"""
run_email.py  —  ai_backend/services/BO4/run_email.py
Usage: python run_email.py <product> [target] [language] [doctorEmail]

Entry point appelé par Express (bo4.js).
Pipeline : produit → Groq LLM → stdout
Optionnel : envoi SMTP si doctorEmail fourni.
"""

import sys
import os

# ── Fix encoding Windows (cp1252 -> UTF-8) ───────────────────────────────────
if hasattr(sys.stdout, 'reconfigure'):
    try: sys.stdout.reconfigure(encoding='utf-8')
    except Exception: pass
if hasattr(sys.stderr, 'reconfigure'):
    try: sys.stderr.reconfigure(encoding='utf-8')
    except Exception: pass

# ── Résolution des chemins pour les imports ──────────────────────────────────
script_dir   = os.path.dirname(os.path.abspath(__file__))
services_dir = os.path.dirname(script_dir)
ai_backend   = os.path.dirname(services_dir)
project_root = os.path.dirname(ai_backend)

from dotenv import load_dotenv
load_dotenv(os.path.join(project_root, ".env"))

for p in [project_root, ai_backend, services_dir]:
    if p not in sys.path:
        sys.path.insert(0, p)


def main():
    if len(sys.argv) < 2:
        print("Error: product name required", file=sys.stderr)
        sys.exit(1)

    product      = sys.argv[1].strip()
    target       = sys.argv[2].strip() if len(sys.argv) > 2 else "Doctor"
    language     = sys.argv[3].strip() if len(sys.argv) > 3 else "français"
    doctor_email = sys.argv[4].strip() if len(sys.argv) > 4 else ""
    email_body   = sys.argv[5].strip() if len(sys.argv) > 5 else ""

    try:
        # ── Si un corps d'email est fourni (envoi manuel), on l'utilise directement ──
        if email_body:
            # Envoi SMTP avec le contenu édité par l'utilisateur
            if doctor_email:
                try:
                    from BO4.email_sender import send_email
                    subject = f"Présentation produit : {product}"
                    result  = send_email(to_email=doctor_email, subject=subject, body=email_body)
                    if result is not True:
                        print(f"[SMTP warning] {result}", file=sys.stderr)
                except Exception as smtp_err:
                    print(f"[SMTP warning] {smtp_err}", file=sys.stderr)
            sys.stdout.buffer.write((email_body + "\n").encode("utf-8"))
            sys.stdout.buffer.flush()
            sys.exit(0)
        # ── Génération du contenu email via Groq ────────────────────────────
        from BO4.BO4_email_service import generate_email_content

        email_body = generate_email_content(
            product_name=product,
            target=target,
            language=language,
        )

        if not email_body or email_body.startswith("❌"):
            print(f"Email generation failed: {email_body}", file=sys.stderr)
            sys.exit(1)

        # ── Envoi SMTP si une adresse est fournie ───────────────────────────
        if doctor_email:
            try:
                from BO4.email_sender import send_email

                subject = f"Présentation produit : {product}"
                result  = send_email(
                    to_email=doctor_email,
                    subject=subject,
                    body=email_body,
                )

                if result is not True:
                    # Envoi échoué mais on log seulement — on retourne quand même le contenu
                    print(f"[SMTP warning] {result}", file=sys.stderr)

            except Exception as smtp_err:
                print(f"[SMTP warning] {smtp_err}", file=sys.stderr)

        # Stdout = contenu lu par Express → renvoyé au frontend (UTF-8 forcé)
        sys.stdout.buffer.write((email_body + "\n").encode("utf-8"))
        sys.stdout.buffer.flush()

    except Exception as e:
        import traceback
        traceback.print_exc(file=sys.stderr)
        print(f"Exception: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()