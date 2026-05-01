import Bo2Visit from "../models/bo2Visit.model.js";

export const createBo2Visit = async (data) => {
  return await Bo2Visit.create(data);
};

export const getAllBo2Visits = async () => {
  return await Bo2Visit.find().sort({ date: 1 });
};