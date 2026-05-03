// server.js
import express from "express";
import mongoose from "mongoose";
import dotenv from "dotenv";
import cors from "cors";

import testRoute from "./routes/testRoute.js";
import avatarRoutes from "./routes/avatar.routes.js";
import bo2VisitRoutes from "./routes/bo2Visit.routes.js";
import bo2SimulationRoutes from "./routes/bo2Simulation.routes.js";

dotenv.config();

const app = express();
app.use(cors());
app.use(express.json());
app.use("/avatar", avatarRoutes);
app.use("/api/bo2-visits", bo2VisitRoutes);
app.use("/api/bo2-simulation", bo2SimulationRoutes);
const PORT = process.env.PORT || 5000;

// 🔥 attendre connexion Mongo avant start serveur
mongoose.connect(process.env.MONGO_URI)
  .then(() => {
    console.log("✅ MongoDB connecté");

    app.use("/test", testRoute);

    app.listen(PORT, () => {
      console.log(`🚀 Server running on port ${PORT}`);
    });

  })
  .catch(err => {
    console.error("❌ Erreur Mongo:", err);
  });