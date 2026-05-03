//server.js
import express from "express";
import mongoose from "mongoose";
import dotenv from "dotenv";
import cors from "cors";

import testRoute from "./routes/testRoute.js";
import bo4Routes from "./routes/bo4.js"; // ✅ FIX
import doctorRoutes from "./routes/bo4Doctor.js";

dotenv.config();

const app = express();
app.use(cors());
app.use(express.json());
app.use("/api/doctors", doctorRoutes);

const PORT = process.env.PORT || 5000;

mongoose.connect(process.env.MONGO_URI)
  .then(() => {
    console.log("✅ MongoDB connecté");

    app.use("/test", testRoute);
    app.use("/api/bo4", bo4Routes); // ✅ METTRE ICI

    app.listen(PORT, () => {
      console.log(`🚀 Server running on port ${PORT}`);
    });

  })
  .catch(err => {
    console.error("❌ Erreur Mongo:", err);
  });