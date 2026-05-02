// backend/routes/bo4.js

import { Router }          from "express";
import { spawn }           from "child_process";
import { resolve, dirname } from "path";
import { fileURLToPath }   from "url";
import { existsSync }      from "fs";

const router = Router();
const __filename  = fileURLToPath(import.meta.url);
const __dirname   = dirname(__filename);
const PROJECT_ROOT = resolve(__dirname, "../../");

console.log(`[bo4] PROJECT_ROOT = ${PROJECT_ROOT}`);

// ── Lance Python avec encoding UTF-8 forcé (critique sur Windows) ────────────
function runPython(scriptRelPath, args = []) {
  return new Promise((res) => {
    const scriptAbs = resolve(PROJECT_ROOT, scriptRelPath);

    if (!existsSync(scriptAbs)) {
      return res({ stdout: "", stderr: `Script introuvable: ${scriptAbs}`, code: 1 });
    }

    const cmd = process.platform === "win32" ? "python" : "python3";

    console.log(`[bo4] ${cmd} "${scriptAbs}" ${args.map(a => `"${a}"`).join(" ")}`);

    const py = spawn(cmd, [scriptAbs, ...args], {
      cwd: PROJECT_ROOT,
      env: {
        ...process.env,
        // Force UTF-8 sur Windows — évite le crash charmap sur les emojis
        PYTHONIOENCODING: "utf-8",
        PYTHONUTF8: "1",
      },
    });

    const chunks  = [];
    const errChunks = [];

    // Collecter les bytes bruts (important pour les emojis UTF-8)
    py.stdout.on("data", (c) => chunks.push(c));
    py.stderr.on("data", (c) => errChunks.push(c));

    py.on("close", (code) => {
      const stdout = Buffer.concat(chunks).toString("utf-8").trim();
      const stderr = Buffer.concat(errChunks).toString("utf-8").trim();

      console.log(`[bo4] exit=${code} stdout=${JSON.stringify(stdout.slice(0, 120))}`);
      if (stderr) console.log(`[bo4 stderr]\n${stderr}`);

      res({ stdout, stderr, code });
    });

    py.on("error", (err) => {
      res({ stdout: "", stderr: `Cannot start ${cmd}: ${err.message}`, code: 1 });
    });

    // Timeout 60s
    setTimeout(() => {
      py.kill();
      res({ stdout: "", stderr: "Python timeout (60s)", code: 1 });
    }, 60_000);
  });
}

// ── POST /api/bo4/caption ─────────────────────────────────────────────────────
router.post("/caption", async (req, res) => {
  const { product, language, tone } = req.body;

  if (!product?.trim()) {
    return res.status(400).json({ success: false, error: "Le nom du produit est requis." });
  }

  const { stdout, stderr, code } = await runPython(
    "ai_backend/services/BO4/run_caption.py",
    [product.trim(), language || "français", tone || "Professionnel & inspirant"]
  );

  // Produit absent du RAG
  if (stdout === "PRODUCT_NOT_FOUND") {
    return res.json({
      success: false,
      error: `Produit "${product}" introuvable dans la base de données. Vérifiez l'orthographe ou ajoutez-le via RAG Upload.`,
    });
  }

  // Erreur Python réelle
  if (code !== 0 || !stdout) {
    const lastLine = stderr.split("\n").filter(Boolean).at(-1) ?? "Erreur Python inconnue";
    return res.status(500).json({ success: false, error: lastLine });
  }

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

  if (stdout === "PRODUCT_NOT_FOUND" || stdout.includes("PRODUCT_NOT_FOUND")) {
    return res.json({
      success: false,
      error: `Produit "${product}" introuvable dans la base de données.`,
    });
  }

  if (code !== 0 || !stdout) {
    const lastLine = stderr.split("\n").filter(Boolean).at(-1) ?? "Erreur Python inconnue";
    return res.status(500).json({ success: false, error: lastLine });
  }

  return res.json({ success: true, emailContent: stdout });
});

export default router;