// backend/services/bo2Simulation.service.js
import { createBo2Visit } from "./bo2Visit.service.js";
import fetch from "node-fetch";

const AI_BRIDGE_URL = process.env.AI_BRIDGE_URL || "http://127.0.0.1:8001";

async function postJson(path, body, { timeoutMs = 20000 } = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);

  try {
    let res;
    try {
      res = await fetch(`${AI_BRIDGE_URL}${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body ?? {}),
        signal: controller.signal,
      });
    } catch (e) {
      const err = new Error(
        `AI bridge unreachable at ${AI_BRIDGE_URL}. Start it with: python -m uvicorn ai_backend.bridge_bo2:app --host 127.0.0.1 --port 8001`,
      );
      err.cause = e;
      throw err;
    }

    const text = await res.text();
    let json;
    try {
      json = text ? JSON.parse(text) : {};
    } catch {
      json = { raw: text };
    }

    if (!res.ok) {
      const detail = json?.detail || json?.error || json?.message || text || "AI bridge error";
      const err = new Error(detail);
      err.statusCode = res.status;
      err.payload = json;
      throw err;
    }

    return json;
  } finally {
    clearTimeout(timeout);
  }
}

export async function createSimulationSession({ doctorName, language } = {}) {
  console.log("[createSimulationSession] Creating session:", { doctorName, language });
  const result = await postJson("/bo2/session/new", {
    doctor_name: doctorName || "visiteur",
    language: language || null,
  });
  console.log("[createSimulationSession] ✅ Result:", JSON.stringify(result).substring(0, 200));
  return result;
}

export async function chatSimulation({ sessionId, message, doctorName, language } = {}) {
  const ai = await postJson("/bo2/chat", {
    session_id: sessionId,
    message,
    doctor_name: doctorName || null,
    language: language || null,
    // api_key intentionally omitted: bridge reads GROQ_API_KEY from env
  });

  let savedVisit = null;

  // Auto-save visit in Mongo when finished (same behavior as Streamlit)
  if (ai?.state?.visit_finished && ai?.state?.crm_data) {
    const crm = ai.state.crm_data;
    const score = Number(crm?.score_visite ?? ai?.state?.score ?? 0);

    // Helper: extract known CRM fields with fallbacks (handles English/French keys)
    const interest_level = crm?.interest_level ?? crm?.interest ?? crm?.interet ?? crm?.interest_level_fr ?? null;
    const objections = crm?.objections ?? crm?.objection ?? crm?.objection_type ?? crm?.objections_encountered ?? null;
    const objection = Array.isArray(objections) ? (objections[0] || null) : objections;
    const engagement_obtained = crm?.engagement_obtained ?? crm?.engagement_obtenu ?? crm?.engagement ?? ai?.state?.engagement_obtained ?? false;

    const computeNextVisitDays = (engagement, obj, interest) => {
      // if no engagement and explicit refusal → no follow-up
      const objText = (obj && String(obj).toLowerCase()) || "";
      if (!engagement && /refus|refusé|refuse|refusal|declin|reject/.test(objText)) return null;

      if (engagement || (interest && String(interest).toLowerCase() === "high")) return 3;

      if (obj) return 7;

      if (interest && String(interest).toLowerCase() === "medium") return 14;

      return 14;
    };

    const follow_up_days = computeNextVisitDays(engagement_obtained, objection, interest_level);
    const follow_up_date = follow_up_days == null ? null : new Date(Date.now() + follow_up_days * 24 * 60 * 60 * 1000).toISOString();

    const visitPayload = {
      doctorName: crm?.doctor_name || doctorName || "visiteur",
      specialty: crm?.specialty || ai?.state?.profile?.specialty,
      date: new Date().toISOString(),
      type: "visit",
      priority: score > 7 ? "HIGH" : "MEDIUM",
      notes: JSON.stringify(crm),
      // Persist follow-up metadata derived from CRM
      follow_up_days,
      follow_up_date,
      interest_level: interest_level ?? null,
      objection: objection ?? null,
      engagement_obtained: Boolean(engagement_obtained),
    };

    try {
      savedVisit = await createBo2Visit(visitPayload);
    } catch (e) {
      // Don't fail the chat if persistence fails
      savedVisit = { error: e?.message || String(e) };
    }
  }

  return { ...ai, savedVisit };
}

export async function resetSimulationSession({ sessionId } = {}) {
  return await postJson("/bo2/session/reset", { session_id: sessionId });
}

export async function analyzeDoctorProfile({ doctor, doctorName } = {}) {
  return await postJson("/bo2/calendar/profile/analyze", {
    doctor: doctor || {},
    doctor_name: doctorName || "Visiteur",
  });
}

export async function generateCalendarSchedule({ doctor, doctorName, numWeeks = 12, startDate } = {}) {
  return await postJson("/bo2/calendar/schedule", {
    doctor: doctor || {},
    doctor_name: doctorName || "Visiteur",
    num_weeks: numWeeks,
    start_date: startDate || new Date().toISOString(),
  });
}

export async function generateCalendarICS({ doctorName, schedule } = {}) {
  return await postJson("/bo2/calendar/ics", {
    doctor_name: doctorName || "Visiteur",
    schedule: schedule || [],
  });
}
