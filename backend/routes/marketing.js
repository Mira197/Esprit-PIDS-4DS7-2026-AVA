import { Router } from "express";
import { spawn } from "child_process";
import { resolve, dirname } from "path";
import { fileURLToPath } from "url";
import { existsSync } from "fs";
import multer from "multer";
import nodemailer from "nodemailer";

const router = Router();
const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);
const PROJECT_ROOT = resolve(__dirname, "../../");

function runPython(scriptRelPath, args = []) {
  return new Promise((done) => {
    const scriptAbs = resolve(PROJECT_ROOT, scriptRelPath);

    if (!existsSync(scriptAbs)) {
      return done({ stdout: "", stderr: `Script introuvable: ${scriptAbs}`, code: 1 });
    }

    const cmd = process.platform === "win32" ? "python" : "python3";
    console.log(`[marketing] ${cmd} "${scriptAbs}"`);

    const py = spawn(cmd, [scriptAbs, ...args], {
      cwd: PROJECT_ROOT,
      env: { ...process.env, PYTHONIOENCODING: "utf-8", PYTHONUTF8: "1" },
    });

    const out = [];
    const err = [];
    py.stdout.on("data", (c) => out.push(c));
    py.stderr.on("data", (c) => err.push(c));

    py.on("close", (code) => {
      const stdout = Buffer.concat(out).toString("utf-8").trim();
      const stderr = Buffer.concat(err).toString("utf-8").trim();
      done({ stdout, stderr, code });
    });

    py.on("error", (e) => done({ stdout: "", stderr: `Cannot start ${cmd}: ${e.message}`, code: 1 }));
    setTimeout(() => { py.kill(); done({ stdout: "", stderr: "Timeout 60s", code: 1 }); }, 60_000);
  });
}

// Multer memory storage for attachments
const storage = multer.memoryStorage();
const upload = multer({ storage, limits: { fileSize: 10 * 1024 * 1024 } }); // 10 MB per file

const ALLOWED_MIMETYPES = new Set(["application/pdf", "image/png", "image/jpeg"]);

router.post("/send-email", upload.array('attachments'), async (req, res) => {
  const to = String(req.body?.to || "").trim();
  let ccRaw = req.body?.cc || '[]';
  let cc = [];
  if (Array.isArray(ccRaw)) cc = ccRaw.map(String).map(s => s.trim()).filter(Boolean);
  else {
    try { cc = JSON.parse(String(ccRaw)); } catch { cc = [] }
    if (!Array.isArray(cc)) cc = [];
    cc = cc.map(String).map(s => s.trim()).filter(Boolean);
  }
  const subject = String(req.body?.subject || "").trim();
  const body = String(req.body?.body || "").trim();

  console.log("[EMAIL_SEND] to=", to, "cc=", cc, "subject=", subject, "attachments=", (req.files || []).length);

  if (!to) return res.status(400).json({ success: false, error: "Le champ To est requis." });
  if (!subject) return res.status(400).json({ success: false, error: "Le champ Subject est requis." });
  if (!body) return res.status(400).json({ success: false, error: "Le contenu de l'email est requis." });

  const files = Array.isArray(req.files) ? req.files : [];

  // If attachments are present, handle sending via Nodemailer here
  if (files.length > 0) {
    // Validate files
    for (const f of files) {
      const mimetype = f.mimetype || '';
      if (!ALLOWED_MIMETYPES.has(mimetype)) {
        return res.status(400).json({ success: false, error: `Format de fichier non supporté: ${f.originalname}` });
      }
      if (f.size > 10 * 1024 * 1024) {
        return res.status(400).json({ success: false, error: `Fichier trop volumineux: ${f.originalname}` });
      }
    }

    // Build transporter
    const smtpUser = process.env.SMTP_USER || process.env.EMAIL_SENDER || process.env.EMAIL_USER || process.env.MAIL_USER;
    const smtpPass = process.env.SMTP_PASSWORD || process.env.EMAIL_PASSWORD || process.env.EMAIL_PASS || process.env.MAIL_PASS || process.env.GMAIL_APP_PASSWORD;
    const smtpHost = process.env.SMTP_HOST || process.env.EMAIL_HOST || process.env.MAIL_HOST || 'smtp.gmail.com';
    const smtpPort = Number(process.env.SMTP_PORT || process.env.EMAIL_PORT || process.env.MAIL_PORT || 587);

    if (!smtpUser || !smtpPass) {
      return res.status(500).json({ success: false, error: '❌ Email config manquante (.env) - définissez SMTP_USER et SMTP_PASSWORD (ou EMAIL_SENDER / EMAIL_PASSWORD).' });
    }

    const transporter = nodemailer.createTransport({
      host: smtpHost,
      port: smtpPort,
      secure: smtpPort === 465, // true for 465, false for other ports
      auth: { user: smtpUser, pass: smtpPass },
    });

    const attachments = files.map((f) => ({ filename: f.originalname, content: f.buffer, contentType: f.mimetype }));

    try {
      await transporter.sendMail({
        from: smtpUser,
        to,
        cc: cc.length ? cc.join(',') : undefined,
        subject,
        text: body,
        html: body.replace(/\n/g, '<br/>'),
        attachments,
      });

      return res.json({ success: true, message: 'Email envoyé avec succès (avec pièces jointes)' });
    } catch (err) {
      console.error('[EMAIL_SEND] Nodemailer error', err);
      return res.status(500).json({ success: false, error: String(err?.message || err) });
    }
  }

  // No attachments: fallback to existing Python helper to preserve behavior
  const { stdout, stderr, code } = await runPython(
    "ai_backend/services/BO4/send_marketing_email.py",
    [JSON.stringify({ to, cc, subject, body })]
  );

  if (code !== 0 || !stdout) {
    const lastLine = stderr.split("\n").filter(Boolean).at(-1) || "Erreur d'envoi email inconnue";
    return res.status(500).json({ success: false, error: lastLine });
  }

  try {
    const parsed = JSON.parse(stdout);
    return res.json(parsed);
  } catch {
    return res.json({ success: true, message: "Email envoyé avec succès" });
  }
});

export default router;