// backend/routes/avatar.routes.js
import express from "express";
import fetch from "node-fetch";
import { createAvatarTalk } from "../services/avatar.service.js";

const router = express.Router();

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