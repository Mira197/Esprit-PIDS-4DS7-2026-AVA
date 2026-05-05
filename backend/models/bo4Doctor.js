// backend/models/bo4Doctor.js
import mongoose from "mongoose";

const doctorSchema = new mongoose.Schema({
  name:      { type: String, required: true },
  email:     { type: String, required: true },
  specialty: { type: String, required: true },
}, { timestamps: true });

export default mongoose.model("bo4_doctors", doctorSchema);