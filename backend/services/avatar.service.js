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

      // Graceful fallback on Payment Required (402)
      if (result.status === 402) {
        console.warn(`⚠️ [D-ID] Level 1 Payment Required (402). Using fallback.`);
        const fallbackUrl = process.env.DID_FALLBACK_URL || null;
        return { talk_id: null, video_url: fallbackUrl, error: 'd-id_payment_required', message: result.payload?.error?.message || 'D-ID payment required' };
      }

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

  // Graceful fallback on Payment Required (402) for level 2
  if (result2.status === 402) {
    console.warn(`⚠️ [D-ID] Level 2 Payment Required (402). Using fallback.`);
    const fallbackUrl = process.env.DID_FALLBACK_URL || null;
    return { talk_id: null, video_url: fallbackUrl, error: 'd-id_payment_required', message: result2.payload?.error?.message || 'D-ID payment required' };
  }

  console.error("❌ [D-ID] All levels failed.", result2.payload);
  const finalErr = new Error(result2.payload?.message || result2.payload?.error?.message || `D-ID ${result2.status}`);
  finalErr.statusCode = result2.status;
  throw finalErr;
}