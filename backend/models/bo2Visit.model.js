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

  // Follow-up metadata derived from AI CRM
  follow_up_days: { type: Number, default: null },
  follow_up_date: { type: Date, default: null },
  interest_level: { type: String, enum: ["low", "medium", "high", null], default: null },
  objection: { type: String, default: null },
  engagement_obtained: { type: Boolean, default: false },

  createdAt: {
    type: Date,
    default: Date.now,
  },
});

export default mongoose.model("bo2Visit", bo2VisitSchema);