"""
run_email.py  —  ai_backend/services/BO4/run_email.py
Usage: python run_email.py <product> [target] [language] [doctorEmail] [emailBody] [ccEmailsJSON]
"""
import sys, os, json

if hasattr(sys.stdout, 'reconfigure'):
    try: sys.stdout.reconfigure(encoding='utf-8')
    except: pass
if hasattr(sys.stderr, 'reconfigure'):
    try: sys.stderr.reconfigure(encoding='utf-8')
    except: pass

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
        print("Error: product name required", file=sys.stderr); sys.exit(1)

    product      = sys.argv[1].strip()
    target       = sys.argv[2].strip() if len(sys.argv) > 2 else "Doctor"
    language     = sys.argv[3].strip() if len(sys.argv) > 3 else "français"
    doctor_email = sys.argv[4].strip() if len(sys.argv) > 4 else ""
    email_body   = sys.argv[5].strip() if len(sys.argv) > 5 else ""
    cc_raw       = sys.argv[6].strip() if len(sys.argv) > 6 else "[]"

    try:
        cc_emails = json.loads(cc_raw) if cc_raw else []
    except:
        cc_emails = []

    try:
        # Use provided body or generate via Groq
        if not email_body:
            from BO4.BO4_email_service import generate_email_content
            email_body = generate_email_content(product_name=product, target=target, language=language)
            if not email_body or email_body.startswith("❌"):
                print(f"Generation failed: {email_body}", file=sys.stderr); sys.exit(1)

        # Send via SMTP if email provided
        if doctor_email or cc_emails:
            try:
                from BO4.email_sender import send_email
                to = doctor_email or cc_emails[0]
                cc = [e for e in cc_emails if e != to]
                result = send_email(to_email=to, subject=f"Présentation produit : {product}",
                                    body=email_body, cc_emails=cc)
                if result is not True:
                    print(f"[SMTP warning] {result}", file=sys.stderr)
            except Exception as e:
                print(f"[SMTP warning] {e}", file=sys.stderr)

        sys.stdout.buffer.write((email_body + "\n").encode("utf-8"))
        sys.stdout.buffer.flush()

    except Exception as e:
        import traceback; traceback.print_exc(file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()