// server.js
import express from "express";
import mongoose from "mongoose";
import dotenv from "dotenv";
import cors from "cors";

import testRoute from "./routes/testRoute.js";
import avatarRoute from "./routes/avatar.routes.js";
import avatarAyaRoute from "./routes/avatarAya.routes.js";

import bo4Routes from "./routes/bo4.js"; // ✅ FIX
import doctorRoutes from "./routes/bo4Doctor.js";
import marketingRoutes from "./routes/marketing.js";

import reportRoute from "./routes/reportRoute.js";
import bo2VisitRoutes from "./routes/bo2Visit.routes.js";
import bo2SimulationRoutes from "./routes/bo2Simulation.routes.js";

dotenv.config();

const app = express();
app.use(cors());

app.use(express.json());
app.use("/api/doctors", doctorRoutes);
// Augmenter la limite de payload pour les gros rapports JSON
app.use(express.json({ limit: '50mb' }));
app.use(express.urlencoded({ limit: '50mb', extended: true }));


//app.use("/avatar", avatarRoutes);
//app.use("/avatarAya", avatarAyaRoutes);
app.use("/api/bo2-visits", bo2VisitRoutes);
app.use("/api/bo2-simulation", bo2SimulationRoutes);
const PORT = process.env.PORT || 5000;

// Use fallback MongoDB URI if not defined
const MONGO_URI = process.env.MONGO_URI || "mongodb://localhost:27017/ava";

mongoose.connect(MONGO_URI)
  .then(() => {
    console.log("✅ MongoDB connecté");

    app.use("/test", testRoute);
    app.use("/api/avatar", avatarRoute);
    app.use("/api/avatarAya", avatarAyaRoute);


    app.use("/api/bo4", bo4Routes); // ✅ METTRE ICI
    app.use("/api/marketing", marketingRoutes);

    app.use("/api/reports", reportRoute);

    console.log("📝 Routes enregistrées:");
    console.log("  - GET  /test/all");
    console.log("  - GET  /test/add");
    console.log("  - POST /api/reports");
    console.log("  - GET  /api/reports");
    console.log("  - GET  /api/reports/doctor/:doctor_id");
    console.log("  - GET  /api/reports/:id");
    console.log("  - POST /api/marketing/send-email");


    app.listen(PORT, () => {
      console.log(`🚀 Server running on port ${PORT}`);
      console.log(`📍 Testez: http://localhost:${PORT}/api/reports`);
    });

  })
  .catch(err => {
    console.error("❌ Erreur MongoDB:", err.message);
    console.error("\n⚠️  MongoDB connection failed!");
    console.error("Make sure MongoDB is running on localhost:27017");
    console.error("Or set MONGO_URI in .env file");
    console.error(`Current MONGO_URI: ${MONGO_URI}`);
    console.error("\nServer will still start but database operations will fail.\n");
    
    // Still start the server for API endpoints that don't need DB
    app.listen(PORT, () => {
      console.log(`🚀 Server running on port ${PORT} (DB unavailable)`);
    });
  });