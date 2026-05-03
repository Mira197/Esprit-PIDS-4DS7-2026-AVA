// backend/routes/bo4Doctor.js
import { Router } from "express";
import Doctor from "../models/bo4Doctor.js";

const router = Router();

// ── GET /api/doctors/specialties — liste des spécialités uniques ──────────────
router.get("/specialties", async (req, res) => {
  try {
    const specialties = await Doctor.distinct("specialty");
    res.json({ success: true, specialties: specialties.sort() });
  } catch (err) {
    res.status(500).json({ success: false, error: err.message });
  }
});

// ── GET /api/doctors?specialty=Pharmacist — doctors par spécialité ────────────
router.get("/", async (req, res) => {
  try {
    const filter = req.query.specialty
      ? { specialty: req.query.specialty }
      : {};
    const doctors = await Doctor.find(filter).select("name email specialty").sort("name");
    res.json({ success: true, doctors });
  } catch (err) {
    res.status(500).json({ success: false, error: err.message });
  }
});

// ── POST /api/doctors/add — ajouter un doctor ─────────────────────────────────
router.post("/add", async (req, res) => {
  try {
    const doctor = new Doctor(req.body);
    await doctor.save();
    res.json({ success: true, doctor });
  } catch (err) {
    res.status(500).json({ success: false, error: err.message });
  }
});

// ── POST /api/doctors/seed — données de test ──────────────────────────────────
router.post("/seed", async (req, res) => {
  try {
    const testDoctors = [
      { name: "Dr Aya",     email: "Aya@gmail.com",     specialty: "Pharmacist" },
      { name: "Dr Farah",   email: "Farah@gmail.com",   specialty: "Pédiatre" },
      { name: "Dr Hedi",    email: "Hedi@gmail.com",     specialty: "Pharmacist" },
      { name: "Dr Mehdi",   email: "mehdi@gmail.com",    specialty: "Doctor" },
      { name: "Dr Sara",    email: "sara@gmail.com",     specialty: "Doctor" },
      { name: "Dr Karim",   email: "karim@gmail.com",    specialty: "Specialist" },
      { name: "Dr Leila",   email: "leila@gmail.com",    specialty: "Specialist" },
      { name: "Dr Omar",    email: "omar@gmail.com",     specialty: "Hospital Administrator" },
      { name: "Dr Nadia",   email: "nadia@gmail.com",    specialty: "Pédiatre" },
      { name: "Dr Youssef", email: "youssef@gmail.com",  specialty: "Doctor" },
    ];
    await Doctor.insertMany(testDoctors, { ordered: false });
    res.json({ success: true, message: `${testDoctors.length} doctors added` });
  } catch (err) {
    // ignore duplicate key errors
    res.json({ success: true, message: "Seed done (some may already exist)" });
  }
});

export default router;