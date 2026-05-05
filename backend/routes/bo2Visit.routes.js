// routes/bo2Visit.routes.js
import express from "express";
import { createBo2Visit, getAllBo2Visits } from "../services/bo2Visit.service.js";

const router = express.Router();

// ➜ Ajouter visite
router.post("/add", async (req, res) => {
  try {
    console.log("📥 Requête POST /api/bo2-visits/add reçue");
    console.log("📦 Données reçues:", req.body);
    
    const visit = await createBo2Visit(req.body);
    
    console.log("✅ Visite sauvegardée:", visit._id);
    res.status(201).json(visit);
  } catch (err) {
    console.error("❌ Erreur lors de la sauvegarde:", err.message);
    res.status(500).json({ error: err.message });
  }
});

// ➜ Récupérer visites
router.get("/all", async (req, res) => {
  try {
    const visits = await getAllBo2Visits();
    res.json(visits);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

export default router;