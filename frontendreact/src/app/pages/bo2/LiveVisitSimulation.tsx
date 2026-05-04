import { useState, useEffect, useRef } from 'react';
import type { FormEvent, ReactNode } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import {
  Mic, MicOff, MessageSquare, ShieldCheck, Zap,
  ChevronRight, User, Bot, RotateCcw, Volume2, VolumeX,
  Clock, Globe, Activity, Star, TrendingUp, AlertCircle,
  CheckCircle, ChevronDown, ChevronUp, Download, X, Menu
} from 'lucide-react';
import avaDoctorImage from '../../../assets/avaDoctor.png';
import { requestAvatarTalk } from '../../services/avatarService';
// ─── CONSTANTS ──────────────────────────────────────────────────────────────

type Stage = { key: string; label: string; short: string };

const STAGES: Stage[] = [
  { key: 'introduction', label: 'Introduction', short: 'Intro' },
  { key: 'sondage', label: 'Sondage', short: 'Sondage' },
  { key: 'synthese', label: 'Synthèse', short: 'Synthèse' },
  { key: 'argumentation', label: 'Argumentation', short: 'Argument.' },
  { key: 'objections', label: 'Objections', short: 'Objections' },
  { key: 'conclusion', label: 'Conclusion', short: 'Conclusion' },
  { key: 'engagement', label: 'Engagement', short: 'Engage.' },
];

const LANG_OPTIONS = [
  { code: 'FR', flag: '🇫🇷', label: 'Français' },
  { code: 'EN', flag: '🇬🇧', label: 'English' },
  { code: 'AR', flag: '🇸🇦', label: 'العربية' },
];

const OBJECTION_LABELS = {
  price: { label: 'Prix', color: '#f59e0b' },
  doubt: { label: 'Doute', color: '#8b5cf6' },
  tolerance: { label: 'Tolérance', color: '#ef4444' },
  habit: { label: 'Habitudes', color: '#3b82f6' },
  time: { label: 'Temps', color: '#10b981' },
  efficacy: { label: 'Preuves', color: '#6366f1' },
  safety: { label: 'Sécurité', color: '#ec4899' },
} as const;

type ObjectionKey = keyof typeof OBJECTION_LABELS;
type ObjectionInfo = { label: string; color: string };

function isObjectionKey(k: string): k is ObjectionKey {
  return k in OBJECTION_LABELS;
}

function getObjectionInfo(o: string): ObjectionInfo {
  return isObjectionKey(o) ? OBJECTION_LABELS[o] : { label: o, color: '#94a3b8' };
}

const KPI_DATA = [
  { label: 'Précision Scient.', value: 92, color: '#20AA99', textColor: 'text-teal-600' },
  { label: 'Gestion Objections (A-C-R-V)', value: 75, color: '#ef4444' },
  { label: 'Adaptation Médecin (SONCAS)', value: 80, color: '#6366f1' },
];

const AI_SUGGESTIONS = [
  "Mentionnez le profil de sécurité rénale des données de Phase 3 pour répondre à sa préoccupation.",
  "Référencez l'étude de suivi sur 24 mois avec plus de 5 000 patients.",
  "Soulignez le taux de sécurité de 98,5% spécifiquement chez les patients de plus de 75 ans.",
];

// Use the Node backend proxy only. It already forwards to the Python bridge.
const API_BASE = import.meta.env.VITE_BO2_API_BASE || 'http://127.0.0.1:5000/api/bo2-simulation';

// Grid columns helper based on sidebar collapse state and screen size
function getGridColumns(sidebarCollapsed: boolean): string {
  if (typeof window !== 'undefined' && window.innerWidth < 1280) {
    return '1fr'; // mobile: vertical stack
  }
  return sidebarCollapsed ? '0fr 1.5fr 0.9fr' : 'minmax(280px, 320px) 1.5fr 0.9fr';
}

// ElevenLabs voice IDs per language
const ELEVENLABS_VOICE_IDS: Record<string, string> = {
  FR: 'EXAVITQu4vr4xnSDxMaL', // Sarah — French-capable voice
  EN: 'EXAVITQu4vr4xnSDxMaL', // Sarah
  AR: 'EXAVITQu4vr4xnSDxMaL', // fallback — swap for Arabic voice ID if available
};

const ENABLE_ELEVENLABS = import.meta.env.VITE_ENABLE_ELEVENLABS === 'true';

async function apiPost<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body ?? {}),
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data?.error || data?.detail || 'API error');
  }

  return data as T;
}

// ─── STT — Groq Whisper ──────────────────────────────────────────────────────
// Mirrors Streamlit: stt_groq() → fallback gTTS/SR
async function transcribeWithGroq(
  audioBlob: Blob,
  apiKey: string
): Promise<{ text: string; language: string; method: string }> {
  if (!apiKey) throw new Error('No API key');
  const formData = new FormData();
  formData.append('file', audioBlob, 'audio.webm');
  formData.append('model', 'whisper-large-v3-turbo');
  formData.append('response_format', 'verbose_json');

  const res = await fetch('https://api.groq.com/openai/v1/audio/transcriptions', {
    method: 'POST',
    headers: { Authorization: `Bearer ${apiKey}` },
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err?.error?.message || `Groq STT error ${res.status}`);
  }
  const data = await res.json();
  const rawLang = (data.language || 'fr').toLowerCase();
  const langCode = rawLang.startsWith('ar') ? 'AR' : rawLang.startsWith('en') ? 'EN' : 'FR';
  return { text: data.text?.trim() || '', language: langCode, method: '🚀 Groq Whisper' };
}

// ─── TTS — ElevenLabs + gTTS fallback via backend ────────────────────────────
// Mirrors Streamlit: try ElevenLabs → on error/quota, use gTTS via backend
async function synthesizeElevenLabs(
  text: string,
  lang: string,
  apiKey: string
): Promise<ArrayBuffer> {
  if (!apiKey) throw new Error('No ElevenLabs API key provided');
  const voiceId = ELEVENLABS_VOICE_IDS[lang] || ELEVENLABS_VOICE_IDS['FR'];
  try {
    const res = await fetch(`https://api.elevenlabs.io/v1/text-to-speech/${voiceId}`, {
      method: 'POST',
      headers: {
        'xi-api-key': apiKey,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        text,
        model_id: 'eleven_multilingual_v2',
        voice_settings: { stability: 0.5, similarity_boost: 0.75 },
      }),
    });
    if (!res.ok) {
      const errData = await res.text().catch(() => '');
      console.error(`ElevenLabs ${res.status}:`, errData);
      throw new Error(`ElevenLabs error ${res.status}: ${errData.substring(0, 100)}`);
    }
    return res.arrayBuffer();
  } catch (e) {
    throw e;
  }
}

// gTTS fallback: call the backend bridge which reuses the Python gTTS logic
async function synthesizeGTTS(text: string, lang: string): Promise<ArrayBuffer | null> {
  try {
    const res = await fetch(`${API_BASE}/tts`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, language: lang }),
    });
    if (!res.ok) {
      console.warn(`gTTS error ${res.status}`);
      return null;
    }
    const data = await res.json();
    // Backend returns { audio_b64: "..." }
    if (data.audio_b64) {
      const binaryStr = atob(data.audio_b64);
      const bytes = new Uint8Array(binaryStr.length);
      for (let i = 0; i < binaryStr.length; i++) {
        bytes[i] = binaryStr.charCodeAt(i);
      }
      return bytes.buffer;
    }
    return null;
  } catch (e) {
    console.warn('gTTS fetch error:', e);
    return null;
  }
}

async function speak(
  text: string,
  lang: string,
  elevenLabsKey: string,
  isMuted: boolean,
  audioCtxRef: React.MutableRefObject<AudioContext | null>
) {
  if (isMuted || !text) return;

  let buffer: ArrayBuffer | null = null;
  let usedMethod = '';

  // 1. Try ElevenLabs
  if (ENABLE_ELEVENLABS && elevenLabsKey) {
    try {
      buffer = await synthesizeElevenLabs(text, lang, elevenLabsKey);
      usedMethod = 'ElevenLabs';
    } catch (e) {
      const message = e instanceof Error ? e.message : String(e);
      if (!message.includes('missing_permissions')) {
        console.warn('ElevenLabs TTS failed, falling back to gTTS:', e);
      }
    }
  }

  // 2. Fallback: gTTS via backend (mirrors Streamlit tts_gen)
  if (!buffer) {
    buffer = await synthesizeGTTS(text, lang);
    usedMethod = 'gTTS';
  }

  if (!buffer) return;

  try {
    if (!audioCtxRef.current) {
      audioCtxRef.current = new AudioContext();
    }
    const ctx = audioCtxRef.current;
    if (ctx.state === 'suspended') await ctx.resume();
    const decoded = await ctx.decodeAudioData(buffer);
    const source = ctx.createBufferSource();
    source.buffer = decoded;
    source.connect(ctx.destination);
    source.start();
    console.log(`TTS played via ${usedMethod}`);
  } catch (e) {
    console.error('Audio playback error:', e);
  }
}

// ─── SUB-COMPONENTS ─────────────────────────────────────────────────────────

type KPIRingProps = { value: number; color: string; size?: number; stroke?: number };
function KPIRing({ value, color, size = 48, stroke = 4 }: KPIRingProps) {
  const r = (size - stroke * 2) / 2;
  const circ = 2 * Math.PI * r;
  const off = circ - (value / 100) * circ;
  return (
    <div style={{ position: 'relative', width: size, height: size, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
      <svg width={size} height={size} style={{ transform: 'rotate(-90deg)', position: 'absolute' }}>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#e2e8f0" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeDasharray={circ} strokeDashoffset={off} strokeLinecap="round" style={{ transition: 'stroke-dashoffset 1.2s ease' }} />
      </svg>
      <span style={{ fontSize: 11, fontWeight: 700, color: '#1e293b', zIndex: 1 }}>{value}%</span>
    </div>
  );
}

function TypingDots() {
  return (
    <div style={{ display: 'flex', gap: 4, alignItems: 'center', padding: '10px 14px' }}>
      {[0, 1, 2].map(i => (
        <div key={i} style={{ width: 7, height: 7, borderRadius: '50%', background: '#20AA99', opacity: 0.5, animation: 'tdot 1.2s infinite', animationDelay: `${i * 0.2}s` }} />
      ))}
    </div>
  );
}

type StagesPillProps = { stages: Stage[]; currentStage: string; completedStages: Set<string> };
function StagesPill({ stages, currentStage, completedStages }: StagesPillProps) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 0, flexWrap: 'nowrap' }}>
      {stages.map((s, i) => {
        const done = completedStages.has(s.key) && s.key !== currentStage;
        const active = s.key === currentStage;
        return (
          <div key={s.key} style={{ display: 'flex', alignItems: 'center' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 5, padding: '3px 9px', borderRadius: 20, whiteSpace: 'nowrap', background: active ? '#20AA99' : done ? 'rgba(32,170,153,0.1)' : 'transparent', border: active ? 'none' : done ? '1px solid rgba(32,170,153,0.3)' : '1px solid transparent' }}>
              <div style={{ width: 5, height: 5, borderRadius: '50%', background: active ? '#fff' : done ? '#20AA99' : '#94a3b8' }} />
              <span style={{ fontSize: 10, fontWeight: 600, letterSpacing: '0.03em', color: active ? '#fff' : done ? '#20AA99' : '#94a3b8' }}>{s.short}</span>
              {done && <CheckCircle size={9} color="#20AA99" />}
            </div>
            {i < stages.length - 1 && <div style={{ width: 12, height: 1, background: '#e2e8f0', flexShrink: 0 }} />}
          </div>
        );
      })}
    </div>
  );
}

type SidebarPanelProps = { children: ReactNode; title: string; defaultOpen?: boolean };
function SidebarPanel({ children, title, defaultOpen = true }: SidebarPanelProps) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div style={{ borderBottom: '1px solid rgba(32,170,153,0.10)' }}>
      <button
        onClick={() => setOpen(o => !o)}
        style={{ width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '12px 16px', background: 'none', border: 'none' }}
      >
        <span style={{ fontSize: 10, fontWeight: 800, letterSpacing: '0.12em', textTransform: 'uppercase', color: '#64748b' }}>{title}</span>
        {open ? <ChevronUp size={14} color="#64748b" /> : <ChevronDown size={14} color="#64748b" />}
      </button>
      {open && <div style={{ padding: '0 16px 16px' }}>{children}</div>}
    </div>
  );
}

// ─── MAIN COMPONENT ──────────────────────────────────────────────────────────

export default function LiveVisitSimulation() {
  type Sender = 'doctor' | 'rep';
  type Message = { id: number; sender: Sender; text: string; stage: string; ts: string };
  type ProductInfo = { name: string; benefices: string };

  type BridgeAssistantMessage = { role: 'assistant'; content: string; stage?: string };
  type BridgeProfile = {
    language?: string | null;
    specialty?: string | null;
    need?: string | null;
    time_pressure?: string | null;
    style?: string | null;
    sentiment_score?: number | null;
    patient_segment?: string | null;
  };

  // Helper: ensure visits are not scheduled on Sundays (day 0)
  function getNextValidVisitDate(date: Date): Date {
    const d = new Date(date);
    if (d.getDay() === 0) {
      // If Sunday, move to Monday
      d.setDate(d.getDate() + 1);
    }
    return d;
  }

  // Helper: add days to a date while skipping Sundays
  function addDaysSkippingSunday(startDate: Date, daysToAdd: number): Date {
    const date = new Date(startDate);
    date.setDate(date.getDate() + daysToAdd);

    // Si dimanche → passer à lundi
    if (date.getDay() === 0) {
      date.setDate(date.getDate() + 1);
    }

    return date;
  }

  // Compute real duration (minutes) from message timestamps
  function computeRealDuration(messages: { ts: string }[]) {
    if (!messages || messages.length < 2) return 0;
    const parse = (t: string) => {
      const [h, m] = t.split(':').map(Number);
      return h * 60 + m;
    };
    const start = parse(messages[0].ts);
    const end = parse(messages[messages.length - 1].ts);
    return Math.max(0, end - start);
  }

  // Compute start/end time range from messages
  function computeTimeRange(messages: { ts: string }[]) {
    if (!messages.length) return { start: null as string | null, end: null as string | null };
    return { start: messages[0].ts, end: messages[messages.length - 1].ts };
  }

  // Download CRM as JSON and also export a compact CRM PDF summary
  const downloadCrmData = async () => {
    try {
      const crm = {
        sessionId,
        doctorName,
        currentStage,
        score,
        engagementObtained,
        visitFinished,
        objections,
        profile: {
          specialty, need, timePressure, style, patientSegment,
        },
        productInfo,
        sentimentScore,
        messages,
        generatedAt: new Date().toISOString(),
      };

      // Download JSON
      const blob = new Blob([JSON.stringify(crm, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `AVA_CRM_${sessionId || 'session'}.json`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);

      // Also create a compact PDF summary
      try {
        const jsPDFModule = await import('jspdf');
        const jsPDF = jsPDFModule?.jsPDF || jsPDFModule?.default || jsPDFModule;
        const html2canvas = (await import('html2canvas')).default;

        const wrap = document.createElement('div');
        wrap.style.width = '760px';
        wrap.style.padding = '20px';
        wrap.style.boxSizing = 'border-box';
        wrap.style.background = '#ffffff';
        wrap.style.fontFamily = "Inter, 'Helvetica Neue', Arial, sans-serif";
        wrap.style.color = '#0f172a';
        wrap.style.border = '1px solid #eef2ff';
        wrap.style.borderRadius = '8px';

        wrap.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
            <div>
              <div style="font-weight:800;font-size:18px">CRM · AVA</div>
              <div style="font-size:12px;color:#6b7280">${new Date().toLocaleString()}</div>
            </div>
            <div style="text-align:right;font-size:12px;color:#6b7280">Médecin: ${doctorName}</div>
          </div>
          <div style="margin-top:8px;font-size:13px">
            <div><strong>Session:</strong> ${sessionId || '—'}</div>
            <div><strong>Étape:</strong> ${currentStage}</div>
            <div><strong>Score:</strong> ${score.toFixed?.(1) ?? score}</div>
            <div><strong>Engagement obtenu:</strong> ${engagementObtained ? 'Oui' : 'Non'}</div>
            <div style="margin-top:8px"><strong>Profil:</strong></div>
            <div style="margin-left:10px;font-size:12px;color:#374151">Spécialité: ${specialty || '—'}</div>
            <div style="margin-left:10px;font-size:12px;color:#374151">Besoin: ${need || '—'}</div>
            <div style="margin-left:10px;font-size:12px;color:#374151">Segment patient: ${patientSegment || '—'}</div>
            <div style="margin-top:8px"><strong>Objections:</strong></div>
            <div style="margin-left:10px;font-size:12px;color:#374151">${objections && objections.length ? objections.join(', ') : '—'}</div>
          </div>
        `;

        document.body.appendChild(wrap);
        const canvas = await html2canvas(wrap, { scale: 2 });
        const imgData = canvas.toDataURL('image/png');
        const pdf = new jsPDF({ orientation: 'portrait', unit: 'mm', format: 'a4' });
        const pdfWidth = pdf.internal.pageSize.getWidth();
        const pdfHeight = (canvas.height * pdfWidth) / canvas.width;
        pdf.addImage(imgData, 'PNG', 0, 0, pdfWidth, pdfHeight);
        pdf.save(`AVA_CRM_${sessionId || 'session'}.pdf`);
        document.body.removeChild(wrap);
      } catch (e) {
        console.warn('CRM PDF generation failed:', e);
      }
    } catch (err) {
      console.error('CRM download error:', err);
      alert('Erreur lors du téléchargement CRM. Voir la console.');
    }
  };
  type BridgeProductInfo = { product_name?: string | null; key_benefits?: string | null };
  type BridgeState = {
    stage: string; score: number; engagement_obtained: boolean; visit_finished: boolean;
    objections: string[]; profile: BridgeProfile; product_info?: BridgeProductInfo | null; crm_data?: unknown;
  };
  type CreateSessionResponse = { session_id: string; assistant_message: BridgeAssistantMessage; state: BridgeState };
  type ChatResponse = { assistant_message: BridgeAssistantMessage; state: BridgeState; savedVisit?: unknown };

  const normalizeStage = (stage: string): string => (stage === 'engagement_validated' ? 'engagement' : stage);
  const nowTs = () => new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
  const assistantToMessage = (m: BridgeAssistantMessage): Message => ({
    id: Date.now() + Math.floor(Math.random() * 1000),
    sender: 'doctor', text: m.content,
    stage: normalizeStage(m.stage || 'introduction'), ts: nowTs(),
  });

  // ── State ──────────────────────────────────────────────────────────────────
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputText, setInputText] = useState<string>('');
  const [isRecording, setIsRecording] = useState<boolean>(false);
  const [isMuted, setIsMuted] = useState<boolean>(false);
  const [isTyping, setIsTyping] = useState<boolean>(false);
  const [currentStage, setCurrentStage] = useState<string>('introduction');
  const [completedStages, setCompletedStages] = useState<Set<string>>(new Set());
  const [language, setLanguage] = useState<string>('FR');
  const [sessionTime, setSessionTime] = useState<number>(0);
  const [visitDuration, setVisitDuration] = useState<number>(90 * 60); // seconds, default 90 minutes
  const [visitStartTime, setVisitStartTime] = useState<string | null>(null); // HH:MM
  const [visitEndTime, setVisitEndTime] = useState<string | null>(null); // HH:MM
  const [sessionStartDate, setSessionStartDate] = useState<Date | null>(null); // ✅ Real session date
  const [nextVisit, setNextVisit] = useState<string | null>(null);
  const [visitDate, setVisitDate] = useState<string>(() => getNextValidVisitDate(new Date()).toLocaleDateString('fr-FR'));
  const [score, setScore] = useState<number>(0);
  const [engagementObtained, setEngagement] = useState<boolean>(false);
  const [visitFinished, setVisitFinished] = useState<boolean>(false);
  const [objections, setObjections] = useState<string[]>([]);
  const [specialty, setSpecialty] = useState<string>('');
  const [sentimentScore, setSentiment] = useState<number>(0.3);
  const [need, setNeed] = useState<string>('');
  const [timePressure, setTimePressure] = useState<string>('');
  const [style, setStyle] = useState<string>('');
  const [patientSegment, setPatientSegment] = useState<string>('');
  const [productInfo, setProductInfo] = useState<ProductInfo | null>(null);
  const [doctorName] = useState<string>('Dr. Martinez');
  const [suggestionIdx, setSuggestionIdx] = useState<number>(0);
  const [showLangMenu, setShowLangMenu] = useState<boolean>(false);
  const [showEndConfirm, setShowEndConfirm] = useState<boolean>(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(false);
  const [waveHeights, setWaveHeights] = useState<number[]>(Array.from({ length: 20 }, () => 10));
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [didSourceUrl, setDidSourceUrl] = useState<string>('');
  const [avatarVideoUrl, setAvatarVideoUrl] = useState<string | null>(null);
  const [avatarLoading, setAvatarLoading] = useState<boolean>(false);
  const [avatarStatus, setAvatarStatus] = useState<string>('Avatar prêt');

  // ── NEW: API Keys + STT/TTS state ─────────────────────────────────────────
  const [groqApiKey, setGroqApiKey] = useState<string>('');
  const [elevenLabsKey, setElevenLabsKey] = useState<string>('');
  const [showApiPanel, setShowApiPanel] = useState<boolean>(false);
  const [sttStatus, setSttStatus] = useState<string>('');       // e.g. "🚀 Groq Whisper"
  const [ttsStatus, setTtsStatus] = useState<string>('');       // e.g. "ElevenLabs" | "gTTS"
  const [isTranscribing, setIsTranscribing] = useState<boolean>(false);

  // ── Refs ───────────────────────────────────────────────────────────────────
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const avatarVideoRef = useRef<HTMLVideoElement | null>(null);
  const sidebarRef = useRef<HTMLDivElement | null>(null);
  const touchStartX = useRef<number | null>(null); // pour le swipe

  // ── Swipe handlers for sidebar ────────────────────────────────────────────
  const handleTouchStart = (e: React.TouchEvent<HTMLDivElement>) => {
    touchStartX.current = e.touches[0].clientX;
  };

  const handleTouchMove = () => {
    // Optional: add live feedback during swipe
  };

  const handleTouchEnd = (e: React.TouchEvent<HTMLDivElement>) => {
    if (touchStartX.current === null) return;
    const touchEndX = e.changedTouches[0].clientX;
    const diff = touchStartX.current - touchEndX; // positive = swipe left
    if (diff > 40) {
      // Swipe left: collapse sidebar
      setSidebarCollapsed(true);
    } else if (diff < -40 && sidebarCollapsed) {
      // Swipe right: expand sidebar (only if already collapsed)
      setSidebarCollapsed(false);
    }
    touchStartX.current = null;
  };

  // ── Timers + animations ────────────────────────────────────────────────────
  useEffect(() => {
    if (visitFinished) return;
    const t = setInterval(() => setSessionTime(s => s + 1), 1000);
    return () => clearInterval(t);
  }, [visitFinished]);

  useEffect(() => {
    if (!isRecording) return;
    const t = setInterval(() => {
      setWaveHeights(Array.from({ length: 20 }, () => 8 + Math.random() * 38));
    }, 120);
    return () => clearInterval(t);
  }, [isRecording]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isTyping]);

  // Auto-update visit duration and time range from actual messages
  useEffect(() => {
    if (!messages.length || !sessionStartDate) return;

    const range = computeTimeRange(messages);

    // ✅ Date FIXE (pas recalculée à chaque fois)
    const validDate = getNextValidVisitDate(sessionStartDate);

    setVisitDate(validDate.toLocaleDateString('fr-FR'));

    setVisitStartTime(range.start);
    setVisitEndTime(range.end);

    // durée réelle (chrono)
    setVisitDuration(sessionTime);
  }, [messages, sessionTime, sessionStartDate]);

  useEffect(() => {
    if (!avatarVideoUrl) return;
    const video = avatarVideoRef.current;
    if (!video) return;
    video.load();
    video.play().catch(() => undefined);
  }, [avatarVideoUrl]);

  useEffect(() => {
    const t = setInterval(() => setSuggestionIdx(i => (i + 1) % AI_SUGGESTIONS.length), 8000);
    return () => clearInterval(t);
  }, []);

  // ── Apply server state ─────────────────────────────────────────────────────
  const applyServerState = (s: BridgeState) => {
    setScore(Number.isFinite(Number(s.score)) ? Number(s.score) : 0);
    setEngagement(!!s.engagement_obtained);
    setVisitFinished(!!s.visit_finished);
    setCurrentStage(normalizeStage(s.stage));
    setObjections(Array.isArray(s.objections) ? s.objections : []);
    const serverLang = (s.profile?.language || '').toUpperCase();
    if (serverLang && LANG_OPTIONS.some(l => l.code === serverLang)) setLanguage(serverLang);
    const serverSpecialty = s.profile?.specialty;
    if (typeof serverSpecialty === 'string' && serverSpecialty.trim()) setSpecialty(serverSpecialty);
    const serverNeed = s.profile?.need;
    if (typeof serverNeed === 'string' && serverNeed.trim()) setNeed(serverNeed);
    const serverStyle = s.profile?.style;
    if (typeof serverStyle === 'string' && serverStyle.trim()) setStyle(serverStyle);
    const serverTimePressure = s.profile?.time_pressure;
    if (typeof serverTimePressure === 'string' && serverTimePressure.trim()) setTimePressure(serverTimePressure);
    const serverSentiment = s.profile?.sentiment_score;
    if (typeof serverSentiment === 'number') setSentiment(serverSentiment);
    const serverSegment = s.profile?.patient_segment;
    if (typeof serverSegment === 'string' && serverSegment.trim()) setPatientSegment(serverSegment);
    const pname = s.product_info?.product_name;
    const benefits = s.product_info?.key_benefits;
    if ((pname && pname.trim()) || (benefits && benefits.trim())) {
      setProductInfo({ name: pname || 'Produit', benefices: benefits || '' });
    }
    setCompletedStages(prev => {
      const next = new Set(prev);
      next.add(normalizeStage(s.stage));
      return next;
    });
  };

  const triggerAvatarTalk = async (text: string) => {
    const cleaned = text.trim();
    if (!cleaned) return;

    setAvatarLoading(true);
    setAvatarStatus("Génération avatar...");

    try {
      const res = await fetch("http://127.0.0.1:5000/avatar/talk", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ text: cleaned })
      });

      const data = await res.json();

      console.log("🎥 VIDEO RESPONSE =", data);

      if (data.video_url) {
        // 🎥 Use backend proxy to bypass CORS
        const s3Url = data.video_url;
        const proxyUrl = `http://127.0.0.1:5000/avatar/video-proxy?url=${encodeURIComponent(s3Url)}`;

        setAvatarVideoUrl(proxyUrl);

        setTimeout(() => {
          avatarVideoRef.current?.load();
          avatarVideoRef.current?.play().catch(e => console.warn("Play failed:", e));
        }, 100);

        setAvatarStatus("Avatar prêt");
      } else {
        setAvatarStatus("Pas de vidéo");
      }

    } catch (e) {
      console.error(e);
      setAvatarStatus("Erreur avatar");
    } finally {
      setAvatarLoading(false);
    }
  };

  // ── Load API Keys from .env.local on component mount ─────────────────────
  useEffect(() => {
    const groqKey = import.meta.env.VITE_GROQ_API_KEY_BO2;
    const elevenLabsKey = import.meta.env.VITE_ELEVENLABS_API_KEY_BO2;
    const didSource = import.meta.env.VITE_DID_SOURCE_URL;
    if (groqKey) {
      setGroqApiKey(groqKey);
      console.log('✅ Groq Whisper API key loaded');
    } else {
      console.warn('⚠️ VITE_GROQ_API_KEY_BO2 not found in .env.local');
    }
    if (elevenLabsKey) {
      setElevenLabsKey(elevenLabsKey);
      console.log('✅ ElevenLabs API key loaded');
    } else {
      console.warn('⚠️ VITE_ELEVENLABS_API_KEY_BO2 not found in .env.local');
    }
    if (didSource) {
      setDidSourceUrl(didSource);
      console.log('✅ D-ID source URL loaded');
    } else {
      console.warn('⚠️ VITE_DID_SOURCE_URL not found in .env.local, using public fallback source');
    }
  }, []);

  // ── Init session ───────────────────────────────────────────────────────────
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        setApiError(null);
        console.log('🚀 Creating session with doctorName:', doctorName, 'language:', language);
        const data = await apiPost<CreateSessionResponse>('/session/new', { doctorName, language });
        console.log('✅ Session created:', data);
        if (cancelled) return;
        const sid = data?.session_id;
        if (!sid) {
          throw new Error('Backend returned empty session_id');
        }
        console.log('📋 Session ID:', sid);
        setSessionId(sid);
        applyServerState(data.state);
        // Start with empty conversation - first message added on first user input
        setMessages([]);
      } catch (e) {
        if (cancelled) return;
        const msg = e instanceof Error ? e.message : String(e);
        console.error('❌ Session init error:', msg);
        setApiError(msg);
      }
    })();
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ── Recording logic (Web MediaRecorder → Groq Whisper) ────────────────────
  // Mirrors Streamlit: st.audio_input → transcribe() → process_input()
  const startRecording = async () => {
    if (!groqApiKey) {
      setApiError('❌ Clé Groq Whisper non configurée. Cliquez sur 🔑 API pour l\'ajouter.');
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream, { mimeType: 'audio/webm' });
      audioChunksRef.current = [];
      mr.ondataavailable = e => { if (e.data.size > 0) audioChunksRef.current.push(e.data); };
      mr.onstop = async () => {
        stream.getTracks().forEach(t => t.stop());
        const blob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
        if (blob.size < 2000) {
          setSttStatus('⚠️ Enregistrement trop court');
          return;
        }
        setIsTranscribing(true);
        setSttStatus('Transcription…');
        try {
          const { text, language: detLang, method } = await transcribeWithGroq(blob, groqApiKey);
          setSttStatus(method);
          if (text) {
            setInputText(text);
            // Auto-send after transcription (mirrors Streamlit auto-send on audio)
            await sendMessage(text, detLang);
          } else {
            setSttStatus('⚠️ Audio non reconnu');
          }
        } catch (e) {
          setSttStatus(`❌ ${e instanceof Error ? e.message : 'STT error'}`);
        } finally {
          setIsTranscribing(false);
        }
      };
      mediaRecorderRef.current = mr;
      mr.start();
      setIsRecording(true);
    } catch (e) {
      setApiError('Microphone inaccessible : ' + (e instanceof Error ? e.message : String(e)));
    }
  };

  const stopRecording = () => {
    mediaRecorderRef.current?.stop();
    setIsRecording(false);
    setWaveHeights(Array.from({ length: 20 }, () => 10));
  };

  const toggleRecording = () => {
    if (isRecording) stopRecording();
    else startRecording();
  };

  // ── Core send ─────────────────────────────────────────────────────────────
  const sendMessage = async (outgoing: string, detectedLang?: string) => {
    if (!outgoing.trim() || isTyping || visitFinished || !sessionId) return;
    const ts = nowTs();
    const newMsg: Message = { id: Date.now(), sender: 'rep', text: outgoing, stage: currentStage, ts };
    setMessages(m => {
      const updated = [...m, newMsg];
      // ✅ Initialize session date on first message
      if (updated.length === 1 && !sessionStartDate) {
        setSessionStartDate(new Date());
      }
      return updated;
    });
    setInputText('');
    setIsTyping(true);
    try {
      setApiError(null);
      console.log('💬 Sending message with sessionId:', sessionId);
      const data = await apiPost<ChatResponse>('/chat', { sessionId, message: outgoing, doctorName, language: detectedLang || language });
      console.log('✅ Chat response:', data);
      const assistantMsg = assistantToMessage(data.assistant_message);
      setMessages(m => [...m, assistantMsg]);
      // parsing removed; we'll compute real duration and times from messages in an effect
      applyServerState(data.state);
      setSentiment(prev => Math.min(1, prev + 0.02));
      void triggerAvatarTalk(assistantMsg.text);
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      console.error('❌ Chat error:', msg);
      setApiError(msg);
    } finally {
      setIsTyping(false);
    }
  };

  const handleSend = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!inputText.trim() || isTyping || visitFinished) return;
    if (!sessionId) { setApiError('Session non prête (backend)'); return; }
    await sendMessage(inputText.trim());
  };

  const handleEndSession = async () => {
    setShowEndConfirm(false);
    if (visitFinished || isTyping || !sessionId) return;
    const closing = language === 'EN'
      ? "Okay, I'll try it with a few patients."
      : language === 'AR' ? 'حسنًا، سأجربه مع بعض المرضى.'
        : "D'accord, je vais le tester sur quelques patients.";
    const ts = nowTs();
    setMessages(m => [...m, { id: Date.now(), sender: 'rep', text: closing, stage: currentStage, ts }]);
    setIsTyping(true);
    try {
      setApiError(null);
      const data = await apiPost<ChatResponse>('/chat', { sessionId, message: closing, doctorName, language });
      const assistantMsg = assistantToMessage(data.assistant_message);
      setMessages(m => [...m, assistantMsg]);
      applyServerState(data.state);
      void triggerAvatarTalk(assistantMsg.text);
    } catch (e) {
      setApiError(e instanceof Error ? e.message : String(e));
    } finally {
      setIsTyping(false);
    }
  };

  // Generate a modern, polished PDF of the conversation
  const downloadConversationPDF = async () => {
    if (!messages || messages.length === 0) return;
    try {
      const jsPDFModule = await import('jspdf');
      const jsPDF = jsPDFModule?.jsPDF || jsPDFModule?.default || jsPDFModule;
      const html2canvas = (await import('html2canvas')).default;

      // Build a printable container off-DOM with modern styles
      const wrap = document.createElement('div');
      wrap.style.width = '900px';
      wrap.style.padding = '0';
      wrap.style.boxSizing = 'border-box';
      wrap.style.background = '#f8fafc';
      wrap.style.fontFamily = "Inter, 'Helvetica Neue', Arial, sans-serif";
      wrap.style.color = '#0f172a';
      wrap.style.borderRadius = '12px';
      wrap.style.overflow = 'hidden';

      // Inner card
      const card = document.createElement('div');
      card.style.margin = '28px auto';
      card.style.width = 'calc(100% - 56px)';
      card.style.background = '#ffffff';
      card.style.borderRadius = '10px';
      card.style.boxShadow = '0 8px 30px rgba(15,23,42,0.06)';
      card.style.overflow = 'hidden';

      // Top bar with gradient and logo
      const topBar = document.createElement('div');
      topBar.style.display = 'flex';
      topBar.style.justifyContent = 'space-between';
      topBar.style.alignItems = 'center';
      topBar.style.padding = '18px 22px';
      topBar.style.background = 'linear-gradient(90deg,#0ea5a4,#3b82f6)';
      topBar.style.color = '#fff';

      const left = document.createElement('div');
      left.style.display = 'flex';
      left.style.alignItems = 'center';
      left.style.gap = '12px';

      const logo = document.createElement('img');
      logo.src = avaDoctorImage;
      logo.style.width = '48px';
      logo.style.height = '48px';
      logo.style.borderRadius = '8px';
      logo.style.objectFit = 'cover';
      logo.alt = 'AVA';

      const titleWrap = document.createElement('div');
      titleWrap.innerHTML = `<div style="font-size:18px;font-weight:800;line-height:1">Conversation AVA</div><div style="font-size:12px;opacity:0.92">Visite médicale · ${new Date().toLocaleString()}</div>`;

      left.appendChild(logo);
      left.appendChild(titleWrap);

      const right = document.createElement('div');
      right.style.textAlign = 'right';
      right.innerHTML = `<div style="font-size:13px;font-weight:700">Dr. ${doctorName}</div><div style="font-size:12px;opacity:0.9">Session: ${sessionId || '—'}</div>`;

      topBar.appendChild(left);
      topBar.appendChild(right);

      // Content area
      const content = document.createElement('div');
      content.style.padding = '22px';
      content.style.display = 'flex';
      content.style.flexDirection = 'column';
      content.style.gap = '14px';

      // Add a short summary row
      const summary = document.createElement('div');
      summary.style.display = 'flex';
      summary.style.gap = '12px';
      summary.style.alignItems = 'center';

      const badge = (text: string, bg: string) => {
        const b = document.createElement('div');
        b.style.padding = '6px 10px';
        b.style.borderRadius = '999px';
        b.style.background = bg;
        b.style.color = '#012';
        b.style.fontSize = '12px';
        b.style.fontWeight = '700';
        b.innerText = text;
        return b;
      };

      summary.appendChild(badge(`Score ${Math.round((score/10)*100)}%`, '#ecfeff'));
      summary.appendChild(badge(engagementObtained ? 'Engagement obtenu' : 'Pas d’engagement', '#fff7ed'));
      summary.appendChild(badge(`Objections: ${objections.length}`, '#eef2ff'));
      content.appendChild(summary);

      // Conversation list
      const conv = document.createElement('div');
      conv.style.display = 'flex';
      conv.style.flexDirection = 'column';
      conv.style.gap = '12px';

      messages.forEach(m => {
        const row = document.createElement('div');
        row.style.display = 'flex';
        row.style.gap = '12px';
        row.style.alignItems = 'flex-start';

        const avatar = document.createElement('div');
        avatar.style.width = '40px';
        avatar.style.height = '40px';
        avatar.style.borderRadius = '10px';
        avatar.style.display = 'flex';
        avatar.style.alignItems = 'center';
        avatar.style.justifyContent = 'center';
        avatar.style.fontWeight = '800';
        avatar.style.color = '#fff';
        avatar.style.flexShrink = '0';
        if (m.sender === 'rep') {
          avatar.style.background = '#10b981';
          avatar.innerText = (doctorName || 'Dr').split(' ')[0].slice(0,2).toUpperCase();
        } else {
          avatar.style.background = '#3b82f6';
          avatar.innerText = 'AVA';
        }

        const bubble = document.createElement('div');
        bubble.style.padding = '12px 14px';
        bubble.style.borderRadius = '12px';
        bubble.style.maxWidth = '760px';
        bubble.style.fontSize = '13px';
        bubble.style.lineHeight = '1.5';
        bubble.style.boxShadow = '0 6px 20px rgba(2,6,23,0.06)';
        bubble.style.background = m.sender === 'rep' ? '#ecfdf5' : '#eff6ff';
        bubble.style.border = '1px solid rgba(15,23,42,0.04)';
        bubble.style.color = '#0f172a';
        bubble.innerText = m.text;

        const meta = document.createElement('div');
        meta.style.fontSize = '11px';
        meta.style.color = '#6b7280';
        meta.style.marginTop = '6px';
        meta.innerText = `${m.sender === 'rep' ? doctorName : 'AVA'} · ${m.ts}`;

        const col = document.createElement('div');
        col.style.display = 'flex';
        col.style.flexDirection = 'column';
        col.appendChild(bubble);
        col.appendChild(meta);

        row.appendChild(avatar);
        row.appendChild(col);
        conv.appendChild(row);
      });

      content.appendChild(conv);
      card.appendChild(topBar);
      card.appendChild(content);
      wrap.appendChild(card);
      document.body.appendChild(wrap);

      // Render to canvas and export PDF (fit width)
      const canvas = await html2canvas(wrap, { scale: 2 });
      const imgData = canvas.toDataURL('image/png');
      const pdf = new jsPDF({ orientation: 'portrait', unit: 'mm', format: 'a4' });
      const pdfWidth = pdf.internal.pageSize.getWidth();
      const pdfHeight = (canvas.height * pdfWidth) / canvas.width;
      pdf.addImage(imgData, 'PNG', 0, 0, pdfWidth, pdfHeight);
      const filename = `AVA_Conversation_${new Date().toISOString().replace(/[:.]/g, '-')}.pdf`;
      pdf.save(filename);

      // Cleanup
      document.body.removeChild(wrap);
    } catch (err) {
      console.error('PDF generation error:', err);
      alert('Erreur lors de la génération du PDF. Voir la console.');
    }
  };

  // ── Derived values ─────────────────────────────────────────────────────────
  const formatTime = (s: number) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
  const sentimentLabel = sentimentScore > 0.2 ? '😊 Positif' : sentimentScore < -0.2 ? '😟 Négatif' : '😐 Neutre';
  const sentimentColor = sentimentScore > 0.2 ? '#10b981' : sentimentScore < -0.2 ? '#ef4444' : '#f59e0b';
  const sentimentPct = Math.round((sentimentScore + 1) / 2 * 100);
  const langObj = LANG_OPTIONS.find(l => l.code === language) || LANG_OPTIONS[0];
  const scoreLevel = score >= 8 ? 'Expert' : score >= 6 ? 'Avancé' : score >= 4 ? 'Intermédiaire' : 'Débutant';

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <>
      <style>{`
        .live-visit-simulation, .live-visit-simulation *, .live-visit-simulation *::before, .live-visit-simulation *::after { box-sizing: border-box; }
        .live-visit-simulation ::-webkit-scrollbar { width: 6px; }
        .live-visit-simulation ::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 999px; }
        .live-visit-simulation .scrollbar-light::-webkit-scrollbar-thumb { background: #cbd5e1; }
        .live-visit-simulation button { cursor: pointer; }
        @keyframes tdot     { 0%,60%,100%{transform:translateY(0);opacity:.4} 30%{transform:translateY(-5px);opacity:1} }
        @keyframes livePulse{ 0%,100%{opacity:1} 50%{opacity:0.35} }
        @keyframes scanline { 0%{top:-20%} 100%{top:110%} }
        @keyframes fadeUp   { from{opacity:0;transform:translateY(10px)} to{opacity:1;transform:translateY(0)} }
        @keyframes glowRing { 0%,100%{box-shadow:0 0 0 0 rgba(32,170,153,0)} 50%{box-shadow:0 0 0 8px rgba(32,170,153,0.15)} }
        @keyframes recPulse { 0%,100%{box-shadow:0 0 0 0 rgba(239,68,68,0.4)} 50%{box-shadow:0 0 0 12px rgba(239,68,68,0)} }
        .msg-enter { animation: fadeUp 0.25s ease forwards; }
        .hover-row:hover { background: rgba(32,170,153,0.06) !important; }
      `}</style>

      <div className="live-visit-simulation h-full flex flex-col gap-6">

        {/* ── TOPBAR KPI ── */}
        <div className="relative z-50 flex-shrink-0">
          <motion.div
            initial={{ y: -50, opacity: 0 }} animate={{ y: 0, opacity: 1 }}
            transition={{ type: 'spring', stiffness: 300, damping: 30 }}
            style={{ background: 'rgba(255,255,255,0.8)', backdropFilter: 'blur(12px)', border: '1px solid rgba(32,170,153,0.1)', borderRadius: 20, boxShadow: '0 8px 32px rgba(0,0,0,0.06)', padding: '14px 18px', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}
          >
            {/* Logo */}
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexShrink: 0 }}>
              <div style={{ width: 34, height: 34, borderRadius: 10, background: 'linear-gradient(135deg,#20AA99,#2F748E)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 18 }}>💊</div>
              <div>
                <div style={{ fontSize: 16, color: '#1e293b', lineHeight: 1, fontWeight: 700 }}>AVA</div>
                <div style={{ fontSize: 8, color: '#94a3b8', letterSpacing: '0.1em', textTransform: 'uppercase' }}>Visite Médicale</div>
              </div>
            </div>

            <div style={{ width: 1, height: 32, background: '#e2e8f0' }} />

            {/* KPI Rings */}
            <div style={{ display: 'flex', alignItems: 'center', gap: 24, padding: '0 8px' }}>
              {KPI_DATA.map(k => (
                <div key={k.label} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4 }}>
                  <span style={{ fontSize: 9, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.08em', fontWeight: 600, whiteSpace: 'nowrap' }}>{k.label}</span>
                  <KPIRing value={k.value} color={k.color} />
                </div>
              ))}
            </div>

            <div style={{ width: 1, height: 32, background: '#e2e8f0' }} />

            {/* Compliance */}
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 3 }}>
              <span style={{ fontSize: 9, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.08em', fontWeight: 600 }}>Compliance</span>
              <div style={{ display: 'flex', alignItems: 'center', gap: 5, background: '#dcfce7', padding: '2px 8px', borderRadius: 20 }}>
                <ShieldCheck size={14} color="#10b981" />
                <span style={{ fontSize: 11, fontWeight: 700, color: '#10b981' }}>Safe</span>
              </div>
            </div>

            <div style={{ width: 1, height: 32, background: '#e2e8f0' }} />

            {/* Timer */}
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 3 }}>
              <span style={{ fontSize: 9, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.08em', fontWeight: 600 }}>Durée</span>
              <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                <Clock size={13} color="#20AA99" />
                <span style={{ fontSize: 13, fontWeight: 700, color: '#1e293b' }}>{formatTime(sessionTime)}</span>
              </div>
            </div>

            <div style={{ width: 1, height: 32, background: '#e2e8f0' }} />

            {/* Stage */}
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontSize: 9, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.08em', fontWeight: 600, marginBottom: 4 }}>Étape</div>
              <div style={{ overflowX: 'auto' }}>
                <StagesPill stages={STAGES} currentStage={currentStage} completedStages={completedStages} />
              </div>
            </div>

            {/* Lang selector */}
            <div style={{ position: 'relative' }}>
              <button onClick={() => setShowLangMenu(v => !v)} style={{ display: 'flex', alignItems: 'center', gap: 5, padding: '5px 10px', borderRadius: 8, border: '1px solid #e2e8f0', background: '#f8fafc', color: '#374151', fontSize: 11, fontWeight: 600 }}>
                <Globe size={12} color="#64748b" />
                <span>{langObj.flag}</span>
                <span>{langObj.code}</span>
              </button>
              <AnimatePresence>
                {showLangMenu && (
                  <motion.div initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} style={{ position: 'absolute', top: '110%', right: 0, background: '#fff', border: '1px solid #e2e8f0', borderRadius: 10, boxShadow: '0 8px 24px rgba(0,0,0,0.1)', overflow: 'hidden', zIndex: 100, minWidth: 130 }}>
                    {LANG_OPTIONS.map(l => (
                      <button key={l.code} onClick={() => { setLanguage(l.code); setShowLangMenu(false); }} style={{ width: '100%', display: 'flex', alignItems: 'center', gap: 8, padding: '9px 14px', border: 'none', background: language === l.code ? '#f0fdf9' : '#fff', color: language === l.code ? '#20AA99' : '#374151', fontSize: 12, fontWeight: language === l.code ? 600 : 400, textAlign: 'left' }}>
                        <span>{l.flag}</span> {l.label}
                        {language === l.code && <CheckCircle size={12} color="#20AA99" style={{ marginLeft: 'auto' }} />}
                      </button>
                    ))}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>


            {/* End session */}
            <button onClick={() => setShowEndConfirm(true)} style={{ padding: '7px 16px', background: '#fef2f2', border: '1px solid #fecaca', borderRadius: 10, color: '#dc2626', fontSize: 12, fontWeight: 600, flexShrink: 0 }}>Terminer</button>
          </motion.div>

          {/* ── API Keys floating panel ── */}
          <AnimatePresence>
            {showApiPanel && (
              <motion.div
                initial={{ opacity: 0, y: -8, scale: 0.97 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -8, scale: 0.97 }}
                style={{ position: 'absolute', top: '110%', right: 0, background: '#fff', border: '1px solid #e2e8f0', borderRadius: 16, boxShadow: '0 16px 48px rgba(0,0,0,0.12)', padding: 20, zIndex: 200, width: 360 }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 }}>
                  <div style={{ fontSize: 13, fontWeight: 700, color: '#1e293b' }}>⚙️ Configuration Audio</div>
                  <button onClick={() => setShowApiPanel(false)} style={{ border: 'none', background: 'none', color: '#94a3b8' }}><X size={16} /></button>
                </div>

                {/* Groq Whisper */}
                <div style={{ marginBottom: 14 }}>
                  <div style={{ fontSize: 11, fontWeight: 600, color: '#374151', marginBottom: 5, display: 'flex', alignItems: 'center', gap: 5 }}>
                    🚀 Groq Whisper (STT)
                    <span style={{ fontSize: 9, color: '#94a3b8', fontWeight: 400 }}>— transcription vocale</span>
                  </div>
                  <input
                    type="password"
                    value={groqApiKey}
                    onChange={e => setGroqApiKey(e.target.value)}
                    placeholder="gsk_xxxxxxxxxxxxxxxxxxxx"
                    style={{ width: '100%', padding: '9px 12px', borderRadius: 8, border: '1px solid #e2e8f0', background: '#f8fafc', color: '#1e293b', fontSize: 12, outline: 'none', fontFamily: 'monospace' }}
                  />
                  <div style={{ fontSize: 10, color: '#94a3b8', marginTop: 4 }}>
                    Requis pour la transcription vocale via <strong>Groq Whisper v3 Turbo</strong>.
                    Sans clé, le micro reste désactivé.
                  </div>
                </div>

                {/* ElevenLabs */}
                <div style={{ marginBottom: 14 }}>
                  <div style={{ fontSize: 11, fontWeight: 600, color: '#374151', marginBottom: 5, display: 'flex', alignItems: 'center', gap: 5 }}>
                    🔊 ElevenLabs (TTS)
                    <span style={{ fontSize: 9, color: '#94a3b8', fontWeight: 400 }}>— voix synthétique</span>
                  </div>
                  <input
                    type="password"
                    value={elevenLabsKey}
                    onChange={e => setElevenLabsKey(e.target.value)}
                    placeholder="sk_xxxxxxxxxxxxxxxxxxxx"
                    style={{ width: '100%', padding: '9px 12px', borderRadius: 8, border: '1px solid #e2e8f0', background: '#f8fafc', color: '#1e293b', fontSize: 12, outline: 'none', fontFamily: 'monospace' }}
                  />
                  <div style={{ fontSize: 10, color: '#94a3b8', marginTop: 4 }}>
                    Si le quota ElevenLabs est épuisé ou la clé absente, <strong>gTTS</strong> prend le relais automatiquement (via backend Flask).
                  </div>
                </div>

                {/* Status */}
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                  <div style={{ padding: '8px 10px', borderRadius: 8, background: groqApiKey ? '#f0fdf9' : '#fef9c3', border: `1px solid ${groqApiKey ? '#bbf7d0' : '#fde68a'}`, fontSize: 10, textAlign: 'center' }}>
                    <div style={{ fontWeight: 700, color: groqApiKey ? '#10b981' : '#92400e' }}>
                      {groqApiKey ? '✅ Groq Whisper actif' : '⚠️ STT désactivé'}
                    </div>
                    <div style={{ color: '#94a3b8', marginTop: 2 }}>whisper-large-v3-turbo</div>
                  </div>
                  <div style={{ padding: '8px 10px', borderRadius: 8, background: elevenLabsKey ? '#f0fdf9' : '#eff6ff', border: `1px solid ${elevenLabsKey ? '#bbf7d0' : '#dbeafe'}`, fontSize: 10, textAlign: 'center' }}>
                    <div style={{ fontWeight: 700, color: elevenLabsKey ? '#10b981' : '#2563eb' }}>
                      {elevenLabsKey ? '✅ ElevenLabs actif' : '🔵 gTTS (fallback)'}
                    </div>
                    <div style={{ color: '#94a3b8', marginTop: 2 }}>eleven_multilingual_v2</div>
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* ── MAIN GRID ── */}
        <div style={{ display: 'grid', gridTemplateColumns: getGridColumns(sidebarCollapsed), gap: '24px', flex: 1, minHeight: 0, transition: 'grid-template-columns 0.3s ease-in-out' }}>

          {/* LEFT SIDEBAR */}
          <motion.div
            ref={sidebarRef}
            initial={false}
            animate={{
              width: sidebarCollapsed ? 0 : 'auto',
              opacity: sidebarCollapsed ? 0 : 1,
              transition: { duration: 0.3, ease: 'easeInOut' }
            }}
            style={{ overflow: 'hidden', whiteSpace: 'nowrap' }}
            className="bg-white/80 backdrop-blur-xl rounded-2xl flex flex-col border border-[#20AA99]/10 shadow-lg min-h-0"
            onTouchStart={handleTouchStart}
            onTouchMove={handleTouchMove}
            onTouchEnd={handleTouchEnd}
          >
            {!sidebarCollapsed && (
              <>
                <div className="p-5 border-b border-[#20AA99]/10">
                  <div className="flex items-center gap-3 mb-4 justify-between">
                    <div className="flex items-center gap-3 flex-1">
                      <div className="w-10 h-10 rounded-full bg-gradient-to-br from-[#20AA99] to-[#2F748E] flex items-center justify-center text-white font-bold">
                        {doctorName.split(' ').map(w => w[0]).slice(0, 2).join('')}
                      </div>
                      <div>
                        <div className="text-sm font-semibold text-[#2F748E]">{doctorName}</div>
                        <div className="text-xs text-[#20AA99]">Médecin · {specialty}</div>
                      </div>
                    </div>
                    <button
                      onClick={() => setSidebarCollapsed(true)}
                      title="Replier la sidebar"
                      style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '6px', borderRadius: 8, border: 'none', background: '#f0fdf9', color: '#20AA99', cursor: 'pointer' }}
                    >
                      <Menu size={14} />
                    </button>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <div className="flex items-center gap-2 px-3 py-1 rounded-full bg-[#20AA99]/10 border border-[#20AA99]/20">
                      <div className="w-1.5 h-1.5 rounded-full bg-[#20AA99]" style={{ animation: 'livePulse 1.5s infinite' }} />
                      <span className="text-[10px] font-bold tracking-wider text-[#20AA99]">EN COURS</span>
                    </div>
                    <div className="px-3 py-1 rounded-full bg-[#F4FBFF] border border-[#20AA99]/10 text-[10px] font-semibold text-[#2F748E]">
                      {STAGES.find(s => s.key === currentStage)?.label}
                    </div>
                    <div className="px-3 py-1 rounded-full bg-white border border-[#20AA99]/10 text-[10px] text-[#2F748E]/70">
                      {langObj.flag} {langObj.code}
                    </div>
                  </div>
                </div>

                <div className="flex-1 overflow-y-auto">
                  <SidebarPanel title="Progression" defaultOpen>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                      {STAGES.map((s, i) => {
                        const done = completedStages.has(s.key) && s.key !== currentStage;
                        const active = s.key === currentStage;
                        return (
                          <div key={s.key}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: 7, padding: '7px 8px', borderRadius: 10, background: active ? '#F4FBFF' : 'transparent', border: active ? '1px solid rgba(32,170,153,0.12)' : '1px solid transparent' }}>
                              <div style={{ width: 7, height: 7, borderRadius: '50%', background: done ? '#20AA99' : active ? '#2F748E' : '#cbd5e1', flexShrink: 0, boxShadow: active ? '0 0 0 3px rgba(32,170,153,0.10)' : 'none' }} />
                              <span style={{ fontSize: 12, fontWeight: 500, color: done ? '#20AA99' : active ? '#2F748E' : '#64748b', flex: 1 }}>{s.label}</span>
                              {done && <CheckCircle size={10} color="#20AA99" />}
                            </div>
                            {i < STAGES.length - 1 && <div style={{ width: 1, height: 6, background: 'rgba(32,170,153,0.12)', marginLeft: 17 }} />}
                          </div>
                        );
                      })}
                    </div>
                  </SidebarPanel>

                  <SidebarPanel title="Profil Médecin" defaultOpen={false}>
                    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 5 }}>
                      {[
                        ['Spécialité', specialty || '—', '#20AA99'],
                        ['Style', style || 'En détection', '#2F748E'],
                        ['Besoin', need || 'En détection', '#20AA99'],
                        ['Segment', patientSegment || 'À définir', '#2F748E'],
                      ].map(([l, v, c]) => (
                        <div key={l} style={{ background: 'rgba(255,255,255,0.7)', border: '1px solid rgba(32,170,153,0.10)', borderRadius: 10, padding: '8px 10px' }}>
                          <div style={{ fontSize: 8, color: '#475569', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 2 }}>{l}</div>
                          <div style={{ fontSize: 10, fontWeight: 600, color: c }}>{v}</div>
                        </div>
                      ))}
                    </div>
                    <div style={{ marginTop: 8 }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 10, color: '#475569', marginBottom: 4 }}>
                        <span>Sentiment</span>
                        <span style={{ color: sentimentColor }}>{sentimentLabel}</span>
                      </div>
                      <div style={{ height: 6, background: '#e2e8f0', borderRadius: 999, overflow: 'hidden' }}>
                        <div style={{ height: '100%', width: `${sentimentPct}%`, background: `linear-gradient(90deg, #ef4444, #f59e0b, #10b981)`, borderRadius: 2, transition: 'width 1s ease' }} />
                      </div>
                    </div>
                  </SidebarPanel>

                  <SidebarPanel title="Score Session" defaultOpen={false}>
                    <div style={{ background: 'rgba(255,255,255,0.7)', border: '1px solid rgba(32,170,153,0.10)', borderRadius: 14, padding: 14, textAlign: 'center' }}>
                      <div style={{ fontSize: 38, lineHeight: 1, fontWeight: 800, background: 'linear-gradient(135deg,#20AA99,#2F748E)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text' }}>{score.toFixed(1)}</div>
                      <div style={{ fontSize: 11, color: '#64748b', marginTop: 4 }}>/ 10 · {scoreLevel}</div>
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 4, marginTop: 8 }}>
                        {[
                          [completedStages.size + '/7', 'Étapes'],
                          [objections.length, 'Objections'],
                          [engagementObtained ? '✅' : '—', 'Accord'],
                        ].map(([v, l]) => (
                          <div key={l} style={{ background: '#F4FBFF', border: '1px solid rgba(32,170,153,0.10)', borderRadius: 10, padding: '8px 6px' }}>
                            <div style={{ fontSize: 14, fontWeight: 700, color: '#2F748E' }}>{v}</div>
                            <div style={{ fontSize: 9, color: '#64748b', marginTop: 2 }}>{l}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                    {objections.length > 0 && (
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, marginTop: 7 }}>
                        {objections.map(o => {
                          const info = getObjectionInfo(o);
                          return <span key={o} style={{ padding: '2px 7px', borderRadius: 20, fontSize: 9, fontWeight: 600, background: `${info.color}18`, color: info.color, border: `1px solid ${info.color}35` }}>{info.label}</span>;
                        })}
                      </div>
                    )}
                  </SidebarPanel>

                  {productInfo && (
                    <SidebarPanel title="Produit Identifié" defaultOpen={false}>
                      <div style={{ background: 'linear-gradient(135deg,rgba(32,170,153,0.08),rgba(47,116,142,0.05))', border: '1px solid rgba(32,170,153,0.2)', borderRadius: 14, padding: 12 }}>
                        <div style={{ fontSize: 13, fontWeight: 700, color: '#20AA99', marginBottom: 4 }}>💊 {productInfo.name}</div>
                        <div style={{ fontSize: 10, color: '#475569', lineHeight: 1.5 }}>{productInfo.benefices}</div>
                      </div>
                    </SidebarPanel>
                  )}

                  <SidebarPanel title="Calendrier Intelligent" defaultOpen={false}>
                    <div style={{ background: 'rgba(255,255,255,0.7)', border: '1px solid rgba(32,170,153,0.10)', borderRadius: 14, padding: 12 }}>
                      <div style={{ fontSize: 10, color: '#20AA99', fontWeight: 600, marginBottom: 6 }}>📅 Prochaine visite optimale</div>
                      {
                        (() => {
                          const dateLabel = visitDate || new Date().toLocaleDateString('fr-FR');
                          const horaire = visitStartTime ? (visitEndTime ? `${visitStartTime} – ${visitEndTime}` : `${visitStartTime}`) : '—';
                          const formatDuration = (s: number) => {
                            const mins = Math.floor(s / 60);
                            const secs = Math.floor(s % 60);
                            return `${mins} min ${secs} sec`;
                          };
                          const duree = visitDuration ? formatDuration(visitDuration) : '—';
                          const confiancePct = typeof sentimentScore === 'number' ? Math.round(Math.min(1, Math.max(-1, sentimentScore)) * 100) : 85;
                          const confiance = `${Math.max(0, Math.min(100, confiancePct))}%`;
                          const rows: [string, string][] = [
                            ['Date', dateLabel],
                            ['Horaire', horaire],
                            ['Durée', duree],
                            ['Confiance', confiance],
                          ];
                          return rows.map(([l, v]) => (
                            <div key={l} className="hover-row" style={{ display: 'flex', justifyContent: 'space-between', padding: '6px 0', borderBottom: '1px solid rgba(32,170,153,0.10)', fontSize: 10 }}>
                              <span style={{ color: '#475569' }}>{l}</span>
                              <span style={{ color: '#2F748E', fontWeight: 600 }}>{v}</span>
                            </div>
                          ));
                        })()
                      }
                    </div>
                  </SidebarPanel>

                  <div style={{ padding: '10px 14px' }}>
                    <button onClick={() => window.location.reload()} style={{ width: '100%', padding: '10px 8px', borderRadius: 12, border: '1px solid rgba(32,170,153,0.12)', background: '#F4FBFF', color: '#2F748E', fontSize: 11, fontWeight: 600, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 6 }}>
                      <RotateCcw size={12} /> Nouvelle visite
                    </button>
                  </div>
                </div>
              </>
            )}
          </motion.div>

          {/* Floating button to expand sidebar when collapsed */}
          <AnimatePresence>
            {sidebarCollapsed && (
              <motion.button
                key="expand-btn"
                initial={{ x: -50, opacity: 0 }}
                animate={{ x: 0, opacity: 1 }}
                exit={{ x: -50, opacity: 0 }}
                transition={{ duration: 0.2 }}
                onClick={() => setSidebarCollapsed(false)}
                title="Ouvrir la sidebar"
                style={{
                  position: 'fixed',
                  bottom: '50%',
                  left: 16,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  width: 44,
                  height: 44,
                  borderRadius: 12,
                  border: '1px solid rgba(32,170,153,0.3)',
                  background: 'linear-gradient(135deg,#F0FDFB,#ECFDF5)',
                  color: '#20AA99',
                  cursor: 'pointer',
                  boxShadow: '0 4px 12px rgba(32,170,153,0.15)',
                  zIndex: 40,
                }}
              >
                <ChevronRight size={20} />
              </motion.button>
            )}
          </AnimatePresence>

          {/* CENTER — Video / Doctor avatar */}
          <div className="relative rounded-2xl overflow-hidden border border-[#20AA99]/10 shadow-lg min-h-0" style={{ background: '#0f172a', display: 'flex', flexDirection: 'column', justifyContent: 'center', alignItems: 'center' }}>
            <div style={{ position: 'absolute', inset: 0, background: 'linear-gradient(135deg,#2F748E,#1a4c5e,#0f2e3a)' }} />
            <div style={{ position: 'absolute', inset: 0, pointerEvents: 'none', overflow: 'hidden' }}>
              <div style={{ position: 'absolute', left: 0, right: 0, height: '25%', background: 'linear-gradient(180deg,transparent,rgba(32,170,153,0.04),transparent)', animation: 'scanline 5s linear infinite' }} />
            </div>

            <div style={{ position: 'relative', width: '85%', maxWidth: 650, borderRadius: 20, overflow: 'hidden', border: '1px solid rgba(255,255,255,0.15)', boxShadow: '0 20px 50px rgba(0,0,0,0.5)', animation: 'glowRing 4s ease-in-out infinite' }}>
              <div style={{ position: 'absolute', inset: 0, zIndex: 20, pointerEvents: 'none', borderRadius: 20, border: '1px solid rgba(32,170,153,0.3)', animation: 'livePulse 3s infinite' }} />
              <div style={{ background: 'linear-gradient(180deg,#1e3a4a,#0d2030)', aspectRatio: '16/9', display: 'flex', alignItems: 'center', justifyContent: 'center', position: 'relative', overflow: 'hidden' }}>
                <div style={{ position: 'absolute', inset: 0, background: 'rgba(0,0,0,0.15)', backdropFilter: 'blur(1px)', zIndex: 1 }} />
                <div style={{ position: 'relative', zIndex: 2, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 0 }}>
                  {/* Rectangular Card Avatar */}
                  <div style={{ width: 300, height: 400, borderRadius: 20, background: 'linear-gradient(135deg,rgba(32,170,153,0.2),rgba(47,116,142,0.15))', border: '2px solid rgba(255,255,255,0.2)', display: 'flex', alignItems: 'center', justifyContent: 'center', position: 'relative', boxShadow: '0 20px 60px rgba(0,0,0,0.5), 0 0 30px rgba(32,170,153,0.2)', overflow: 'hidden', transition: 'all 0.3s ease', cursor: 'pointer' }}>
                    
                    {/* Static Avatar Image (shown when no video) */}
                    {!avatarVideoUrl && (
                      <img
                        src="https://i.postimg.cc/xTtnwW0n/Capture-d-ecran-2026-05-03-132249.png"
                        alt="AVA Avatar"
                        style={{
                          position: 'absolute',
                          inset: 0,
                          width: '100%',
                          height: '100%',
                          objectFit: 'cover',
                          borderRadius: 20,
                          opacity: 1,
                          transition: 'opacity 0.4s ease',
                          zIndex: avatarVideoUrl ? 0 : 10
                        }}
                      />
                    )}
                    
                    {/* Video (replaces image when available) */}
                    <video
                      ref={avatarVideoRef}
                      key={avatarVideoUrl}
                      src={avatarVideoUrl || undefined}
                      autoPlay
                      playsInline
                      muted={isMuted}
                      controls={false}
                      crossOrigin="anonymous"
                      onError={(e) => {
                        const videoEl = e.currentTarget as HTMLVideoElement | null;
                        const mediaErr = videoEl?.error ?? null;
                        console.error("🎥 Video load error:", mediaErr || e);
                        if (mediaErr) {
                          const code = (mediaErr as any).code ?? 'unknown';
                          setAvatarStatus(`Erreur chargement vidéo (code ${code})`);
                        } else {
                          setAvatarStatus("Erreur chargement vidéo");
                        }
                      }}
                      style={{
                        position: 'absolute',
                        inset: 0,
                        width: '100%',
                        height: '100%',
                        objectFit: 'cover',
                        borderRadius: 20,
                        background: '#000',
                        opacity: avatarVideoUrl ? 1 : 0,
                        transition: 'opacity 0.4s ease',
                        zIndex: avatarVideoUrl ? 20 : -1
                      }}
                    />
                    
                    {/* Loading State */}
                    {avatarLoading && (
                      <div style={{ position: 'absolute', inset: 0, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 8, background: 'rgba(15,23,42,0.4)', color: '#fff', zIndex: 30, borderRadius: 20 }}>
                        <div style={{ width: 28, height: 28, borderRadius: '50%', border: '2px solid rgba(255,255,255,0.3)', borderTopColor: '#fff', animation: 'livePulse 1s linear infinite' }} />
                        <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase' }}>Génération…</div>
                      </div>
                    )}
                    
                    {/* Gradient overlay for premium feel */}
                    <div style={{ position: 'absolute', inset: 0, borderRadius: 20, background: 'radial-gradient(circle at 40% 20%,rgba(255,255,255,0.08),transparent 70%)', pointerEvents: 'none', zIndex: 5 }} />
                  </div>
                </div>
                {/* Waveform */}
                <div style={{ position: 'absolute', bottom: 0, left: 0, right: 0, height: 100, background: 'linear-gradient(to top,rgba(0,0,0,0.7),rgba(0,0,0,0.2),transparent)', display: 'flex', alignItems: 'flex-end', justifyContent: 'center', gap: 3, paddingBottom: 16, zIndex: 3 }}>
                  {waveHeights.map((h, i) => (
                    <div key={i} style={{ width: 3, borderRadius: 2, background: isRecording ? '#ef4444' : '#20AA99', height: isRecording ? h : 10, boxShadow: `0 0 8px ${isRecording ? 'rgba(239,68,68,0.6)' : 'rgba(32,170,153,0.6)'}`, transition: 'height 0.12s ease, background 0.3s ease' }} />
                  ))}
                </div>
              </div>

              {/* Live badge */}
              <div style={{ position: 'absolute', top: 14, left: 14, zIndex: 30, display: 'flex', alignItems: 'center', gap: 8 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '5px 10px', background: 'rgba(220,38,38,0.85)', backdropFilter: 'blur(8px)', borderRadius: 30, boxShadow: '0 2px 8px rgba(220,38,38,0.3)' }}>
                  <div style={{ width: 6, height: 6, borderRadius: '50%', background: '#fff', animation: 'livePulse 1s infinite' }} />
                  <span style={{ fontSize: 9, fontWeight: 700, color: '#fff', letterSpacing: '0.12em' }}>LIVE</span>
                </div>
                <div style={{ padding: '5px 10px', background: 'rgba(0,0,0,0.45)', backdropFilter: 'blur(8px)', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 30 }}>
                  <span style={{ fontSize: 10, color: '#fff', fontWeight: 500 }}>{doctorName} · {specialty}</span>
                </div>
                {isRecording && (
                  <div style={{ padding: '5px 10px', background: 'rgba(239,68,68,0.85)', backdropFilter: 'blur(8px)', borderRadius: 30, animation: 'recPulse 1s infinite' }}>
                    <span style={{ fontSize: 9, fontWeight: 700, color: '#fff', letterSpacing: '0.08em' }}>⏺ REC</span>
                  </div>
                )}
                {isTranscribing && (
                  <div style={{ padding: '5px 10px', background: 'rgba(37,99,235,0.85)', backdropFilter: 'blur(8px)', borderRadius: 30 }}>
                    <span style={{ fontSize: 9, fontWeight: 700, color: '#fff' }}>🚀 Transcription…</span>
                  </div>
                )}
              </div>

              {/* Score */}
              <div style={{ position: 'absolute', top: 14, right: 14, zIndex: 30, background: 'rgba(255,255,255,0.92)', backdropFilter: 'blur(8px)', borderRadius: 12, padding: '6px 12px' }}>
                <div style={{ fontSize: 8, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.08em', fontWeight: 600 }}>Score</div>
                <div style={{ fontFamily: "'Instrument Serif', serif", fontSize: 22, color: '#20AA99', lineHeight: 1.1 }}>{score.toFixed(1)}</div>
              </div>

              <div style={{ position: 'absolute', bottom: 110, left: 14, zIndex: 30, background: 'rgba(15,23,42,0.65)', backdropFilter: 'blur(8px)', borderRadius: 12, padding: '6px 10px', color: '#fff', fontSize: 10, fontWeight: 600 }}>
                {avatarStatus}
              </div>
            </div>

            {/* Audio controls */}
            <div style={{ position: 'relative', zIndex: 10, display: 'flex', alignItems: 'center', gap: 14, marginTop: 24 }}>
              <button onClick={() => setIsMuted(m => !m)} style={{ width: 42, height: 42, borderRadius: '50%', background: isMuted ? 'rgba(239,68,68,0.2)' : 'rgba(255,255,255,0.1)', border: `1px solid ${isMuted ? 'rgba(239,68,68,0.4)' : 'rgba(255,255,255,0.2)'}`, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                {isMuted ? <VolumeX size={17} color="#ef4444" /> : <Volume2 size={17} color="#fff" />}
              </button>

              {/* Main mic button — toggles recording */}
              <button
                onClick={toggleRecording}
                disabled={!groqApiKey}
                title={!groqApiKey ? 'Configurez votre clé Groq Whisper via le bouton 🔑 API' : isRecording ? 'Arrêter l\'enregistrement' : 'Démarrer l\'enregistrement'}
                style={{
                  width: 62, height: 62, borderRadius: '50%', border: 'none',
                  background: isRecording
                    ? 'linear-gradient(135deg,#ef4444,#b91c1c)'
                    : groqApiKey
                      ? 'linear-gradient(135deg,#20AA99,#2F748E)'
                      : 'linear-gradient(135deg,#94a3b8,#64748b)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  boxShadow: isRecording
                    ? '0 0 20px rgba(239,68,68,0.4)'
                    : '0 0 20px rgba(32,170,153,0.35)',
                  animation: isRecording ? 'recPulse 1s infinite' : 'none',
                  opacity: !groqApiKey ? 0.6 : 1,
                }}
              >
                {isRecording ? <MicOff size={22} color="#fff" /> : <Mic size={22} color="#fff" />}
              </button>

              <button style={{ width: 42, height: 42, borderRadius: '50%', background: 'rgba(255,255,255,0.1)', border: '1px solid rgba(255,255,255,0.2)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <Activity size={17} color="#7dd3fc" />
              </button>
            </div>

            {/* Bottom info bar */}
            <div style={{ position: 'relative', zIndex: 10, marginTop: 14, display: 'flex', alignItems: 'center', gap: 16, padding: '8px 18px', background: 'rgba(0,0,0,0.3)', borderRadius: 30, backdropFilter: 'blur(8px)', border: '1px solid rgba(255,255,255,0.08)' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                <Clock size={11} color="#94a3b8" />
                <span style={{ fontSize: 11, color: '#94a3b8' }}>{formatTime(sessionTime)}</span>
              </div>
              <div style={{ width: 1, height: 14, background: 'rgba(255,255,255,0.1)' }} />
              <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                <Globe size={11} color="#94a3b8" />
                <span style={{ fontSize: 11, color: '#94a3b8' }}>{langObj.flag} {langObj.label}</span>
              </div>
              <div style={{ width: 1, height: 14, background: 'rgba(255,255,255,0.1)' }} />
              <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                <Star size={11} color="#20AA99" />
                <span style={{ fontSize: 11, color: '#20AA99', fontWeight: 600 }}>{score.toFixed(1)}/10</span>
              </div>
              <div style={{ width: 1, height: 14, background: 'rgba(255,255,255,0.1)' }} />
              {/* TTS indicator */}
              <div style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                <Volume2 size={11} color={elevenLabsKey ? '#10b981' : '#f59e0b'} />
                <span style={{ fontSize: 10, color: elevenLabsKey ? '#10b981' : '#f59e0b', fontWeight: 600 }}>
                  {elevenLabsKey ? 'ElevenLabs' : 'gTTS'}
                </span>
              </div>
            </div>

            {/* No Groq key warning */}
            {!groqApiKey && (
              <div style={{ position: 'relative', zIndex: 10, marginTop: 10, padding: '7px 14px', background: 'rgba(245,158,11,0.15)', border: '1px solid rgba(245,158,11,0.3)', borderRadius: 20, fontSize: 11, color: '#fbbf24', textAlign: 'center' }}>
                ⚠️ Cliquez sur <strong>🔑 API</strong> pour activer le micro Groq Whisper
              </div>
            )}
          </div>

          {/* RIGHT — Conversation panel */}
          <div className="bg-white/80 backdrop-blur-xl rounded-2xl border border-[#20AA99]/10 shadow-lg overflow-hidden flex flex-col min-h-0">
            <div style={{ padding: '14px 18px', borderBottom: '1px solid #e2e8f0', background: 'rgba(255,255,255,0.8)', backdropFilter: 'blur(8px)', display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                <MessageSquare size={16} color="#20AA99" />
                <span style={{ fontSize: 14, fontWeight: 600, color: '#1e293b' }}>Journal de conversation</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 5, background: '#dcfce7', border: '1px solid #bbf7d0', borderRadius: 30, padding: '3px 10px' }}>
                <div style={{ width: 5, height: 5, borderRadius: '50%', background: '#16a34a', animation: 'livePulse 1.5s infinite' }} />
                <span style={{ fontSize: 9, fontWeight: 700, color: '#16a34a', letterSpacing: '0.08em' }}>LIVE</span>
              </div>
            </div>

            <div className="scrollbar-light" style={{ flex: 1, minHeight: 0, overflowY: 'auto', padding: '16px', display: 'flex', flexDirection: 'column', gap: 14 }}>
              {apiError && (
                <div style={{ padding: '10px 12px', borderRadius: 14, background: '#fef2f2', border: '1px solid #fecaca', display: 'flex', alignItems: 'flex-start', gap: 8 }}>
                  <AlertCircle size={16} color="#dc2626" style={{ marginTop: 1, flexShrink: 0 }} />
                  <div style={{ fontSize: 11, color: '#991b1b', lineHeight: 1.4 }}>
                    <div style={{ fontWeight: 700, marginBottom: 2 }}>Erreur API</div>
                    <div>{apiError}</div>
                  </div>
                </div>
              )}

              <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#94a3b8', fontSize: 9, letterSpacing: '0.1em', textTransform: 'uppercase' }}>
                <div style={{ flex: 1, height: 1, background: '#e2e8f0' }} />
                <span>Aujourd'hui · {new Date().toLocaleDateString('fr-FR')}</span>
                <div style={{ flex: 1, height: 1, background: '#e2e8f0' }} />
              </div>

              {messages.map(msg => (
                <motion.div key={msg.id} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.22 }} style={{ display: 'flex', justifyContent: msg.sender === 'rep' ? 'flex-end' : 'flex-start' }}>
                  <div style={{ maxWidth: '86%', display: 'flex', flexDirection: 'column', alignItems: msg.sender === 'rep' ? 'flex-end' : 'flex-start', gap: 4 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 10, color: '#94a3b8', padding: '0 2px' }}>
                      {msg.sender === 'doctor' ? <><Bot size={11} /><span style={{ fontWeight: 600 }}>AVA</span><span style={{ fontSize: 8, background: '#e0f2fe', color: '#0369a1', padding: '1px 5px', borderRadius: 6, fontWeight: 600 }}>{STAGES.find(s => s.key === msg.stage)?.short || msg.stage}</span><span>{msg.ts}</span></> : <><span>{msg.ts}</span><span style={{ fontWeight: 600 }}>{doctorName}</span><User size={11} /></>}
                    </div>
                    <div style={{
                      padding: '10px 14px', fontSize: 12, lineHeight: 1.6,
                      borderRadius: msg.sender === 'rep' ? '18px 4px 18px 18px' : '4px 18px 18px 18px',
                      background: msg.sender === 'rep' ? '#20AA99' : '#fff',
                      color: msg.sender === 'rep' ? '#fff' : '#1e293b',
                      border: msg.sender === 'rep' ? 'none' : '1px solid #e2e8f0',
                      boxShadow: msg.sender === 'rep' ? '0 2px 12px rgba(32,170,153,0.28)' : '0 1px 4px rgba(0,0,0,0.04)',
                    }}>
                      {msg.text}
                    </div>
                  </div>
                </motion.div>
              ))}

              {isTyping && (
                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} style={{ display: 'flex', justifyContent: 'flex-start' }}>
                  <div style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: '4px 18px 18px 18px', boxShadow: '0 1px 4px rgba(0,0,0,0.04)' }}>
                    <TypingDots />
                  </div>
                </motion.div>
              )}

              {visitFinished && (
                <motion.div initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} style={{ margin: '8px 0', padding: '14px 16px', background: 'linear-gradient(135deg,rgba(32,170,153,0.1),rgba(79,143,255,0.07))', border: '1px solid rgba(32,170,153,0.25)', borderRadius: 16, display: 'flex', alignItems: 'center', gap: 10 }}>
                  <span style={{ fontSize: 20 }}>🎉</span>
                  <div>
                    <div style={{ fontSize: 12, fontWeight: 700, color: '#20AA99' }}>Visite terminée avec succès !</div>
                    <div style={{ fontSize: 11, color: '#64748b', marginTop: 2 }}>CRM disponible · Score final : {score.toFixed(1)}/10</div>
                  </div>
                </motion.div>
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* Input area */}
            <div style={{ background: '#fff', borderTop: '1px solid #e2e8f0', padding: '14px 16px 16px' }}>
              <AnimatePresence mode="wait">
                <motion.div key={suggestionIdx} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} style={{ marginBottom: 12, padding: '10px 14px', background: '#eff6ff', border: '1px solid #dbeafe', borderRadius: 14, display: 'flex', alignItems: 'flex-start', gap: 8 }}>
                  <Zap size={14} color="#2563eb" style={{ flexShrink: 0, marginTop: 1 }} />
                  <div>
                    <span style={{ fontSize: 10, fontWeight: 700, color: '#2563eb', display: 'block', marginBottom: 2 }}>💡 Suggestion IA</span>
                    <p style={{ fontSize: 11, color: '#374151', lineHeight: 1.5, margin: 0 }}>{AI_SUGGESTIONS[suggestionIdx]}</p>
                  </div>
                </motion.div>
              </AnimatePresence>

              <form onSubmit={handleSend} style={{ position: 'relative' }}>
                <input
                  ref={inputRef} type="text" value={inputText}
                  onChange={e => setInputText(e.target.value)}
                  disabled={visitFinished || !sessionId}
                  placeholder={
                    visitFinished ? 'Session terminée.' :
                      !sessionId ? 'Connexion backend…' :
                        isTranscribing ? '🚀 Transcription Groq Whisper…' :
                          `Tapez votre réponse… (${langObj.flag} ${langObj.code})`
                  }
                  style={{ width: '100%', padding: '12px 88px 12px 16px', borderRadius: 14, border: '1px solid #e2e8f0', background: '#f8fafc', color: '#1e293b', fontSize: 12, outline: 'none', transition: 'border-color 0.2s', fontFamily: "'Geist', sans-serif" }}
                  onFocus={e => e.target.style.borderColor = '#20AA99'}
                  onBlur={e => e.target.style.borderColor = '#e2e8f0'}
                />
                <div style={{ position: 'absolute', right: 6, top: '50%', transform: 'translateY(-50%)', display: 'flex', alignItems: 'center', gap: 4 }}>
                  {/* Mic button in input bar */}
                  <button
                    type="button"
                    onClick={toggleRecording}
                    disabled={!groqApiKey}
                    title={!groqApiKey ? 'Clé Groq requise' : isRecording ? 'Arrêter' : 'Enregistrer'}
                    style={{
                      padding: 7, borderRadius: 8, border: 'none',
                      background: isRecording ? '#fee2e2' : !groqApiKey ? '#f1f5f9' : 'transparent',
                      color: isRecording ? '#dc2626' : !groqApiKey ? '#cbd5e1' : '#94a3b8',
                      display: 'flex', alignItems: 'center', justifyContent: 'center',
                    }}
                  >
                    {isRecording ? <MicOff size={16} /> : <Mic size={16} />}
                  </button>
                  <button
                    type="submit"
                    disabled={!inputText.trim() || visitFinished || !sessionId}
                    style={{ padding: 7, borderRadius: 8, border: 'none', background: inputText.trim() && sessionId ? '#20AA99' : '#e2e8f0', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', transition: 'background 0.2s' }}
                  >
                    <ChevronRight size={16} />
                  </button>
                </div>
              </form>

              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 8, fontSize: 10, color: '#94a3b8' }}>
                <span>
                  {groqApiKey ? '🎤 Groq Whisper · ⌨️ Texte' : '⌨️ Texte · Configurez 🔑 pour le micro'}
                </span>
                <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                  <div style={{ width: 4, height: 4, borderRadius: '50%', background: elevenLabsKey ? '#10b981' : '#f59e0b', animation: 'livePulse 1.5s infinite' }} />
                  <span style={{ color: elevenLabsKey ? '#10b981' : '#f59e0b', fontWeight: 600 }}>
                    {langObj.flag} {langObj.code} · {elevenLabsKey ? 'ElevenLabs' : 'gTTS'}
                  </span>
                </div>
              </div>

              {visitFinished && (
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6, marginTop: 12 }}>
                  <button type="button" onClick={downloadConversationPDF} style={{ padding: '8px', borderRadius: 8, border: '1px solid #e2e8f0', background: '#f8fafc', color: '#374151', fontSize: 11, fontWeight: 600, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 5 }}>
                    <Download size={12} /> Conversation PDF
                  </button>
                  <button type="button" onClick={downloadCrmData} style={{ padding: '8px', borderRadius: 8, border: '1px solid rgba(32,170,153,0.3)', background: 'rgba(32,170,153,0.08)', color: '#20AA99', fontSize: 11, fontWeight: 600, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 5 }}>
                    <Download size={12} /> CRM JSON / PDF
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* End session modal */}
      <AnimatePresence>
        {showEndConfirm && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.6)', backdropFilter: 'blur(6px)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 999 }}>
            <motion.div initial={{ scale: 0.92, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.92, opacity: 0 }} style={{ background: '#fff', borderRadius: 20, padding: 28, width: 400, boxShadow: '0 25px 60px rgba(0,0,0,0.25)' }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
                <div style={{ fontSize: 16, fontWeight: 700, color: '#1e293b' }}>Terminer la session ?</div>
                <button onClick={() => setShowEndConfirm(false)} style={{ border: 'none', background: 'none', color: '#94a3b8', cursor: 'pointer' }}><X size={18} /></button>
              </div>
              <p style={{ fontSize: 12, color: '#64748b', lineHeight: 1.7, marginBottom: 20 }}>Le rapport CRM sera généré et la session sera archivée. Score actuel : <strong style={{ color: '#20AA99' }}>{score.toFixed(1)}/10</strong> — {scoreLevel}.</p>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 20 }}>
                {KPI_DATA.map(k => (
                  <div key={k.label} style={{ background: '#f8fafc', borderRadius: 8, padding: '10px 12px', textAlign: 'center' }}>
                    <div style={{ fontSize: 18, fontWeight: 700, color: k.color }}>{k.value}%</div>
                    <div style={{ fontSize: 9, color: '#94a3b8', marginTop: 2, textTransform: 'uppercase', letterSpacing: '0.07em' }}>{k.label}</div>
                  </div>
                ))}
                <div style={{ background: '#f0fdf9', borderRadius: 8, padding: '10px 12px', textAlign: 'center', border: '1px solid #bbf7d0' }}>
                  <div style={{ fontSize: 18, fontWeight: 700, color: '#16a34a' }}>✓</div>
                  <div style={{ fontSize: 9, color: '#94a3b8', marginTop: 2, textTransform: 'uppercase', letterSpacing: '0.07em' }}>Compliance</div>
                </div>
              </div>
              <div style={{ display: 'flex', gap: 8 }}>
                <button onClick={() => setShowEndConfirm(false)} style={{ flex: 1, padding: '10px', borderRadius: 8, border: '1px solid #e2e8f0', background: '#fff', color: '#64748b', fontSize: 12, fontWeight: 600 }}>Continuer</button>
                <button onClick={handleEndSession} style={{ flex: 1, padding: '10px', borderRadius: 8, border: 'none', background: 'linear-gradient(135deg,#20AA99,#2F748E)', color: '#fff', fontSize: 12, fontWeight: 700 }}>Terminer & Générer CRM</button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}