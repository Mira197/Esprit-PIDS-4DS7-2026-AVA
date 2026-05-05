// backend/services/avatar.service.js
import fetch from "node-fetch";

const DID_API_URL = "https://api.d-id.com/talks";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function buildHeaders() {
  const key = process.env.DID_API_KEY || "";
  if (!key) throw new Error("Missing DID_API_KEY");

  // Standard D-ID Basic Auth: Base64(email:password)
  const authValue = key.includes(":") ? Buffer.from(key).toString("base64") : key;

  return {
    "Authorization": `Basic ${authValue}`,
    "Content-Type": "application/json",
    "Accept": "application/json"
  };
}

function detectLang(text) {
  if (!text) return "fr";
  if (/[\u0600-\u06FF]/.test(text)) return "ar";
  if (/[éèêëàâäôöûùçœ]/i.test(text)) return "fr";
  if (/\b(the|and|is|you|hello|for|with)\b/i.test(text)) return "en";
  return "fr";
}

async function pollTalk(talkId, timeoutMs = 90000) {
  const headers = buildHeaders();
  const deadline = Date.now() + timeoutMs;
  let last = null;

  console.log(`⏳ [D-ID] Starting poll for talk: ${talkId}`);

  while (Date.now() < deadline) {
    await sleep(2000);
    const res = await fetch(`${DID_API_URL}/${talkId}`, { headers });
    last = await res.json().catch(() => ({}));
    
    const status = String(last?.status || "").toLowerCase();
    const url = last?.result_url || last?.video_url;
    
    console.log(`   -> Polling status: ${status}`);

    if (status === "done" && url) {
      console.log("✅ [D-ID] Video is READY:", url);
      return { talk_id: talkId, video_url: url };
    }
    
    if (["failed", "error", "canceled"].includes(status)) {
      console.error("❌ [D-ID] Error status:", last);
      throw new Error(last?.error?.message || `D-ID failed: ${status}`);
    }
  }
  
  const fallbackUrl = last?.result_url || last?.video_url;
  if (fallbackUrl) {
    console.log("⚠️ [D-ID] Timeout, but using fallback URL found:", fallbackUrl);
    return { talk_id: talkId, video_url: fallbackUrl };
  }
  throw new Error("D-ID timed out before video was ready");
}

export async function createAvatarTalk({ text, lang }) {
  if (!text?.trim()) throw new Error("Missing text");

  const detected = lang ? String(lang).toLowerCase() : detectLang(text);
  
  const elevenKey = process.env.ELEVEN_LABS_API_KEY;
  const voiceEN = process.env.ELEVEN_LABS_VOICE_EN;
  const voiceFR = process.env.ELEVEN_LABS_VOICE_FR;
  const voiceAR = process.env.ELEVEN_LABS_VOICE_AR;

  const microsoftVoice = {
    type: "microsoft",
    voice_id: detected === "ar" ? "ar-SA-ZariyahNeural" : detected === "fr" ? "fr-FR-DeniseNeural" : "en-US-JennyNeural",
    language: detected === "ar" ? "ar-SA" : detected === "fr" ? "fr-FR" : "en-US"
  };

  const attemptTalk = async (provider) => {
    const body = {
      source_url: process.env.DID_SOURCE_URL,
      script: { type: "text", input: text.trim().substring(0, 400), provider },
      config: { stitch: true, fluent: true },
    };
    const res = await fetch(DID_API_URL, {
      method: "POST",
      headers: buildHeaders(),
      body: JSON.stringify(body),
    });
    const payload = await res.json().catch(() => ({}));
    return { ok: res.ok, status: res.status, payload };
  };

  // TRY LEVEL 1: ElevenLabs
  if (elevenKey) {
    const voiceId = detected === "ar" ? voiceAR : detected === "fr" ? voiceFR : voiceEN;
    if (voiceId) {
      console.log(`🎙️ [D-ID] Level 1: ElevenLabs (${detected})`);
      const result = await attemptTalk({ 
        type: "elevenlabs", // 🔥 FIXED: No underscore
        voice_id: voiceId, 
        api_key: elevenKey 
      });
      
      if (result.ok) return await pollTalk(result.payload.id);
      
      console.warn(`⚠️ [D-ID] Level 1 Failed (${result.status}):`, result.payload?.error?.message || "Unknown");
    }
  }

  // TRY LEVEL 2: Microsoft (fallback inside D-ID)
  console.log(`🎙️ [D-ID] Level 2: Attempting Microsoft Voice (${detected})`);
  const result2 = await attemptTalk(microsoftVoice);
  
  if (result2.ok) {
    console.log("✅ [D-ID] Level 2 Success!");
    return await pollTalk(result2.payload.id);
  }

  console.error("❌ [D-ID] All levels failed.", result2.payload);
  const finalErr = new Error(result2.payload?.message || result2.payload?.error?.message || `D-ID ${result2.status}`);
  finalErr.statusCode = result2.status;
  throw finalErr;
}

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

export async function createAvatarTalk({ text, lang, sourceUrl, presenterId }) {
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

const detected = lang
  ? String(lang).toLowerCase()
  : detectLanguage(text);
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
