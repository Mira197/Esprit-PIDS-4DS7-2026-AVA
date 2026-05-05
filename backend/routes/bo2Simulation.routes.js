// backend/routes/bo2Simulation.routes.js
import express from "express";
import {
  chatSimulation,
  analyzeDoctorProfile,
  createSimulationSession,
  generateCalendarICS,
  generateCalendarSchedule,
  resetSimulationSession,
} from "../services/bo2Simulation.service.js";

const router = express.Router();

router.get("/health", async (_req, res) => {
  res.json({ ok: true });
});

// Create a new BO2 simulation session (in the Python bridge)
router.post("/session/new", async (req, res) => {
  try {
    const { doctorName, language } = req.body || {};
    console.log("[/session/new] Request:", { doctorName, language });
    const data = await createSimulationSession({ doctorName, language });
    console.log("[/session/new] ✅ Response sessionId:", data?.session_id);
    res.status(201).json(data);
  } catch (err) {
    console.error("[/session/new] ❌ Error:", err.message);
    res.status(err.statusCode || 500).json({ error: err.message });
  }
});

// Chat endpoint: user message -> AI response (plus optional Mongo auto-save when finished)
router.post("/chat", async (req, res) => {
  try {
    const { sessionId, message, doctorName, language } = req.body || {};

    if (!sessionId) return res.status(400).json({ error: "Missing sessionId" });
    if (!message) return res.status(400).json({ error: "Missing message" });

    console.log("[/chat] Request:", { sessionId: sessionId?.substring(0, 8) + "...", message: message?.substring(0, 50) });
    const data = await chatSimulation({ sessionId, message, doctorName, language });
    console.log("[/chat] ✅ Response state stage:", data?.state?.stage);
    res.json(data);
  } catch (err) {
    console.error("[/chat] ❌ Error:", err.message);
    res.status(err.statusCode || 500).json({ error: err.message, detail: err.payload || null });
  }
});

router.post("/session/reset", async (req, res) => {
  try {
    const { sessionId } = req.body || {};
    if (!sessionId) return res.status(400).json({ error: "Missing sessionId" });

    const data = await resetSimulationSession({ sessionId });
    res.json(data);
  } catch (err) {
    res.status(err.statusCode || 500).json({ error: err.message });
  }
});

router.post("/calendar/profile/analyze", async (req, res) => {
  try {
    const { doctor, doctor_name } = req.body || {};
    const data = await analyzeDoctorProfile({ doctor, doctorName: doctor_name });
    res.json(data);
  } catch (err) {
    res.status(err.statusCode || 500).json({ error: err.message, detail: err.payload || null });
  }
});

router.post("/calendar/schedule", async (req, res) => {
  try {
    const { doctor, doctor_name, num_weeks, start_date } = req.body || {};
    const data = await generateCalendarSchedule({
      doctor,
      doctorName: doctor_name,
      numWeeks: num_weeks,
      startDate: start_date,
    });
    res.json(data);
  } catch (err) {
    res.status(err.statusCode || 500).json({ error: err.message, detail: err.payload || null });
  }
});

router.post("/calendar/ics", async (req, res) => {
  try {
    const { doctor_name, schedule } = req.body || {};
    const data = await generateCalendarICS({ doctorName: doctor_name, schedule });
    res.json(data);
  } catch (err) {
    res.status(err.statusCode || 500).json({ error: err.message, detail: err.payload || null });
  }
});

// TTS endpoint: forward to AI bridge gTTS service
router.post("/tts", async (req, res) => {
  try {
    const { text, language } = req.body || {};
    if (!text) return res.status(400).json({ error: "Missing text" });
    
    const lang = language || "FR";
    const AI_BRIDGE_URL = process.env.AI_BRIDGE_URL || "http://127.0.0.1:8000";
    
    const response = await fetch(`${AI_BRIDGE_URL}/bo2/tts`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, language: lang }),
    });
    
    if (!response.ok) {
      const errorText = await response.text();
      return res.status(response.status).json({ error: errorText });
    }
    
    const data = await response.json();
    res.json(data);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

export default router;
