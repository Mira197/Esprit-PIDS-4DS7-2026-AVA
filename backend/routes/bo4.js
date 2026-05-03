// backend/routes/bo4.js
import { Router }           from "express";
import { spawn }            from "child_process";
import { resolve, dirname } from "path";
import { fileURLToPath }    from "url";
import { existsSync }       from "fs";

const router = Router();
const __filename   = fileURLToPath(import.meta.url);
const __dirname    = dirname(__filename);
const PROJECT_ROOT = resolve(__dirname, "../../");

console.log(`[bo4] PROJECT_ROOT = ${PROJECT_ROOT}`);

// ── runPython: always returns { stdout, stderr, code } ───────────────────────
function runPython(scriptRelPath, args = []) {
  return new Promise((done) => {
    const scriptAbs = resolve(PROJECT_ROOT, scriptRelPath);

    if (!existsSync(scriptAbs)) {
      return done({ stdout: "", stderr: `Script introuvable: ${scriptAbs}`, code: 1 });
    }

    const cmd = process.platform === "win32" ? "python" : "python3";
    console.log(`[bo4] ${cmd} "${scriptAbs}"`);

    const py = spawn(cmd, [scriptAbs, ...args], {
      cwd: PROJECT_ROOT,
      env: { ...process.env, PYTHONIOENCODING: "utf-8", PYTHONUTF8: "1" },
    });

    const out = [], err = [];
    py.stdout.on("data", c => out.push(c));
    py.stderr.on("data", c => err.push(c));

    py.on("close", code => {
      const stdout = Buffer.concat(out).toString("utf-8").trim();
      const stderr = Buffer.concat(err).toString("utf-8").trim();
      console.log(`[bo4] exit=${code} | stdout(120)=${JSON.stringify(stdout.slice(0, 120))}`);
      if (stderr) console.log(`[bo4 stderr]\n${stderr}`);
      done({ stdout, stderr, code });
    });

    py.on("error", e => done({ stdout: "", stderr: `Cannot start ${cmd}: ${e.message}`, code: 1 }));
    setTimeout(() => { py.kill(); done({ stdout: "", stderr: "Timeout 60s", code: 1 }); }, 60_000);
  });
}

// ── POST /api/bo4/caption ─────────────────────────────────────────────────────
router.post("/caption", async (req, res) => {
  const { product, language, tone } = req.body;

  if (!product?.trim()) {
    return res.status(400).json({ success: false, error: "Le nom du produit est requis." });
  }

  // ✅ Destructure correctly — stdout is the string, NOT the whole object
  const { stdout, stderr, code } = await runPython(
    "ai_backend/services/BO4/run_caption.py",
    [product.trim(), language || "français", tone || "Professionnel & inspirant"]
  );

  if (stdout.includes("not found in database") || stdout.includes("PRODUCT_NOT_FOUND")) {
    return res.json({ success: false, error: `Produit "${product}" introuvable dans la base de données.` });
  }

  if (code !== 0 || !stdout) {
    const lastLine = stderr.split("\n").filter(Boolean).at(-1) ?? "Erreur Python inconnue";
    return res.status(500).json({ success: false, error: lastLine });
  }

  // ✅ stdout is a plain string (the caption text)
  return res.json({ success: true, caption: stdout });
});

// ── POST /api/bo4/email ───────────────────────────────────────────────────────
router.post("/email", async (req, res) => {
  const { product, target, language, doctorEmail } = req.body;

  if (!product?.trim()) {
    return res.status(400).json({ success: false, error: "Le nom du produit est requis." });
  }

  const { stdout, stderr, code } = await runPython(
    "ai_backend/services/BO4/Run_email.py",
    [product.trim(), target || "Doctor", language || "français", doctorEmail || ""]
  );

  if (stdout.includes("PRODUCT_NOT_FOUND")) {
    return res.json({ success: false, error: `Produit "${product}" introuvable dans la base de données.` });
  }

  if (code !== 0 || !stdout) {
    const lastLine = stderr.split("\n").filter(Boolean).at(-1) ?? "Erreur Python inconnue";
    return res.status(500).json({ success: false, error: lastLine });
  }

  return res.json({ success: true, emailContent: stdout });
});

// ── POST /api/bo4/improve — NLP correction ────────────────────────────────────
router.post("/improve", async (req, res) => {
  const { caption, language } = req.body;

  if (!caption?.trim()) {
    return res.json({ success: false, error: "Caption vide." });
  }

  const { stdout, stderr, code } = await runPython(
    "ai_backend/services/BO4/run_improve_caption.py",
    [caption.trim(), language || "français"]
  );

  if (["EMPTY_INPUT", "NO_API_KEY", "LLM_ERROR", "PYTHON_ERROR"].includes(stdout)) {
    return res.json({ success: false, error: stdout });
  }

  if (code !== 0 || !stdout) {
    return res.status(500).json({ success: false, error: stderr || "Erreur NLP" });
  }

  return res.json({ success: true, caption: stdout });
});

export default router;