// backend/services/avatar.service.js
import fetch from "node-fetch";

const DID_API_URL = "https://api.d-id.com/talks";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function buildDidHeaders() {
  const DID_API_KEY = process.env.DID_API_KEY || "";
  if (!DID_API_KEY) {
    throw new Error("Missing DID_API_KEY in backend .env");
  }

  const basicToken = Buffer.from(DID_API_KEY, "utf8").toString("base64");
  return {
    Authorization: `Basic ${basicToken}`,
    "Content-Type": "application/json",
    Accept: "application/json",
  };
}

function extractVideoUrl(payload) {
  return payload?.result_url || payload?.video_url || payload?.url || null;
}

function detectLanguage(text) {
  if (!text || !String(text).trim()) return 'fr';
  const s = String(text).trim();
  // Arabic characters range
  const arabicRe = /[\u0600-\u06FF]/;
  if (arabicRe.test(s)) return 'ar';
  // If text contains accented French characters, treat as French
  const frenchAccentRe = /[éèêëàâäôöûùçœÉÈÊËÀÂÄÔÖÛÙÇŒ]/;
  if (frenchAccentRe.test(s)) return 'fr';
  // Common English words heuristic
  const englishWordsRe = /\b(the|and|is|you|hello|please|thank|with|for|this|that)\b/i;
  if (englishWordsRe.test(s)) return 'en';
  // Fallback: if only ASCII letters present, assume English
  const asciiRe = /[A-Za-z]/;
  if (asciiRe.test(s)) return 'en';
  return 'fr';
}

async function pollTalk(talkId, timeoutMs = 90000) {
  const startedAt = Date.now();
  const headers = buildDidHeaders();
  let lastPayload = null;

  while (Date.now() - startedAt < timeoutMs) {
    const response = await fetch(`${DID_API_URL}/${talkId}`, {
      method: "GET",
      headers,
    });

    const payload = await response.json().catch(() => ({}));
    console.log("FULL D-ID RESPONSE =", payload);
    lastPayload = payload;

    if (!response.ok) {
      const message = payload?.message || payload?.error || `D-ID talk poll failed (${response.status})`;
      throw new Error(message);
    }

    const status = String(payload?.status || payload?.state || "").toLowerCase();
    const videoUrl = extractVideoUrl(payload);

  if (status === "done" && payload?.result_url) {
  return {
    talk_id: talkId,
    status: "done",
    video_url: payload.result_url, // ✅ uniquement result_url
    raw: payload
  };
}

    if (["failed", "error", "canceled", "cancelled"].includes(status)) {
      throw new Error(payload?.error || payload?.message || `D-ID talk failed with status ${payload?.status}`);
    }

    await sleep(2000);
  }

const fallbackUrl = lastPayload?.result_url;  if (fallbackUrl) {
    return { talk_id: talkId, status: lastPayload?.status || "timeout", video_url: fallbackUrl, raw: lastPayload };
  }

  throw new Error("D-ID talk generation timed out before a video URL was available");
}

export async function createAvatarTalk({ text, lang = "fr", sourceUrl, presenterId }) {
  if (!text || !String(text).trim()) {
    throw new Error("Missing avatar text");
  }
  const chosenPresenter = presenterId || process.env.DID_PRESENTER_ID || "v2_agt_of2Hmo1n";
  console.log("[avatar.service] using presenter_id:", chosenPresenter);

  const voices = {
    fr: "fr-FR-DeniseNeural",
    en: "en-US-JennyNeural",
    ar: "ar-SA-ZariyahNeural",
  };

  const detected = lang && String(lang).trim() ? String(lang).toLowerCase() : detectLanguage(text);
  const voiceId = voices[detected] || voices.en;
  
  // Map language codes to locales for D-ID API
  const locales = {
    ar: "ar-SA",
    en: "en-US",
    fr: "fr-FR",
  };
  const locale = locales[detected] || locales.en;

  const response = await fetch(DID_API_URL, {
    method: "POST",
    headers: buildDidHeaders(),
    body: JSON.stringify({
  script: {
    type: "text",
    input: String(text).trim(),
    provider: {
      type: "microsoft",
      voice_id: voiceId,
      language: locale,
    },
  },
  source_url: process.env.DID_SOURCE_URL, // TON IMAGE
}),
  });
 
  console.log("✅ NEW VERSION AVATAR SERVICE LOADED");

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = payload?.message || payload?.error || payload?.detail || `D-ID error (${response.status})`;
    const err = new Error(message);
    err.statusCode = response.status;
    err.payload = payload;
    throw err;
  }

  const talkId = payload?.id || payload?.talk_id;
  if (!talkId) {
    const videoUrl = extractVideoUrl(payload);
    if (videoUrl) {
      return { talk_id: null, status: payload?.status || "done", video_url: videoUrl, raw: payload };
    }
    throw new Error("D-ID did not return a talk id or video URL");
  }

  return await pollTalk(talkId);
}

export async function createAgentTalk({ text }) {
  if (!text || !String(text).trim()) {
    throw new Error("Missing agent text");
  }

  const agentId = process.env.DID_AGENT_ID || "v2_agt_of2Hmo1n";
  const url = `https://api.d-id.com/agents/${agentId}/talk`;
  const body = { input: String(text).trim() };

  console.log(`[avatar.service] calling agent endpoint: ${url}`);
  console.log(`[avatar.service] request body:`, body);

  let response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: buildDidHeaders(),
      body: JSON.stringify(body),
    });
  } catch (netErr) {
    console.error("[avatar.service] network error calling agent endpoint:", netErr);
    const err = new Error("Network error contacting D-ID agents API");
    err.payload = { networkError: String(netErr) };
    throw err;
  }

  const textPayload = await response.text().catch(() => "");
  let payload;
  try {
    payload = textPayload ? JSON.parse(textPayload) : {};
  } catch (parseErr) {
    payload = { raw: textPayload };
  }

  console.log("AGENT RESPONSE status=", response.status, "payload=", payload);

  if (!response.ok) {
    const message = payload?.message || payload?.error || `Agent talk failed (${response.status})`;
    const err = new Error(message);
    err.statusCode = response.status;
    err.payload = payload;
    throw err;
  }

  return payload;
}