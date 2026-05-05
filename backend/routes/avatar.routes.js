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
router.post("/talk", async (req, res) => {
  try {
    const { text, lang, source_url, sourceUrl, presenter_id, presenterId } = req.body || {};
    const result = await createAvatarTalk({
      text,
      lang,
      sourceUrl: source_url || sourceUrl,
      presenterId: presenter_id || presenterId,
    });

    res.json(result);
  } catch (err) {
    res.status(err.statusCode || 500).json({
      error: err.message,
      detail: err.payload || null,
    });
  }
});

// 🎥 Video proxy endpoint to bypass CORS
router.get("/video-proxy", async (req, res) => {
  try {
    const { url } = req.query;
    if (!url || typeof url !== "string") {
      return res.status(400).json({ error: "Missing video URL" });
    }

    const response = await fetch(url);
    if (!response.ok) {
      return res.status(response.status).json({ error: `Failed to fetch video: ${response.status}` });
    }

    // Inspect upstream headers for diagnostics
    const contentType = response.headers.get("content-type") || "video/mp4";
    const contentLength = response.headers.get("content-length");
    console.log("[video-proxy] fetched:", url, "content-type:", contentType, "content-length:", contentLength);

    // Set CORS and video-friendly headers
    res.setHeader("Access-Control-Allow-Origin", "*");
    res.setHeader("Content-Type", contentType);
    if (contentLength) {
      try {
        res.setHeader("Content-Length", contentLength);
      } catch (e) {
        // ignore if header cannot be set for streamed responses
      }
    }
    res.setHeader("Accept-Ranges", "bytes");
    res.setHeader("Cache-Control", "public, max-age=86400");

    // Stream body to client
    response.body.pipe(res);
  } catch (err) {
    console.error("❌ Video proxy error:", err);
    res.status(500).json({ error: "Video proxy failed" });
  }
});

export default router;
