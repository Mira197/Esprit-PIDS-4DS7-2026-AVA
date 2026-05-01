import mongoose from "mongoose";

const bo2VisitSchema = new mongoose.Schema({
  doctorName: { type: String, required: true },
  specialty: String,
  date: { type: Date, required: true },
  startTime: String,
  endTime: String,

  type: String, // visit, follow-up, objection
  priority: {
    type: String,
    enum: ["LOW", "MEDIUM", "HIGH"],
    default: "MEDIUM",
  },

  notes: String,

  createdAt: {
    type: Date,
    default: Date.now,
  },
});

export default mongoose.model("bo2Visit", bo2VisitSchema);