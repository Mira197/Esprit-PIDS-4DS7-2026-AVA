// backend/routes/avatar.routes.js
import express from "express";
import fetch from "node-fetch";
import { createAvatarTalk } from "../services/avatar.service.js";

const router = express.Router();

// POST /api/avatar/talk  → generate D-ID talking video
router.post("/talk", async (req, res) => {
  console.log("📥 Received /talk request", req.body);
  try {
    const { text, lang } = req.body || {};
    const result = await createAvatarTalk({ text, lang });
    console.log("✅ D-ID Video Generated:", result.video_url);
    res.json(result);
  } catch (err) {
    console.error("❌ /talk error:", err.message);
    res.status(err.statusCode || 500).json({ error: err.message, detail: err.payload || null });
  }
});

// GET /api/avatar/video-proxy?url=...  → CORS proxy for D-ID video
router.get("/video-proxy", async (req, res) => {
  const { url } = req.query;
  if (!url) return res.status(400).json({ error: "Missing url param" });
  try {
    const upstream = await fetch(url);
    if (!upstream.ok) return res.status(upstream.status).json({ error: `Upstream ${upstream.status}` });
    
    const buffer = await upstream.arrayBuffer();
    
    res.setHeader("Access-Control-Allow-Origin", "*");
    res.setHeader("Content-Type", upstream.headers.get("content-type") || "video/mp4");
    res.setHeader("Content-Length", buffer.byteLength);
    res.setHeader("Cache-Control", "public, max-age=86400");
    res.send(Buffer.from(buffer));
  } catch (err) {
    console.error("Video proxy error:", err);
    res.status(500).json({ error: "Video proxy failed" });
  }
});

export default router;
