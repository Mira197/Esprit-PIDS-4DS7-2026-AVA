// services/bo2Visit.service.js
import Bo2Visit from "../models/bo2Visit.model.js";

const pad = (n) => String(n).padStart(2, '0');

const parseHHMM = (s) => {
  if (!s) return null;
  const m = String(s).trim().match(/(\d{1,2})\s*[:hH]\s*(\d{1,2})?/);
  if (!m) return null;
  const hh = Number(m[1]);
  const mm = m[2] ? Number(m[2]) : 0;
  if (Number.isNaN(hh) || Number.isNaN(mm)) return null;
  return { hh, mm };
};

const isWithinWorkingHours = (dateObj, inclusiveStart = 8, exclusiveEnd = 18) => {
  if (!(dateObj instanceof Date) || Number.isNaN(dateObj.getTime())) return false;
  const h = dateObj.getHours();
  const m = dateObj.getMinutes();
  // allow times >= inclusiveStart:00 and < exclusiveEnd:00
  if (h < inclusiveStart) return false;
  if (h >= exclusiveEnd) return false;
  return true;
};

export const createBo2Visit = async (data) => {
  // Validate/normalize time fields to ensure visits are within 08:00-18:00
  try {
    const onlyWeekdays = (process.env.ONLY_WEEKDAYS || 'false').toLowerCase() === 'true';

    // If startTime is provided, use it; otherwise, inspect date for time component
    let startHour = null;
    let startMinute = null;

    if (data.startTime) {
      const parsed = parseHHMM(data.startTime);
      if (!parsed) throw new Error('Invalid startTime format. Use HH:MM.');
      startHour = parsed.hh;
      startMinute = parsed.mm;
      // normalize startTime
      data.startTime = `${pad(startHour)}:${pad(startMinute)}`;
    } else if (data.date && String(data.date).includes('T')) {
      const d = new Date(data.date);
      if (!Number.isNaN(d.getTime())) {
        startHour = d.getHours();
        startMinute = d.getMinutes();
      }
    }

    if (startHour !== null) {
      const dateForCheck = data.date ? new Date(data.date) : new Date();
      // if only startTime provided without date, create a date with today's date
      if (!data.date) {
        const now = new Date();
        dateForCheck.setHours(startHour, startMinute, 0, 0);
      } else if (!String(data.date).includes('T')) {
        // date provided without time -> set time from startHour/startMinute
        const dd = new Date(data.date);
        dd.setHours(startHour, startMinute, 0, 0);
        dateForCheck.setTime(dd.getTime());
      }

      if (!isWithinWorkingHours(dateForCheck)) {
        throw new Error('Visits must be scheduled between 08:00 and 18:00 local time.');
      }

      if (onlyWeekdays) {
        const day = dateForCheck.getDay();
        if (day === 0 || day === 6) throw new Error('Visits may only be scheduled on weekdays (Mon-Fri).');
      }
    }

    // If follow_up_date exists, validate it too
    if (data.follow_up_date) {
      const f = new Date(data.follow_up_date);
      if (!Number.isNaN(f.getTime())) {
        if (!isWithinWorkingHours(f)) throw new Error('Follow-up date must be between 08:00 and 18:00.');
        if (onlyWeekdays) {
          const fd = f.getDay();
          if (fd === 0 || fd === 6) throw new Error('Follow-up must be scheduled on a weekday.');
        }
      }
    }

  } catch (e) {
    // Bubble validation errors to caller (route will return 500 currently)
    throw e;
  }

  return await Bo2Visit.create(data);
};

export const getAllBo2Visits = async () => {
  return await Bo2Visit.find().sort({ date: 1 });
};