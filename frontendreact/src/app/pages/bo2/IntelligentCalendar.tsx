import React, { useEffect, useState, useCallback, useRef } from 'react';
import { createPortal } from 'react-dom';
import axios from 'axios';
import FullCalendar from '@fullcalendar/react';
import dayGridPlugin from '@fullcalendar/daygrid';
import timeGridPlugin from '@fullcalendar/timegrid';
import interactionPlugin from '@fullcalendar/interaction';
import { format, parseISO } from 'date-fns';
import { fr } from 'date-fns/locale';
import { Bell } from 'lucide-react';

// ─── TYPES ──────────────────────────────────────────────────────────────────

interface DoctorProfile {
  name: string;
  specialty: string;
  style: string;
  timePressure: 'low' | 'medium' | 'high';
  sentimentScore: number;
}

interface Visit {
  week: number;
  date: string;
  day_name: string;
  time: string;
  duration: string;
  priority: 'HIGH' | 'MEDIUM' | 'LOW';
  confidence?: number;
  notes?: string;
}

interface CalendarEvent {
  title: string;
  start: string;
  color?: string;
  extendedProps?: Record<string, unknown>;
}

interface Insights {
  frequency_days: number;
  best_time: string;
  optimal_duration: string;
  style_tips: string[];
  confidence: number;
  data_source: string;
}

// ─── CONFIGURATION & ENVIRONMENT ────────────────────────────────────────────

// ✅ Environment-based API URLs
const API_BASE = `${import.meta.env.VITE_API_URL || 'http://localhost:5000'}/api/bo2-simulation`;
const MONGO_API = `${import.meta.env.VITE_API_URL || 'http://localhost:5000'}/api/bo2-visits/all`;

// ✅ Centralized configuration
const CONFIG = {
  WORKING_HOURS: {
    start: '08:00',
    end: '18:00',
    days: [1, 2, 3, 4, 5], // Monday-Friday (0=Sunday, 6=Saturday)
  },
  COLORS: {
    followUp: '#20AA99',
    visit: '#2F748E',
    highPriority: '#ef4444',
    objection: '#f59e0b',
    accent: '#20AA99',
    accentDark: '#2F748E',
    border: 'rgba(32,170,153,0.12)',
  },
  LABELS: {
    followUp: 'Follow-up',
    visitScheduled: 'Visite planifiée',
    highPriority: 'Priorité haute',
    allEvents: 'Tous les événements',
    onlyAiEvents: 'Show only AI events',
    onlyRealVisits: 'Show only real visits',
    config: '⚙️ Configuration',
    autoRefresh: 'Auto-refresh actif',
    autoRefreshLoading: '⏳ Auto-refresh...',
    doctorName: 'Nom du médecin',
    specialty: 'Spécialité',
    commercialStyle: 'Style commercial',
    timePressure: 'Pression temps',
    configHint: 'Le planning se met à jour automatiquement quand la configuration change.',
    aiAdvice: '💡 Conseils IA',
    nextVisitRecommended: 'Prochaine visite recommandée',
    actualVisits: 'Visites Réelles',
    visitRecorded: 'visite(s) enregistrée(s)',
    noVisits: '📭 Aucune visite enregistrée — complétez une simulation pour en créer.',
    daysBetweenVisits: 'Jours entre visites',
    optimalFrequency: 'fréquence optimale',
    aiConfidence: 'Confiance IA',
    precisionLevel: 'niveau de précision',
    bestTimeSlot: 'Meilleur créneau',
    calendarTitle: 'Calendrier Intelligent',
    calendarSubtitle: 'AVA · Planning de Visites Médicales',
    exportIcs: '⬇️ Exporter en .ics (Google Calendar)',
    exportJson: '📋 Exporter JSON',
    calendarTabLabel: '📅 Calendrier Visuel',
    tableTabLabel: '📋 Vue Tableau',
    historyTabLabel: '🏥 Visites Réelles',
    noScheduleData: 'Aucune donnée — rechargez le planning',
    refresh: '🔄 Actualiser',
    loadingMessage: '⏳ Chargement du planning intelligent…',
    footer: '🧠 Calendrier Intelligent BO2 · AVA Medical Delegate · © ALIA',
    friendlyStyle: 'Amical',
    formalStyle: 'Formel',
    directStyle: 'Direct',
    lowTimePressure: 'Faible',
    mediumTimePressure: 'Moyenne',
    highTimePressure: 'Élevée',
  },
};

type VisitResult = {
  interest_level?: 'high' | 'medium' | 'low';
  objection?: string | boolean | null;
  engagement_obtained?: boolean;
  needs_clarification?: boolean;
  refusal?: boolean;
  next_action?: string;
  score_visite?: number;
  score?: number;
  objections?: string[] | string;
};

type FollowUpDecision = {
  days: number | null;
  reason: string;
  reasonKey: 'refusal' | 'engagement' | 'objection' | 'interest' | 'default';
};

type EventFilterMode = 'all' | 'ai' | 'mongo';

type ReminderLevel = 'J7' | 'J1' | 'H1';

type Notification = {
  id: string;
  message: string;
  date: string;
  read: boolean;
  level: ReminderLevel;
};

const parseVisitResult = (visit: Visit): VisitResult | null => {
  if (!visit.notes) return null;

  try {
    const parsed = JSON.parse(visit.notes) as VisitResult;
    return parsed && typeof parsed === 'object' ? parsed : null;
  } catch {
    return null;
  }
};

const computeNextVisitDays = (result?: VisitResult | null): FollowUpDecision => {
  if (!result) {
    return { days: 14, reason: 'Follow-up (Default)', reasonKey: 'default' };
  }

  const objections = Array.isArray(result.objections)
    ? result.objections
    : typeof result.objections === 'string' && result.objections.trim()
      ? [result.objections]
      : [];

  const refusalText = [result.next_action, result.objection, ...objections]
    .filter(Boolean)
    .join(' ')
    .toLowerCase();

  if (result.refusal === true || /\b(refus|refuse|declin|rejet)\b/.test(refusalText)) {
    return { days: null, reason: 'No follow-up (Refusal)', reasonKey: 'refusal' };
  }

  if (result.engagement_obtained || result.interest_level === 'high') {
    return { days: 3, reason: 'Follow-up (Engagement)', reasonKey: 'engagement' };
  }

  if (result.objection || objections.length > 0) {
    return { days: 7, reason: 'Follow-up (Objection)', reasonKey: 'objection' };
  }

  if (result.interest_level === 'medium') {
    return { days: 14, reason: 'Follow-up (Interest)', reasonKey: 'interest' };
  }

  if (result.interest_level === 'low') {
    return { days: 14, reason: 'Follow-up (Low interest)', reasonKey: 'interest' };
  }

  if (typeof result.score_visite === 'number' || typeof result.score === 'number') {
    const score = Number(result.score_visite ?? result.score ?? 0);
    if (score >= 8) return { days: 3, reason: 'Follow-up (High score)', reasonKey: 'engagement' };
    if (score >= 5) return { days: 14, reason: 'Follow-up (Moderate score)', reasonKey: 'interest' };
    return { days: 14, reason: 'Follow-up (Default)', reasonKey: 'default' };
  }

  return { days: 14, reason: 'Follow-up (Default)', reasonKey: 'default' };
};

// ✅ Helper: add business days (skip weekends: Saturday=6, Sunday=0)
function addBusinessDays(date: Date, days: number): Date {
  const result = new Date(date);
  let added = 0;

  while (added < days) {
    result.setDate(result.getDate() + 1);
    const day = result.getDay();

    // Skip weekend (Saturday = 6, Sunday = 0)
    if (day !== 0 && day !== 6) {
      added++;
    }
  }

  return result;
}

// ✅ Helper: sanitize date to ensure it's not on weekend
function sanitizeVisitDate(dateStr: string | Date): Date {
  const date = typeof dateStr === 'string' ? parseISO(dateStr) : new Date(dateStr);
  // If Sunday (0), move to Monday; if Saturday (6), move to Monday
  const day = date.getDay();
  if (day === 0) {
    date.setDate(date.getDate() + 1);
  } else if (day === 6) {
    date.setDate(date.getDate() + 2);
  }
  return date;
}

const fetchVisitsFromMongo = async (): Promise<CalendarEvent[]> => {
  try {
    const res = await axios.get(MONGO_API);
    const visits = res.data;
    const events: CalendarEvent[] = [];
    for (const v of visits) {
      // ✅ Sanitize initial visit date (skip weekends)
      const sanitizedDate = sanitizeVisitDate(v.date).toISOString();
      events.push({
        title: `Visite réelle — ${v.doctorName}`,
        start: sanitizedDate,
        color: CONFIG.COLORS.visit,
        extendedProps: {
          source: 'mongo',
          specialty: (v as Visit & { specialty?: string }).specialty ?? null,
          style: (v as Visit & { style?: string }).style ?? null,
          timePressure: (v as Visit & { timePressure?: string }).timePressure ?? null,
        },
      });
      const visitResult = parseVisitResult(v);
      const decision = computeNextVisitDays(visitResult);
      const scoreVisite = visitResult?.score_visite ?? visitResult?.score ?? null;
      const objectionText = Array.isArray(visitResult?.objections)
        ? visitResult?.objections?.join(', ')
        : (visitResult?.objections ?? visitResult?.objection ?? null);

      if (decision.days !== null) {
        // ✅ Sanitize backend date to skip weekends
        const visitDate = sanitizeVisitDate(v.date);
        // ✅ Use business days helper (skips weekends)
        const followUpDate = addBusinessDays(visitDate, decision.days);
        events.push({
          title: `Follow-up — ${v.doctorName}`,
          start: followUpDate.toISOString(),
          color: decision.reasonKey === 'engagement' ? CONFIG.COLORS.followUp : decision.reasonKey === 'objection' ? CONFIG.COLORS.objection : CONFIG.COLORS.visit,
          extendedProps: {
            followUpDays: decision.days,
            decisionReason: decision.reason,
            decisionReasonKey: decision.reasonKey,
            score_visite: scoreVisite,
            interest_level: visitResult?.interest_level ?? null,
            objection: objectionText,
            engagement_obtained: Boolean(visitResult?.engagement_obtained),
            refusal: Boolean(visitResult?.refusal),
            specialty: (v as Visit & { specialty?: string }).specialty ?? null,
            style: (v as Visit & { style?: string }).style ?? null,
            timePressure: (v as Visit & { timePressure?: string }).timePressure ?? null,
            source: 'ai',
          },
        });
      }
    }
    return events;
  } catch {
    return [];
  }
};

const pad2 = (n: number | string) => String(n).padStart(2, '0');

const normalizeTimeString = (s?: string) => {
  if (!s) return null;
  const m = String(s).trim().match(/(\d{1,2})\s*[:hH]\s*(\d{1,2})?/);
  if (!m) return null;
  const hh = Number(m[1]);
  const mm = m[2] ? Number(m[2]) : 0;
  return `${pad2(hh)}:${pad2(mm)}`;
};

const combineDateAndTime = (dateStr: string, timeStr?: string) => {
  try {
    if (!dateStr) return null;
    // if date already contains time, prefer it
    if (dateStr.includes('T')) return dateStr;
    const t = normalizeTimeString(timeStr) || '09:00';
    const [hh, mm] = t.split(':').map(Number);
    const d = new Date(dateStr);
    d.setHours(hh, mm, 0, 0);
    return d.toISOString();
  } catch {
    return dateStr;
  }
};

const fetchDoctorInsights = async (doctor: DoctorProfile, doctorName: string): Promise<Insights> => {
  const res = await axios.post(`${API_BASE}/calendar/profile/analyze`, { doctor, doctor_name: doctorName });
  return res.data;
};

const fetchSchedule = async (doctor: DoctorProfile, doctorName: string, weeks = 12): Promise<Visit[]> => {
  const res = await axios.post(`${API_BASE}/calendar/schedule`, {
    doctor, doctor_name: doctorName, num_weeks: weeks, start_date: new Date().toISOString(),
  });
  return res.data;
};

const fetchICSFile = async (doctorName: string, schedule: Visit[]): Promise<string> => {
  const res = await axios.post(`${API_BASE}/calendar/ics`, { doctor_name: doctorName, schedule });
  return res.data.ics_content;
};

const getWorkingHoursForDoctor = (doctor: DoctorProfile) => {
  if (doctor.timePressure === 'high') {
    return { start: '09:00', end: '17:00', days: CONFIG.WORKING_HOURS.days };
  }

  if (doctor.timePressure === 'low') {
    return { start: '08:00', end: '19:00', days: CONFIG.WORKING_HOURS.days };
  }

  return CONFIG.WORKING_HOURS;
};

const filterEventsByDoctor = (events: CalendarEvent[], mode: EventFilterMode) => {
  if (mode === 'all') {
    return events;
  }

  return events.filter((event) => {
    const props = (event.extendedProps || {}) as Record<string, unknown>;
    return (props.source as string | undefined) === mode;
  });
};

const NOTIFICATION_SCAN_INTERVAL_MS = 30 * 1000;
const REMINDER_OFFSETS: Record<ReminderLevel, number> = {
  J7: 7 * 24 * 60 * 60 * 1000,
  J1: 24 * 60 * 60 * 1000,
  H1: 60 * 60 * 1000,
};

const getEventDoctorName = (title: string) => {
  const cleanedTitle = title.replace(/^🤖\s*/u, '').replace(/^📅\s*/u, '').trim();
  const parts = cleanedTitle.split('—');
  return (parts[parts.length - 1] || cleanedTitle).trim();
};

const getEventDate = (dateValue: string) => {
  const parsed = parseISO(dateValue);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
};

const buildReminderNotification = (event: CalendarEvent, level: ReminderLevel, now: Date): Notification | null => {
  const props = (event.extendedProps || {}) as Record<string, unknown>;
  if ((props.source as string | undefined) !== 'ai') {
    return null;
  }

  const eventDate = getEventDate(event.start);
  if (!eventDate) {
    return null;
  }

  const reminderDate = new Date(eventDate.getTime() - REMINDER_OFFSETS[level]);
  if (now < reminderDate) {
    return null;
  }

  const doctorName = getEventDoctorName(event.title);
  const timeLabel = format(eventDate, 'HH:mm');

  let message = '';
  if (level === 'J7') {
    message = `📅 Préparer follow-up avec ${doctorName} le ${format(eventDate, 'dd/MM')} à ${timeLabel}`;
  } else if (level === 'J1') {
    message = `📅 Follow-up demain avec ${doctorName} à ${timeLabel}`;
  } else {
    message = `⏰ Urgent : follow-up dans 1h avec ${doctorName}`;
  }

  return {
    id: `followup:${event.title}:${event.start}:${level}`,
    message,
    date: reminderDate.toISOString(),
    read: false,
    level,
  };
};

const getReminderLevelStyle = (level: ReminderLevel) => {
  if (level === 'H1') {
    return {
      background: 'rgba(239,68,68,0.10)',
      border: CONFIG.COLORS.highPriority,
      color: CONFIG.COLORS.highPriority,
      label: '[H-1]',
    };
  }

  if (level === 'J1') {
    return {
      background: 'rgba(32,170,153,0.10)',
      border: CONFIG.COLORS.followUp,
      color: CONFIG.COLORS.followUp,
      label: '[J-1]',
    };
  }

  return {
    background: 'rgba(47,116,142,0.10)',
    border: CONFIG.COLORS.accentDark,
    color: CONFIG.COLORS.accentDark,
    label: '[J-7]',
  };
};

// ─── COMPOSANT ──────────────────────────────────────────────────────────────

const IntelligentCalendar: React.FC = () => {
  const [doctor, setDoctor] = useState<DoctorProfile>(() => {
    try {
      const saved = localStorage.getItem('doctorProfile');
      if (saved) return JSON.parse(saved);
    } catch {}
    return { name: 'Visiteur', specialty: 'General Practitioner', style: 'friendly', timePressure: 'medium', sentimentScore: 0 };
  });

  const [insights, setInsights] = useState<Insights | null>(null);
  const [schedule, setSchedule] = useState<Visit[]>([]);
  const [calendarEvents, setCalendarEvents] = useState<CalendarEvent[]>([]);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [showNotifications, setShowNotifications] = useState(false);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<'calendar' | 'table' | 'history'>('calendar');
  const [eventFilterMode, setEventFilterMode] = useState<EventFilterMode>('all');
  const [bellButtonPosition, setBellButtonPosition] = useState<{ top: number; right: number } | null>(null);
  const bellButtonRef = useRef<HTMLButtonElement>(null);
  const workingHours = getWorkingHoursForDoctor(doctor);
  const displayedEvents = filterEventsByDoctor(calendarEvents, eventFilterMode);
  const unreadNotificationCount = notifications.filter((notification) => !notification.read).length;

  const loadAllData = useCallback(async () => {
    setLoading(true);
    try {
      const [insightsData, scheduleData, mongoEvents] = await Promise.all([
        fetchDoctorInsights(doctor, doctor.name),
        fetchSchedule(doctor, doctor.name, 12),
        fetchVisitsFromMongo(),
      ]);
      setInsights(insightsData);
      setSchedule(scheduleData);
      const workingHours = getWorkingHoursForDoctor(doctor);
      const scheduleEvents = scheduleData.map((v) => ({
        title: ` Follow-up — ${doctor.name}`,
        start: combineDateAndTime(v.date, v.time) || v.date,
        color: v.priority === 'HIGH' ? CONFIG.COLORS.highPriority : CONFIG.COLORS.visit,
        extendedProps: {
          week: v.week,
          time: normalizeTimeString(v.time) || v.time,
          duration: v.duration,
          priority: v.priority,
          specialty: doctor.specialty,
          style: doctor.style,
          timePressure: doctor.timePressure,
          source: 'ai',
          workingHours,
        },
      }));
      const allEvents = [...scheduleEvents, ...mongoEvents];
      setCalendarEvents(allEvents);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  }, [doctor.name, doctor.specialty, doctor.style, doctor.timePressure]);

  const scanUpcomingNotifications = useCallback(() => {
    const now = new Date();
    const reminders = calendarEvents.flatMap((event) => (
      (['J7', 'J1', 'H1'] as ReminderLevel[])
        .map((level) => buildReminderNotification(event, level, now))
        .filter((notification): notification is Notification => notification !== null)
    )).sort((a, b) => new Date(b.date).getTime() - new Date(a.date).getTime());

    if (reminders.length === 0) {
      return;
    }

    setNotifications((current) => {
      const existingById = new Map(current.map((notification) => [notification.id, notification] as const));
      let changed = false;

      for (const notification of reminders) {
        if (!existingById.has(notification.id)) {
          existingById.set(notification.id, notification);
          changed = true;
        }
      }

      if (!changed) {
        return current;
      }

      return Array.from(existingById.values()).sort((a, b) => new Date(b.date).getTime() - new Date(a.date).getTime());
    });
  }, [calendarEvents]);

  useEffect(() => {
    try { localStorage.setItem('doctorProfile', JSON.stringify(doctor)); } catch {}
    const timeout = window.setTimeout(() => {
      loadAllData();
    }, 350);

    return () => window.clearTimeout(timeout);
  }, [doctor.name, doctor.specialty, doctor.style, doctor.timePressure, loadAllData]);

  useEffect(() => {
    scanUpcomingNotifications();
    const interval = window.setInterval(scanUpcomingNotifications, NOTIFICATION_SCAN_INTERVAL_MS);

    return () => window.clearInterval(interval);
  }, [scanUpcomingNotifications]);

  useEffect(() => {
    if (showNotifications && bellButtonRef.current) {
      const rect = bellButtonRef.current.getBoundingClientRect();
      setBellButtonPosition({
        top: rect.bottom + 10,
        right: window.innerWidth - rect.right,
      });
    }
  }, [showNotifications]);

  const handleExportICS = async () => {
    const ics = await fetchICSFile(doctor.name, schedule);
    const blob = new Blob([ics], { type: 'text/calendar' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `visits_${doctor.name.replace(/\s/g, '_')}_${format(new Date(), 'yyyyMMdd')}.ics`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const updateDoctor = (key: keyof DoctorProfile, value: string) => {
    setDoctor((prev) => ({ ...prev, [key]: value }));
  };

  const markNotificationAsRead = (id: string) => {
    setNotifications((current) => current.map((notification) => (
      notification.id === id ? { ...notification, read: true } : notification
    )));
  };

  const markAllNotificationsAsRead = () => {
    setNotifications((current) => current.map((notification) => ({ ...notification, read: true })));
  };

  return (
    <>
      {/* ── INLINE STYLES (FullCalendar theme overrides + AVA palette) ─── */}
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

        .ava-cal *, .ava-cal *::before, .ava-cal *::after { box-sizing: border-box; }
        .ava-cal { font-family: 'Inter', 'Helvetica Neue', Arial, sans-serif; }

        /* FullCalendar AVA overrides */
        .ava-cal .fc {
          --fc-border-color: ${CONFIG.COLORS.border};
          --fc-today-bg-color: rgba(32,170,153,0.06);
          --fc-page-bg-color: transparent;
          --fc-neutral-bg-color: rgba(244,251,255,0.5);
          --fc-list-event-hover-bg-color: rgba(32,170,153,0.08);
          --fc-button-bg-color: ${CONFIG.COLORS.followUp};
          --fc-button-border-color: ${CONFIG.COLORS.followUp};
          --fc-button-hover-bg-color: ${CONFIG.COLORS.accentDark};
          --fc-button-hover-border-color: ${CONFIG.COLORS.accentDark};
          --fc-button-active-bg-color: ${CONFIG.COLORS.accentDark};
          --fc-button-active-border-color: ${CONFIG.COLORS.accentDark};
          --fc-event-border-color: transparent;
          font-family: 'Inter', 'Helvetica Neue', Arial, sans-serif;
          font-size: 12px;
          color: #1e293b;
        }

        .ava-cal .fc .fc-toolbar-title {
          font-family: 'Inter', 'Helvetica Neue', Arial, sans-serif;
          font-size: 20px;
          color: #1e293b;
          font-weight: 600;
        }

        .ava-cal .fc .fc-col-header-cell-cushion,
        .ava-cal .fc .fc-daygrid-day-number {
          color: #475569;
          font-weight: 500;
          text-decoration: none;
        }

        .ava-cal .fc .fc-daygrid-day.fc-day-today .fc-daygrid-day-frame {
          background: rgba(32,170,153,0.06);
        }

        .ava-cal .fc .fc-button {
          border-radius: 8px;
          font-size: 11px;
          font-weight: 600;
          letter-spacing: 0.02em;
          padding: 5px 12px;
          box-shadow: none !important;
        }

        .ava-cal .fc .fc-button-primary:not(:disabled):active,
        .ava-cal .fc .fc-button-primary:not(:disabled).fc-button-active {
          background: ${CONFIG.COLORS.accentDark};
          border-color: ${CONFIG.COLORS.accentDark};
        }

        .ava-cal .fc .fc-event {
          border-radius: 6px;
          font-size: 10px;
          font-weight: 500;
          padding: 1px 5px;
          box-shadow: 0 1px 4px rgba(0,0,0,0.08);
        }

        .ava-cal .fc .fc-daygrid-event-dot {
          border-color: ${CONFIG.COLORS.followUp};
        }

        .ava-cal .fc th {
          border-color: rgba(32,170,153,0.12);
          background: rgba(244,251,255,0.6);
        }

        .ava-cal .fc td, .ava-cal .fc th {
          border-color: rgba(32,170,153,0.10);
        }

        /* Scrollbar */
        .ava-cal ::-webkit-scrollbar { width: 5px; height: 5px; }
        .ava-cal ::-webkit-scrollbar-thumb { background: rgba(32,170,153,0.3); border-radius: 999px; }

        /* Input / select overrides */
        .ava-input {
          width: 100%;
          padding: 9px 12px;
          border-radius: 10px;
          border: 1px solid rgba(32,170,153,0.2);
          background: rgba(244,251,255,0.8);
          color: #1e293b;
          font-family: 'Inter', 'Helvetica Neue', Arial, sans-serif;
          font-size: 12px;
          outline: none;
          transition: border-color 0.2s, box-shadow 0.2s;
        }
        .ava-input:focus {
          border-color: #20AA99;
          box-shadow: 0 0 0 3px rgba(32,170,153,0.10);
        }

        @keyframes avaPulse { 0%,100%{opacity:1} 50%{opacity:0.4} }
        @keyframes avaFadeUp { from{opacity:0;transform:translateY(8px)} to{opacity:1;transform:translateY(0)} }
        .ava-fade { animation: avaFadeUp 0.3s ease forwards; }

        /* Hover row */
        .ava-tr:hover td { background: rgba(32,170,153,0.04); }
      `}</style>

      <div className="ava-cal min-h-screen" style={{ background: 'linear-gradient(135deg, #f0f9ff 0%, #f4fbf8 50%, #eff8ff 100%)', padding: '24px' }}>

        {/* ── HEADER ── */}
        <div className="ava-fade" style={{
          background: 'rgba(255,255,255,0.85)', backdropFilter: 'blur(16px)',
          borderRadius: 20, border: '1px solid rgba(32,170,153,0.12)',
          boxShadow: '0 8px 32px rgba(0,0,0,0.06)',
          padding: '18px 24px', marginBottom: 24,
          display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12,
          position: 'relative',
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div style={{ width: 42, height: 42, borderRadius: 12, background: `linear-gradient(135deg,${CONFIG.COLORS.followUp},${CONFIG.COLORS.accentDark})`, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 20 }}>🧠</div>
            <div>
              <div style={{ fontWeight: 600, fontSize: 22, color: '#1e293b', lineHeight: 1.1 }}>{CONFIG.LABELS.calendarTitle}</div>
              <div style={{ fontSize: 10, color: '#94a3b8', letterSpacing: '0.1em', textTransform: 'uppercase', marginTop: 2 }}>{CONFIG.LABELS.calendarSubtitle}</div>
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, position: 'relative' }}>
            {/* Legend */}
            {[
              { color: CONFIG.COLORS.followUp, label: CONFIG.LABELS.followUp },
              { color: CONFIG.COLORS.visit, label: CONFIG.LABELS.visitScheduled },
              { color: CONFIG.COLORS.highPriority, label: CONFIG.LABELS.highPriority },
            ].map(({ color, label }) => (
              <div key={label} style={{ display: 'flex', alignItems: 'center', gap: 5, padding: '4px 10px', borderRadius: 20, background: `${color}12`, border: `1px solid ${color}28` }}>
                <div style={{ width: 8, height: 8, borderRadius: '50%', background: color }} />
                <span style={{ fontSize: 10, fontWeight: 600, color }}>{label}</span>
              </div>
            ))}

            <div style={{ position: 'relative' }}>
              <button
                ref={bellButtonRef}
                type="button"
                onClick={() => setShowNotifications((value) => !value)}
                aria-label="Notifications de suivi"
                style={{
                  width: 38,
                  height: 38,
                  borderRadius: 12,
                  border: '1px solid rgba(32,170,153,0.14)',
                  background: showNotifications ? 'rgba(32,170,153,0.10)' : '#fff',
                  color: CONFIG.COLORS.followUp,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  boxShadow: '0 2px 10px rgba(0,0,0,0.04)',
                  cursor: 'pointer',
                  position: 'relative',
                }}
              >
                <Bell size={16} />
                {unreadNotificationCount > 0 && (
                  <span style={{ position: 'absolute', top: -5, right: -5, minWidth: 18, height: 18, padding: '0 4px', borderRadius: 999, background: CONFIG.COLORS.highPriority, color: '#fff', fontSize: 10, fontWeight: 700, display: 'flex', alignItems: 'center', justifyContent: 'center', boxShadow: '0 4px 10px rgba(239,68,68,0.35)' }}>
                    {unreadNotificationCount > 99 ? '99+' : unreadNotificationCount}
                  </span>
                )}
              </button>

              {showNotifications && createPortal(
                <>
                  {/* Overlay backdrop for click-outside behavior */}
                  <div
                    onClick={() => setShowNotifications(false)}
                    style={{
                      position: 'fixed',
                      inset: 0,
                      zIndex: 9998,
                      background: 'transparent',
                      cursor: 'pointer',
                    }}
                  />
                  {/* Notification dropdown with fixed positioning */}
                  <div style={{
                    position: 'fixed',
                    top: bellButtonPosition?.top ?? 0,
                    right: Math.max(24, bellButtonPosition?.right ?? 0),
                    width: 360,
                    maxWidth: 'calc(100vw - 48px)',
                    background: '#fff',
                    borderRadius: 18,
                    border: '1px solid rgba(32,170,153,0.12)',
                    boxShadow: '0 18px 50px rgba(0,0,0,0.12)',
                    overflow: 'hidden',
                    zIndex: 9999,
                    animation: 'avaFadeUp 0.3s ease forwards',
                  }}>
                    <div style={{ padding: '14px 16px', borderBottom: '1px solid rgba(32,170,153,0.10)', background: 'linear-gradient(180deg, rgba(244,251,255,0.95), #fff)' }}>
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10 }}>
                        <div>
                          <div style={{ fontSize: 12, fontWeight: 800, color: '#1e293b' }}>Notifications</div>
                          <div style={{ fontSize: 10, color: '#64748b', marginTop: 2 }}>{unreadNotificationCount} non lue(s)</div>
                        </div>
                        {notifications.length > 0 && (
                          <button
                            type="button"
                            onClick={markAllNotificationsAsRead}
                            style={{ border: 'none', background: 'none', color: CONFIG.COLORS.followUp, fontSize: 11, fontWeight: 700, cursor: 'pointer' }}
                          >
                            Tout marquer comme lu
                          </button>
                        )}
                      </div>
                    </div>

                    <div style={{ maxHeight: 320, overflowY: 'auto' }}>
                      {notifications.length > 0 ? (
                        notifications.map((notification) => {
                          const notificationDate = parseISO(notification.date);
                          const today = new Date();
                          today.setHours(0, 0, 0, 0);
                          const eventDay = new Date(notificationDate);
                          eventDay.setHours(0, 0, 0, 0);
                          const isUrgent = eventDay.getTime() === today.getTime();
                          const levelStyle = getReminderLevelStyle(notification.level);

                          return (
                            <div
                              key={notification.id}
                              style={{
                                padding: '12px 14px',
                                borderBottom: '1px solid rgba(32,170,153,0.08)',
                                background: notification.read ? '#fff' : isUrgent ? 'rgba(239,68,68,0.05)' : 'rgba(32,170,153,0.04)',
                                borderLeft: `3px solid ${isUrgent ? CONFIG.COLORS.highPriority : levelStyle.border}`,
                              }}
                            >
                              <div style={{ display: 'flex', gap: 10, alignItems: 'flex-start' }}>
                                <div style={{ width: 28, height: 28, borderRadius: 10, background: isUrgent ? 'rgba(239,68,68,0.12)' : levelStyle.background, display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
                                  📅
                                </div>
                                <div style={{ minWidth: 0, flex: 1 }}>
                                  <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 10 }}>
                                    <div style={{ fontSize: 12, fontWeight: notification.read ? 600 : 700, color: '#1e293b', lineHeight: 1.45 }}>
                                      {notification.message}
                                    </div>
                                    <span style={{ flexShrink: 0, padding: '2px 7px', borderRadius: 999, background: levelStyle.background, color: levelStyle.color, border: `1px solid ${levelStyle.border}40`, fontSize: 9, fontWeight: 800, letterSpacing: '0.08em' }}>
                                      {levelStyle.label}
                                    </span>
                                  </div>
                                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, marginTop: 6 }}>
                                    <div style={{ fontSize: 10, color: '#64748b' }}>{format(notificationDate, 'dd/MM/yyyy HH:mm')}</div>
                                    {!notification.read && (
                                      <button
                                        type="button"
                                        onClick={() => markNotificationAsRead(notification.id)}
                                        style={{ border: 'none', background: 'none', color: CONFIG.COLORS.followUp, fontSize: 10, fontWeight: 700, cursor: 'pointer', padding: 0 }}
                                      >
                                        Marquer comme lu
                                      </button>
                                    )}
                                  </div>
                                </div>
                              </div>
                            </div>
                          );
                        })
                      ) : (
                        <div style={{ padding: '18px 16px', textAlign: 'center', color: '#94a3b8', fontSize: 12 }}>
                          Aucune notification de suivi pour le moment.
                        </div>
                      )}
                    </div>
                  </div>
                </>,
                document.body
              )}
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 20, alignItems: 'flex-start', flexWrap: 'wrap' }}>

          {/* ── SIDEBAR ── */}
          <div className="ava-fade" style={{
            width: 280, flexShrink: 0,
            background: 'rgba(255,255,255,0.85)', backdropFilter: 'blur(16px)',
            borderRadius: 20, border: '1px solid rgba(32,170,153,0.10)',
            boxShadow: '0 4px 24px rgba(0,0,0,0.05)', overflow: 'hidden',
          }}>
            {/* Sidebar header */}
            <div style={{ padding: '16px 18px 12px', borderBottom: '1px solid rgba(32,170,153,0.10)', background: 'rgba(244,251,255,0.8)' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                <div style={{ fontSize: 10, fontWeight: 800, letterSpacing: '0.12em', textTransform: 'uppercase', color: CONFIG.COLORS.followUp }}>{CONFIG.LABELS.config}</div>
                <div style={{ fontSize: 10, fontWeight: 700, color: loading ? CONFIG.COLORS.objection : CONFIG.COLORS.followUp }}>
                  {loading ? CONFIG.LABELS.autoRefreshLoading : `● ${CONFIG.LABELS.autoRefresh}`}
                </div>
              </div>
            </div>

            <div style={{ padding: '16px 18px', display: 'flex', flexDirection: 'column', gap: 14 }}>
              {/* Name */}
              <div>
                <label style={{ fontSize: 10, fontWeight: 600, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.08em', display: 'block', marginBottom: 5 }}>{CONFIG.LABELS.doctorName}</label>
                <input className="ava-input" type="text" value={doctor.name} onChange={e => updateDoctor('name', e.target.value)} placeholder="Dr. Martinez" />
              </div>

              {/* Specialty */}
              <div>
                <label style={{ fontSize: 10, fontWeight: 600, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.08em', display: 'block', marginBottom: 5 }}>{CONFIG.LABELS.specialty}</label>
                <select className="ava-input" value={doctor.specialty} onChange={e => updateDoctor('specialty', e.target.value)}>
                  <option>Cardiologist</option>
                  <option>Dermatologist</option>
                  <option>General Practitioner</option>
                  <option>Pediatrician</option>
                  <option>Gynecologist</option>
                </select>
              </div>

              {/* Style */}
              <div>
                <label style={{ fontSize: 10, fontWeight: 600, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.08em', display: 'block', marginBottom: 5 }}>{CONFIG.LABELS.commercialStyle}</label>
                <select className="ava-input" value={doctor.style} onChange={e => updateDoctor('style', e.target.value)}>
                  <option value="friendly">{CONFIG.LABELS.friendlyStyle}</option>
                  <option value="formal">{CONFIG.LABELS.formalStyle}</option>
                  <option value="direct">{CONFIG.LABELS.directStyle}</option>
                </select>
              </div>

              {/* Time pressure */}
              <div>
                <label style={{ fontSize: 10, fontWeight: 600, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.08em', display: 'block', marginBottom: 5 }}>{CONFIG.LABELS.timePressure}</label>
                <select className="ava-input" value={doctor.timePressure} onChange={e => updateDoctor('timePressure', e.target.value)}>
                  <option value="low">{CONFIG.LABELS.lowTimePressure}</option>
                  <option value="medium">{CONFIG.LABELS.mediumTimePressure}</option>
                  <option value="high">{CONFIG.LABELS.highTimePressure}</option>
                </select>
              </div>

              <div style={{ padding: '10px 12px', borderRadius: 12, background: 'rgba(32,170,153,0.06)', border: '1px solid rgba(32,170,153,0.12)', color: '#475569', fontSize: 11, lineHeight: 1.5 }}>
                {CONFIG.LABELS.configHint}
              </div>

              <div>
                <div style={{ fontSize: 10, fontWeight: 800, letterSpacing: '0.08em', textTransform: 'uppercase', color: '#64748b', marginBottom: 6 }}>Filtres d'événements</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {[
                    { mode: 'all', label: CONFIG.LABELS.allEvents },
                    { mode: 'ai', label: CONFIG.LABELS.onlyAiEvents },
                    { mode: 'mongo', label: CONFIG.LABELS.onlyRealVisits },
                  ].map(({ mode, label }) => {
                    const isActive = eventFilterMode === mode;
                    return (
                      <button
                        key={mode}
                        type="button"
                        onClick={() => setEventFilterMode(mode as EventFilterMode)}
                        style={{
                          padding: '8px 10px',
                          borderRadius: 10,
                          border: `1px solid ${isActive ? CONFIG.COLORS.followUp : 'rgba(32,170,153,0.14)'}`,
                          background: isActive ? `${CONFIG.COLORS.followUp}12` : '#fff',
                          color: isActive ? CONFIG.COLORS.followUp : '#475569',
                          fontSize: 11,
                          fontWeight: 700,
                          cursor: 'pointer',
                          textAlign: 'left',
                        }}
                      >
                        {label}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Export buttons */}
              <div style={{ marginTop: 12, padding: '12px 14px', borderRadius: 12, background: 'rgba(32,170,153,0.05)', border: '1px solid rgba(32,170,153,0.10)', display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div style={{ fontSize: 10, fontWeight: 800, letterSpacing: '0.08em', textTransform: 'uppercase', color: '#64748b' }}>Exporter</div>
                <button
                  onClick={handleExportICS}
                  style={{
                    padding: '8px 10px',
                    borderRadius: 10,
                    border: '1px solid rgba(32,170,153,0.25)',
                    background: 'rgba(32,170,153,0.08)',
                    color: '#20AA99',
                    fontSize: 11,
                    fontWeight: 600,
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 6,
                    transition: 'background 0.2s',
                    textAlign: 'left',
                  }}
                >
                  ⬇️ Exporter en .ics
                </button>
                <button
                  onClick={() => {
                    const dataStr = JSON.stringify(schedule, null, 2);
                    const blob = new Blob([dataStr], { type: 'application/json' });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = `schedule_${doctor.name}_${format(new Date(), 'yyyyMMdd')}.json`;
                    a.click();
                    URL.revokeObjectURL(url);
                  }}
                  style={{
                    padding: '8px 10px',
                    borderRadius: 10,
                    border: '1px solid rgba(47,116,142,0.25)',
                    background: 'rgba(47,116,142,0.08)',
                    color: '#2F748E',
                    fontSize: 11,
                    fontWeight: 600,
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 6,
                    textAlign: 'left',
                  }}
                >
                  📋 Exporter JSON
                </button>
              </div>
            </div>

            {/* Style tips */}
            {insights?.style_tips && insights.style_tips.length > 0 && (
              <div style={{ padding: '0 18px 16px' }}>
                <div style={{ fontSize: 10, fontWeight: 800, letterSpacing: '0.1em', textTransform: 'uppercase', color: '#64748b', marginBottom: 8 }}>{CONFIG.LABELS.aiAdvice}</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 5 }}>
                  {insights.style_tips.map((tip, i) => (
                    <div key={i} style={{ padding: '7px 10px', borderRadius: 10, background: 'rgba(32,170,153,0.06)', border: '1px solid rgba(32,170,153,0.12)', fontSize: 10, color: '#475569', lineHeight: 1.5 }}>
                      {tip}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* ── MAIN CONTENT ── */}
          <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 20 }}>

            {/* ── KPI CARDS ── */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16 }}>
              {[
                {
                  label: CONFIG.LABELS.daysBetweenVisits,
                  value: insights?.frequency_days != null ? String(insights.frequency_days) : '—',
                  sub: CONFIG.LABELS.optimalFrequency,
                  icon: '📅',
                  color: CONFIG.COLORS.followUp,
                },
                {
                  label: CONFIG.LABELS.aiConfidence,
                  value: insights?.confidence != null ? `${Math.round(insights.confidence * 100)}%` : '—',
                  sub: CONFIG.LABELS.precisionLevel,
                  icon: '🎯',
                  color: CONFIG.COLORS.accentDark,
                },
                {
                  label: CONFIG.LABELS.bestTimeSlot,
                  value: insights?.best_time ?? '—',
                  sub: insights?.optimal_duration ?? '',
                  icon: '⏰',
                  color: CONFIG.COLORS.followUp,
                },
              ].map(({ label, value, sub, icon, color }) => (
                <div key={label} style={{ background: 'rgba(255,255,255,0.85)', backdropFilter: 'blur(12px)', borderRadius: 16, border: '1px solid rgba(32,170,153,0.10)', boxShadow: '0 4px 20px rgba(0,0,0,0.04)', padding: '18px 20px' }}>
                  <div style={{ fontSize: 18, marginBottom: 6 }}>{icon}</div>
                  <div style={{ fontWeight: 700, fontSize: 28, color, lineHeight: 1, marginBottom: 4 }}>{value}</div>
                  <div style={{ fontSize: 11, fontWeight: 600, color: '#1e293b', marginBottom: 2 }}>{label}</div>
                  {sub && <div style={{ fontSize: 10, color: '#94a3b8' }}>{sub}</div>}
                </div>
              ))}
            </div>

        
            {/* ── TABS + CONTENT ── */}
            <div style={{ background: 'rgba(255,255,255,0.85)', backdropFilter: 'blur(12px)', borderRadius: 20, border: '1px solid rgba(32,170,153,0.10)', boxShadow: '0 4px 24px rgba(0,0,0,0.05)', overflow: 'hidden' }}>
              {/* Tab bar */}
              <div style={{ display: 'flex', borderBottom: '1px solid rgba(32,170,153,0.10)', background: 'rgba(244,251,255,0.6)' }}>
                {[
                  { id: 'calendar', label: CONFIG.LABELS.calendarTabLabel },
                  { id: 'table',    label: CONFIG.LABELS.tableTabLabel },
                  { id: 'history',  label: CONFIG.LABELS.historyTabLabel },
                ].map(tab => (
                  <button
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id as 'calendar' | 'table' | 'history')}
                    style={{
                      padding: '12px 20px', border: 'none', background: 'none', cursor: 'pointer',
                      fontSize: 12, fontWeight: activeTab === tab.id ? 700 : 500,
                      color: activeTab === tab.id ? CONFIG.COLORS.followUp : '#64748b',
                      borderBottom: activeTab === tab.id ? `2px solid ${CONFIG.COLORS.followUp}` : '2px solid transparent',

                      transition: 'color 0.2s, border-color 0.2s',
                    }}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>

              <div style={{ padding: 20 }}>

                {/* CALENDAR VIEW */}
                {activeTab === 'calendar' && (
                  <div style={{ height: 560 }}>
                    <FullCalendar
                      plugins={[dayGridPlugin, timeGridPlugin, interactionPlugin]}
                      initialView="dayGridMonth"
                      headerToolbar={{
                        left: 'prev,next today',
                        center: 'title',
                        right: 'dayGridMonth,timeGridWeek,timeGridDay',
                      }}
                      events={displayedEvents}
                      height="100%"
                      locale={fr}
                      eventTextColor="#fff"
                      buttonText={{ today: "Aujourd'hui", month: 'Mois', week: 'Semaine', day: 'Jour' }}
                      eventClassNames="ava-event"
                      eventColor={CONFIG.COLORS.visit}
                      businessHours={{
                        daysOfWeek: workingHours.days,
                        startTime: workingHours.start,
                        endTime: workingHours.end,
                      }}
                      slotMinTime={`${workingHours.start}:00`}
                      slotMaxTime={`${workingHours.end}:00`}
                      eventConstraint={{
                        start: workingHours.start,
                        end: workingHours.end,
                        dow: workingHours.days
                      }}
                    />
                  </div>
                )}

                {/* TABLE VIEW */}
                {activeTab === 'table' && (
                  <div style={{ overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
                      <thead>
                        <tr style={{ borderBottom: '1px solid rgba(32,170,153,0.12)' }}>
                          {['Sem.', 'Date', 'Jour', 'Horaire', 'Durée', 'Priorité'].map(h => (
                            <th key={h} style={{ padding: '10px 12px', textAlign: 'left', fontSize: 10, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase', color: '#64748b' }}>{h}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {schedule.map((v, i) => (
                          <tr key={i} className="ava-tr" style={{ borderBottom: '1px solid rgba(32,170,153,0.06)', transition: 'background 0.15s' }}>
                            <td style={{ padding: '10px 12px', fontWeight: 700, color: CONFIG.COLORS.accentDark, fontFamily: 'monospace' }}>S{String(v.week).padStart(2,'0')}</td>
                            <td style={{ padding: '10px 12px', color: '#1e293b', fontWeight: 500 }}>{v.date}</td>
                            <td style={{ padding: '10px 12px', color: '#475569' }}>{v.day_name}</td>
                            <td style={{ padding: '10px 12px', color: CONFIG.COLORS.followUp, fontWeight: 600 }}>{normalizeTimeString(v.time) ?? v.time.split(' ')[0]}</td>
                            <td style={{ padding: '10px 12px', color: '#475569' }}>{v.duration}</td>
                            <td style={{ padding: '10px 12px' }}>
                              <span style={{
                                padding: '3px 8px', borderRadius: 20, fontSize: 10, fontWeight: 700,
                                background: v.priority === 'HIGH' ? `${CONFIG.COLORS.highPriority}18` : `${CONFIG.COLORS.followUp}18`,
                                color: v.priority === 'HIGH' ? CONFIG.COLORS.highPriority : CONFIG.COLORS.followUp,
                                border: `1px solid ${v.priority === 'HIGH' ? `${CONFIG.COLORS.highPriority}40` : `${CONFIG.COLORS.followUp}40`}`,
                              }}>
                                {v.priority === 'HIGH' ? '🔴 Haute' : '🟢 Normale'}
                              </span>
                            </td>
                          </tr>
                        ))}
                        {schedule.length === 0 && (
                          <tr><td colSpan={6} style={{ padding: 24, textAlign: 'center', color: '#94a3b8', fontSize: 12 }}>Aucune donnée — rechargez le planning</td></tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                )}

                {/* HISTORY VIEW */}
                {activeTab === 'history' && (
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 }}>
                      <span style={{ fontSize: 10, fontWeight: 700, letterSpacing: '0.1em', textTransform: 'uppercase', color: '#64748b' }}>
                        {calendarEvents.filter(e => (e.extendedProps as Record<string, unknown> | undefined)?.source === 'mongo').length} {CONFIG.LABELS.visitRecorded}
                      </span>
                      <button
                        onClick={loadAllData}
                        style={{ padding: '6px 14px', borderRadius: 8, border: '1px solid rgba(32,170,153,0.2)', background: 'rgba(32,170,153,0.06)', color: '#20AA99', fontSize: 11, fontWeight: 600, cursor: 'pointer' }}
                      >
                        🔄 Actualiser
                      </button>
                    </div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                      {calendarEvents
                        .filter(e => (e.extendedProps as Record<string, unknown> | undefined)?.source === 'mongo')
                        .map((ev, idx) => {
                          let dateStr = '—';
                          try { dateStr = format(parseISO(ev.start), 'dd/MM/yyyy HH:mm'); } catch {}
                          return (
                            <div key={idx} style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '12px 14px', borderRadius: 12, background: 'rgba(255,255,255,0.7)', border: '1px solid rgba(32,170,153,0.10)', borderLeft: `3px solid ${CONFIG.COLORS.visit}` }}>
                              <div style={{ width: 32, height: 32, borderRadius: 10, background: 'rgba(47,116,142,0.1)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 16 }}>🏥</div>
                              <div>
                                <div style={{ fontSize: 12, fontWeight: 600, color: '#1e293b' }}>{ev.title}</div>
                                <div style={{ fontSize: 10, color: '#94a3b8', marginTop: 2 }}>{dateStr}</div>
                              </div>
                            </div>
                          );
                        })}
                      {calendarEvents.filter(e => (e.extendedProps as Record<string, unknown> | undefined)?.source === 'mongo').length === 0 && (
                        <div style={{ padding: 24, textAlign: 'center', color: '#94a3b8', fontSize: 12 }}>
                          {CONFIG.LABELS.noVisits}
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {loading && (
              <div style={{ textAlign: 'center', padding: '12px', borderRadius: 12, background: 'rgba(32,170,153,0.06)', border: '1px solid rgba(32,170,153,0.12)', color: '#20AA99', fontSize: 12, fontWeight: 600 }}>
                <span style={{ display: 'inline-block', animation: 'avaPulse 1s infinite' }}>⏳</span> Chargement du planning intelligent…
              </div>
            )}
          </div>
        </div>

        {/* ── FOOTER ── */}
        <div style={{ textAlign: 'center', fontSize: 10, color: '#94a3b8', borderTop: '1px solid rgba(32,170,153,0.08)', paddingTop: 16, marginTop: 24 }}>
          🧠 Calendrier Intelligent BO2 · AVA Medical Delegate · © ALIA
        </div>
      </div>
    </>
  );
};

export default IntelligentCalendar;