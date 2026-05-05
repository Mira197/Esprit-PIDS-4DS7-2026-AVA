import React, { useEffect, useMemo, useRef, useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { useNavigate } from "react-router";
import { 
  ChevronRight, Mic, MicOff, MessageSquare, Zap, 
  Volume2, Loader2, AlertCircle, Activity,
  Info, X, PhoneOff, Cpu, History, User,
  Send
} from "lucide-react";
import { bo1Api, bo1Storage, ensureUserId, type ChatMessage } from "../../services/bo1Api";

const avaDoctorImage = new URL("../../../assets/avaDoctor.png", import.meta.url).href;

const ENABLE_DID_AVATAR = (import.meta as any).env?.VITE_ENABLE_DID_AVATAR === "true";
const FALLBACK_DID_SOURCE_URL: string =
  (import.meta as any).env?.VITE_DID_SOURCE_URL ||
  "https://i.postimg.cc/xTtnwW0n/Capture-d-ecran-2026-05-03-132249.png";

const DID_TTS_FALLBACK_WAIT_MS = 25000;
const DID_STATUS_POLL_INTERVAL_MS = 2000;
const DID_STATUS_MAX_WAIT_MS = 120000;

type Sender = "rep" | "doctor";

// Interface complète pour l'analyse vocale (identique à celle de Streamlit)
interface VoiceAnalysisDetails {
  total_words?: number;
  filler_ratio?: number;
  filler_examples?: string[];
  repetitions?: number;
  avg_sentence_len?: number;
  duration_s?: number;
  speech_duration_s?: number;
  pause_ratio?: number;
  pause_total_s?: number;
  longest_pause_s?: number;
  pause_list_s?: number[];
  pitch_mean_hz?: number;
  pitch_std_hz?: number;
  pitch_min_hz?: number;
  pitch_max_hz?: number;
  intensity_mean?: number;
  wavlm_engagement?: number;
  wavlm_hesitation?: number;
  wavlm_available?: boolean;
  vad_engine?: string;
  prosody_engine?: string;
  librosa_available?: boolean;
}

interface VoiceAnalysisData {
  confidence: number;
  fluency: number;
  engagement: number;
  hesitation_score: number;
  speaking_rate: number;
  articulation_rate: number;
  fillers_per_min: number;
  fillers_count: number;
  pauses_per_min: number;
  pauses_count: number;
  longest_pause_s: number;
  pitch_variation: number;
  monotonicity_score: number;
  energy_score: number;
  speaking_rate_score: number;
  audio_available: boolean;
  labels?: {
    confidence: string;
    fluency: string;
    engagement: string;
    hesitation: string;
    prosody: string;
    fillers: string;
    pauses: string;
    energy: string;
  };
  engines?: {
    vad: string;
    prosody: string;
    wavlm: boolean;
  };
  details?: VoiceAnalysisDetails;
}

function toUiMessages(messages: ChatMessage[]) {
  return messages.map((m, idx) => ({
    id: idx + 1,
    sender: m.role === "user" ? ("rep" as Sender) : ("doctor" as Sender),
    text: m.content,
  }));
}

// Composant d'analyse vocale détaillé (comme dans Streamlit)
function DetailedVoiceAnalysisCard({ analysis }: { analysis: VoiceAnalysisData | null }) {
  if (!analysis) return null;
  
  const getScoreColor = (score: number) => {
    if (score >= 7) return "text-green-600";
    if (score >= 5) return "text-orange-600";
    return "text-red-600";
  };

  const getBadgeClass = (label: string, goodValues: string[] = []) => {
    if (goodValues.includes(label)) return "bg-green-100 text-green-700";
    if (label === "moyens" || label === "moyennes" || label === "moyen" || label === "modérée" || label === "correcte") return "bg-orange-100 text-orange-700";
    return "bg-red-100 text-red-700";
  };

  const engineInfo = [];
  if (analysis.engines?.vad && analysis.engines.vad !== "none") engineInfo.push(`VAD: ${analysis.engines.vad}`);
  if (analysis.engines?.prosody && analysis.engines.prosody !== "none") engineInfo.push(`Prosodie: ${analysis.engines.prosody}`);
  if (analysis.engines?.wavlm) engineInfo.push("WavLM: ✅");
  const engineStr = engineInfo.length ? engineInfo.join(" | ") : "Analyse texte seule";

  return (
    <div className="bg-gradient-to-r from-indigo-50 to-purple-50 rounded-xl p-4 border border-indigo-200 mt-3">
      {/* En-tête avec moteurs */}
      <div className="flex justify-between items-center mb-3 pb-2 border-b border-indigo-200">
        <div className="flex items-center gap-2">
          <Activity size={16} className="text-indigo-600" />
          <span className="font-semibold text-indigo-800 text-sm">Analyse vocale avancée</span>
        </div>
        <span className="text-xs text-slate-500">{engineStr}</span>
      </div>

      {/* Grille des scores principaux */}
      <div className="grid grid-cols-2 gap-3 mb-3">
        <div className="bg-white/60 rounded-lg p-2 text-center">
          <div className="text-xs text-slate-500">💪 Confiance</div>
          <div className={`text-lg font-bold ${getScoreColor(analysis.confidence)}`}>
            {analysis.confidence}/10
          </div>
          <div className="text-xs">
            <span className={`px-2 py-0.5 rounded-full text-xs ${getBadgeClass(analysis.labels?.confidence || "", ["bonne", "élevée"])}`}>
              {analysis.labels?.confidence || "—"}
            </span>
          </div>
        </div>
        <div className="bg-white/60 rounded-lg p-2 text-center">
          <div className="text-xs text-slate-500">🌊 Fluidité</div>
          <div className={`text-lg font-bold ${getScoreColor(analysis.fluency)}`}>
            {analysis.fluency}/10
          </div>
          <div className="text-xs">
            <span className={`px-2 py-0.5 rounded-full text-xs ${getBadgeClass(analysis.labels?.fluency || "", ["bonne", "correcte"])}`}>
              {analysis.labels?.fluency || "—"}
            </span>
          </div>
        </div>
        <div className="bg-white/60 rounded-lg p-2 text-center">
          <div className="text-xs text-slate-500">🔥 Engagement</div>
          <div className={`text-lg font-bold ${getScoreColor(analysis.engagement)}`}>
            {analysis.engagement}/10
          </div>
          <div className="text-xs">
            <span className={`px-2 py-0.5 rounded-full text-xs ${getBadgeClass(analysis.labels?.engagement || "", ["élevé", "bon"])}`}>
              {analysis.labels?.engagement || "—"}
            </span>
          </div>
        </div>
        <div className="bg-white/60 rounded-lg p-2 text-center">
          <div className="text-xs text-slate-500">😰 Hésitation</div>
          <div className={`text-lg font-bold ${analysis.hesitation_score < 3.5 ? "text-green-600" : analysis.hesitation_score < 6.5 ? "text-orange-600" : "text-red-600"}`}>
            {analysis.hesitation_score}/10
          </div>
          <div className="text-xs">
            <span className={`px-2 py-0.5 rounded-full text-xs ${analysis.labels?.hesitation === "faible" ? "bg-green-100 text-green-700" : analysis.labels?.hesitation === "modérée" ? "bg-orange-100 text-orange-700" : "bg-red-100 text-red-700"}`}>
              {analysis.labels?.hesitation || "—"}
            </span>
          </div>
        </div>
      </div>

      {/* Métriques détaillées */}
      <div className="space-y-2 text-sm">
        <div className="flex justify-between items-center py-1 border-b border-indigo-100">
          <span className="text-slate-600">⏸️ Pauses/min</span>
          <div className="flex items-center gap-2">
            <span className="font-medium">{analysis.pauses_per_min.toFixed(1)}</span>
            <span className={`text-xs px-2 py-0.5 rounded-full ${analysis.labels?.pauses === "faibles" ? "bg-green-100 text-green-700" : analysis.labels?.pauses === "moyennes" ? "bg-orange-100 text-orange-700" : "bg-red-100 text-red-700"}`}>
              {analysis.labels?.pauses || "—"}
            </span>
          </div>
        </div>
        <div className="flex justify-between items-center py-1 border-b border-indigo-100">
          <span className="text-slate-600">⏱️ Pause max</span>
          <span className="font-medium">{analysis.longest_pause_s.toFixed(1)} s</span>
        </div>
        <div className="flex justify-between items-center py-1 border-b border-indigo-100">
          <span className="text-slate-600">🗣️ Fillers/min</span>
          <div className="flex items-center gap-2">
            <span className="font-medium">{analysis.fillers_per_min.toFixed(1)}</span>
            <span className={`text-xs px-2 py-0.5 rounded-full ${analysis.labels?.fillers === "faibles" ? "bg-green-100 text-green-700" : "bg-orange-100 text-orange-700"}`}>
              {analysis.labels?.fillers || "—"} ({analysis.fillers_count} total)
            </span>
          </div>
        </div>
        <div className="flex justify-between items-center py-1 border-b border-indigo-100">
          <span className="text-slate-600">⚡ Débit parole</span>
          <div className="flex items-center gap-2">
            <span className="font-medium">{analysis.speaking_rate.toFixed(1)} mots/sec</span>
            <span className={`text-xs px-2 py-0.5 rounded-full ${analysis.speaking_rate_score >= 7 ? "bg-green-100 text-green-700" : analysis.speaking_rate_score >= 5 ? "bg-orange-100 text-orange-700" : "bg-red-100 text-red-700"}`}>
              {analysis.speaking_rate_score}/10
            </span>
          </div>
        </div>
        <div className="flex justify-between items-center py-1 border-b border-indigo-100">
          <span className="text-slate-600">✍️ Articulation</span>
          <span className="font-medium">{analysis.articulation_rate.toFixed(1)} mots/sec</span>
        </div>
        <div className="flex justify-between items-center py-1 border-b border-indigo-100">
          <span className="text-slate-600">🎵 Variation pitch</span>
          <div className="flex items-center gap-2">
            <span className="font-medium">{analysis.pitch_variation.toFixed(2)}</span>
            <span className={`text-xs px-2 py-0.5 rounded-full ${analysis.labels?.prosody === "expressif" ? "bg-green-100 text-green-700" : analysis.labels?.prosody === "équilibré" ? "bg-orange-100 text-orange-700" : "bg-red-100 text-red-700"}`}>
              {analysis.labels?.prosody || "—"}
            </span>
          </div>
        </div>
        <div className="flex justify-between items-center py-1 border-b border-indigo-100">
          <span className="text-slate-600">📊 Monotonie</span>
          <span className="font-medium">{analysis.monotonicity_score.toFixed(1)}/10</span>
        </div>
        <div className="flex justify-between items-center py-1">
          <span className="text-slate-600">🔋 Énergie</span>
          <div className="flex items-center gap-2">
            <span className="font-medium">{analysis.energy_score.toFixed(1)}/10</span>
            <span className={`text-xs px-2 py-0.5 rounded-full ${analysis.labels?.energy === "élevée" ? "bg-green-100 text-green-700" : analysis.labels?.energy === "moyenne" ? "bg-orange-100 text-orange-700" : "bg-red-100 text-red-700"}`}>
              {analysis.labels?.energy || "—"}
            </span>
          </div>
        </div>
      </div>

      {/* Détails supplémentaires si disponibles */}
      {analysis.details && (
        <div className="mt-3 pt-2 border-t border-indigo-200 text-xs text-slate-500">
          <details className="cursor-pointer">
            <summary className="text-indigo-600 hover:text-indigo-800">🔍 Détails techniques</summary>
            <div className="mt-2 space-y-1">
              <div>📝 Mots: {analysis.details.total_words || 0} | Phrases: {analysis.details.avg_sentence_len?.toFixed(1) || 0} mots/phrase</div>
              <div>🎵 Pitch: {analysis.details.pitch_mean_hz?.toFixed(0) || 0} Hz (min: {analysis.details.pitch_min_hz?.toFixed(0) || 0}, max: {analysis.details.pitch_max_hz?.toFixed(0) || 0})</div>
              <div>🔊 Intensité moyenne: {analysis.details.intensity_mean?.toFixed(0) || 0}</div>
              {analysis.details.filler_examples && analysis.details.filler_examples.length > 0 && (
                <div>🗣️ Fillers détectés: {analysis.details.filler_examples.join(", ")}</div>
              )}
              {analysis.details.wavlm_available && (
                <div>🤖 WavLM: Engagement {analysis.details.wavlm_engagement?.toFixed(1) || 0}/10 | Hésitation {analysis.details.wavlm_hesitation?.toFixed(2) || 0}</div>
              )}
            </div>
          </details>
        </div>
      )}

      {!analysis.audio_available && (
        <div className="mt-2 text-xs text-amber-600">
          ℹ️ Analyse texte uniquement. Pour les métriques audio avancées, installez les dépendances nécessaires.
        </div>
      )}
    </div>
  );
}

export function BO1LiveSimulation() {
  const navigate = useNavigate();
  const userId = useMemo(() => ensureUserId(), []);
  const sessionId = bo1Storage.getSession();
  const stored = bo1Storage.getConfig();
  const interactionMode = stored?.interaction_mode || "text";

  const [messages, setMessages] = useState<Array<{ id: number; sender: Sender; text: string }>>([]);
  const [inputText, setInputText] = useState("");
  const [isRecording, setIsRecording] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastTranscription, setLastTranscription] = useState<string | null>(null);
  const [lastAudioB64, setLastAudioB64] = useState<string | null>(null);
  const [lastVoiceAnalysis, setLastVoiceAnalysis] = useState<VoiceAnalysisData | null>(null);
  const [isPlayingAudio, setIsPlayingAudio] = useState(false);

  const [avatarVideoUrl, setAvatarVideoUrl] = useState<string | null>(null);
  const [avatarLoading, setAvatarLoading] = useState(false);
  const [avatarError, setAvatarError] = useState<string | null>(null);
  const [lastAvatarText, setLastAvatarText] = useState<string | null>(null);

  const avatarVideoRef = useRef<HTMLVideoElement | null>(null);
  const avatarRunIdRef = useRef<number>(0);

  const pendingTtsAudioRef = useRef<HTMLAudioElement | null>(null);
  const pendingTtsTimerRef = useRef<number | null>(null);
  const pendingTtsPlayedRef = useRef<boolean>(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const recordStartedAtRef = useRef<number>(0);
  const isStoppingRef = useRef<boolean>(false);

  const playPendingTtsNow = () => {
    const audio = pendingTtsAudioRef.current;
    if (!audio) return;
    if (pendingTtsPlayedRef.current) return;
    pendingTtsPlayedRef.current = true;
    try {
      if (pendingTtsTimerRef.current) {
        window.clearTimeout(pendingTtsTimerRef.current);
        pendingTtsTimerRef.current = null;
      }
    } catch {
      // ignore
    }
    try {
      audio.play();
      setIsPlayingAudio(true);
    } catch {
      // ignore
    }
  };

  const dropPendingTts = () => {
    try {
      if (pendingTtsTimerRef.current) {
        window.clearTimeout(pendingTtsTimerRef.current);
        pendingTtsTimerRef.current = null;
      }
    } catch {
      // ignore
    }
    try {
      pendingTtsAudioRef.current?.pause();
    } catch {
      // ignore
    }
    pendingTtsAudioRef.current = null;
    pendingTtsPlayedRef.current = false;
  };

  const resetPendingTts = () => {
    try {
      if (pendingTtsTimerRef.current) {
        window.clearTimeout(pendingTtsTimerRef.current);
        pendingTtsTimerRef.current = null;
      }
    } catch {
      // ignore
    }
    try {
      pendingTtsAudioRef.current?.pause();
    } catch {
      // ignore
    }
    pendingTtsAudioRef.current = null;
    pendingTtsPlayedRef.current = false;
  };

  const startAvatarForDoctorText = (doctorText: string) => {
    const cleaned = (doctorText || "").trim();
    if (!cleaned) return;

    // If feature disabled, still keep the NEW fallback image (poster) only.
    if (!ENABLE_DID_AVATAR) {
      setAvatarError(null);
      setAvatarLoading(false);
      setAvatarVideoUrl(null);
      setLastAvatarText(cleaned);
      return;
    }

    if (avatarLoading) return;
    if (lastAvatarText && lastAvatarText === cleaned) return;

    const lang = (stored?.config?.language || "fr") as any;
    setLastAvatarText(cleaned);
    setAvatarLoading(true);
    setAvatarError(null);
    setAvatarVideoUrl(null);

    const runId = Date.now();
    avatarRunIdRef.current = runId;

    (async () => {
      try {
        const talk = await bo1Api.createAvatarTalk(cleaned, lang);
        if (avatarRunIdRef.current !== runId) return;

        const attachVideo = (videoUrl: string) => {
          const proxied = bo1Api.getAvatarVideoProxyUrl(videoUrl);
          setAvatarError(null);
          setAvatarVideoUrl(proxied);
        };

        const initialVideoUrl = talk?.video_url;
        if (initialVideoUrl) {
          attachVideo(initialVideoUrl);
          return;
        }

        if (!talk?.talk_id) {
          setAvatarError("Avatar indisponible");
          return;
        }

        const started = Date.now();
        while (Date.now() - started < DID_STATUS_MAX_WAIT_MS) {
          if (avatarRunIdRef.current !== runId) return;
          await new Promise((resolve) => window.setTimeout(resolve, DID_STATUS_POLL_INTERVAL_MS));
          if (avatarRunIdRef.current !== runId) return;

          const status = await bo1Api.getAvatarTalkStatus(talk.talk_id);
          if (avatarRunIdRef.current !== runId) return;

          if (status?.video_url) {
            attachVideo(status.video_url);
            return;
          }

          const normalized = String(status?.status || "").toLowerCase();
          if (["failed", "error", "canceled", "cancelled"].includes(normalized)) {
            setAvatarError("Avatar indisponible");
            return;
          }
        }

        setAvatarError("Avatar indisponible");
      } catch (err: any) {
        if (avatarRunIdRef.current !== runId) return;
        setAvatarError(err?.message ? String(err.message) : "Erreur avatar");
      } finally {
        if (avatarRunIdRef.current !== runId) return;
        setAvatarLoading(false);
      }
    })();
  };

  const getSupportedAudioMimeType = () => {
    const candidates = [
      "audio/webm;codecs=opus",
      "audio/ogg;codecs=opus",
      "audio/webm",
      "audio/ogg",
      "audio/mp4",
      "audio/mpeg",
    ];
    for (const mt of candidates) {
      if (typeof MediaRecorder !== "undefined" && MediaRecorder.isTypeSupported?.(mt)) return mt;
    }
    return "";
  };

  useEffect(() => {
    if (!sessionId) navigate("/bo1/simulation-config");
  }, [sessionId, navigate]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    const v = avatarVideoRef.current;
    if (!v) return;
    if (!avatarVideoUrl) return;
    try {
      v.load();
      const p = v.play();
      if (p && typeof (p as any).catch === "function") (p as any).catch(() => {});
    } catch {
      // ignore
    }
  }, [avatarVideoUrl]);

  const sendText = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sessionId || !inputText.trim() || isBusy) return;

    setError(null);
    setIsBusy(true);
    const text = inputText;
    setInputText("");

    try {
      const res = await bo1Api.sendMessage({ session_id: sessionId, text });
      setMessages(toUiMessages(res.messages));

      // Trigger D-ID only for assistant responses.
      startAvatarForDoctorText(res.assistant_text || "");
    } catch (err: any) {
      setError(err?.message || "Erreur message");
      setInputText(text);
    } finally {
      setIsBusy(false);
    }
  };

  const startRecording = async () => {
    if (interactionMode !== "voice") return;
    if (isBusy || isRecording) return;
    setError(null);
    setLastTranscription(null);
    setLastAudioB64(null);
    setLastVoiceAnalysis(null);

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
          channelCount: 1,
        },
      });

      const mimeType = getSupportedAudioMimeType();
      const mr = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      chunksRef.current = [];
      recordStartedAtRef.current = Date.now();
      isStoppingRef.current = false;

      mr.ondataavailable = (evt) => {
        if (evt.data.size > 0) chunksRef.current.push(evt.data);
      };

      mr.onerror = () => {
        try {
          stream.getTracks().forEach((t) => t.stop());
        } catch {
          // ignore
        }
        mediaRecorderRef.current = null;
        setIsRecording(false);
        setError("Erreur d'enregistrement micro.");
      };

      mr.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const durationMs = Math.max(0, Date.now() - (recordStartedAtRef.current || Date.now()));
        const blobType = mimeType || "audio/webm";
        const blob = new Blob(chunksRef.current, { type: blobType });
        chunksRef.current = [];

        if (durationMs < 500 || blob.size < 1500) {
          setError("Enregistrement trop court. Maintenez le bouton ~1 seconde.");
          return;
        }

        if (!sessionId) return;
        setIsBusy(true);
        try {
          const res = await bo1Api.sendVoiceMessage({
            session_id: sessionId,
            file: blob,
            filename: mimeType.includes("ogg") ? "recording.ogg" : mimeType.includes("mp4") ? "recording.m4a" : "recording.webm",
            enable_tts: true,
          });
          setLastTranscription(res.transcription);
          setLastAudioB64(res.audio_mp3_base64 || null);
          if (res.voice_analysis) {
            setLastVoiceAnalysis(res.voice_analysis as unknown as VoiceAnalysisData);
          }
          setMessages(toUiMessages(res.messages));

          // Kick avatar generation in background for assistant response.
          startAvatarForDoctorText(res.assistant_text || "");
          
          if (res.audio_mp3_base64) {
            resetPendingTts();
            const audio = new Audio(`data:audio/mp3;base64,${res.audio_mp3_base64}`);
            pendingTtsAudioRef.current = audio;
            pendingTtsPlayedRef.current = false;
            audio.onended = () => {
              setIsPlayingAudio(false);
              pendingTtsAudioRef.current = null;
              pendingTtsPlayedRef.current = false;
            };

            // Prefer D-ID native video audio for true lip-sync.
            // Keep backend TTS as fallback if avatar playback fails or doesn't start quickly.
            if (ENABLE_DID_AVATAR) {
              pendingTtsTimerRef.current = window.setTimeout(() => {
                const v = avatarVideoRef.current;
                const avatarIsPlaying = !!v && !v.paused && v.currentTime > 0;
                if (!avatarIsPlaying) playPendingTtsNow();
              }, DID_TTS_FALLBACK_WAIT_MS);
            } else {
              playPendingTtsNow();
            }
          }
        } catch (err: any) {
          setError(err?.message || "Erreur vocal");
        } finally {
          setIsBusy(false);
        }
      };

      mediaRecorderRef.current = mr;
      mr.start(250);
      setIsRecording(true);
    } catch (err) {
      setError("Microphone non accessible");
    }
  };

  const stopRecording = () => {
    const mr = mediaRecorderRef.current;
    if (!mr) return;
    if (isStoppingRef.current) return;
    if (mr.state !== "recording") return;
    isStoppingRef.current = true;
    try {
      mr.requestData?.();
    } catch {
      // ignore
    }
    try {
      mr.stop();
    } catch {
      // ignore
    }
    mediaRecorderRef.current = null;
    setIsRecording(false);
  };

  const endSession = async () => {
    if (!sessionId) return;
    setError(null);
    setIsBusy(true);
    try {
      const res = await bo1Api.evaluateSimulation({ session_id: sessionId, user_id: userId });
      bo1Storage.setEvaluation(res);
      navigate("/bo1/performance-report");
    } catch (err: any) {
      setError(err?.message || "Erreur évaluation");
    } finally {
      setIsBusy(false);
    }
  };

  const playLastAudio = () => {
    if (lastAudioB64) {
      const audio = new Audio(`data:audio/mp3;base64,${lastAudioB64}`);
      audio.play();
    }
  };

  useEffect(() => {
    if (!avatarError) return;
    // If avatar fails, immediately fallback to existing TTS.
    playPendingTtsNow();
  }, [avatarError]);

  return (
    <div className="h-screen bg-[#0F172A] flex flex-col overflow-hidden font-sans selection:bg-primary/30">
      {/* Dynamic Header */}
      <div className="absolute top-6 left-0 right-0 z-50 flex justify-center px-6 pointer-events-none">
        <motion.div
          initial={{ y: -100, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          className="bg-white/10 backdrop-blur-xl border border-white/10 rounded-2xl shadow-2xl p-2 flex items-center gap-1 pointer-events-auto"
        >
          <div className="flex items-center gap-3 px-4 py-2 bg-white/5 rounded-xl border border-white/5">
             <div className="relative">
                <div className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
                <div className="absolute inset-0 w-2.5 h-2.5 rounded-full bg-emerald-500 animate-ping" />
             </div>
             <div className="flex flex-col">
                <span className="text-[10px] uppercase font-bold tracking-widest text-emerald-400 leading-none">Session Live</span>
                <span className="text-xs font-medium text-white shadow-black drop-shadow-md">
                   {stored?.config?.doctor_name ? `Dr. ${stored.config.doctor_name}` : "Simulation Active"}
                </span>
             </div>
          </div>
          
          <div className="h-8 w-[1px] bg-white/10 mx-2" />

          <div className="flex items-center gap-1.5 px-3">
             <div className={`p-1.5 rounded-lg ${interactionMode === "voice" ? "bg-amber-500/20 text-amber-400" : "bg-primary/20 text-primary"}`}>
                {interactionMode === "voice" ? <Mic size={14} /> : <MessageSquare size={14} />}
             </div>
             <span className="text-[11px] font-bold text-white/70">
                {interactionMode === "voice" ? "MICROPHONE" : "CHAV TEXTE"}
             </span>
          </div>

          <div className="ml-4 pr-1">
            <button
              disabled={isBusy}
              onClick={endSession}
              className="group flex items-center gap-2 px-4 py-2.5 bg-red-500 text-white hover:bg-red-600 rounded-xl text-xs font-bold transition-all shadow-lg active:scale-95 disabled:opacity-50"
            >
              <PhoneOff size={14} />
              Terminer
            </button>
          </div>
        </motion.div>
      </div>

      <div className="flex-1 flex flex-col lg:flex-row h-full">
        {/* LEFT - Immersive Doctor Visual */}
        <div className="flex-1 relative bg-[#020617] overflow-hidden">
          <div className="absolute inset-0">
            <video
              ref={avatarVideoRef}
              src={avatarVideoUrl || undefined}
              poster={FALLBACK_DID_SOURCE_URL}
              autoPlay
              playsInline
              muted={false}
              controls={false}
              onPlaying={() => {
                // Avatar video audio is authoritative for lip-sync; cancel pending TTS fallback.
                dropPendingTts();
                setIsPlayingAudio(true);
              }}
              onPause={() => {
                setIsPlayingAudio(false);
              }}
              onEnded={() => {
                setIsPlayingAudio(false);
              }}
              onError={(e) => {
                const el = e.currentTarget as HTMLVideoElement;
                const code = el?.error?.code;
                setAvatarError(code ? `Lecture vidéo avatar impossible (code ${code})` : "Lecture vidéo avatar impossible");
                setAvatarVideoUrl(null);
              }}
              className="w-full h-full object-contain object-center opacity-90"
            />
            {/* Ambient gradients */}
            <div className="absolute inset-x-0 bottom-0 h-1/2 bg-gradient-to-t from-[#020617] via-transparent to-transparent" />
            <div className="absolute inset-0 bg-gradient-to-t from-black/40 via-transparent to-transparent pointer-events-none" />
          </div>

          {(avatarLoading || avatarError) && (
            <div className="absolute top-24 left-8 z-30">
              {avatarLoading && (
                <div className="flex items-center gap-2 rounded-xl bg-black/40 backdrop-blur-md px-3 py-2 border border-white/10 text-white/80 text-xs font-semibold">
                  <Loader2 size={14} className="animate-spin" />
                  Génération avatar...
                </div>
              )}
              {!avatarLoading && avatarError && (
                <div className="flex items-center gap-2 rounded-xl bg-black/40 backdrop-blur-md px-3 py-2 border border-white/10 text-white/80 text-xs font-semibold">
                  <AlertCircle size={14} />
                  Avatar indisponible
                </div>
              )}
            </div>
          )}

          {/* Overlay Status */}
          <div className="absolute bottom-10 left-10 z-20 space-y-4">
             <motion.div 
               initial={{ opacity: 0, x: -20 }}
               animate={{ opacity: 1, x: 0 }}
               className="flex items-center gap-4 bg-black/40 backdrop-blur-md p-4 rounded-3xl border border-white/10 shadow-2xl"
             >
                <div className="w-12 h-12 rounded-2xl bg-primary/20 flex items-center justify-center border border-primary/30">
                   <Cpu className="text-primary animate-pulse" size={24} />
                </div>
                <div>
                   <h2 className="text-white font-bold text-lg leading-tight uppercase tracking-tighter italic">AVA</h2>
                   <p className="text-white/50 text-[10px] font-bold tracking-widest flex items-center gap-2">
                     <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
                     SYNCHRONISATION NEURALE OPTIMALE
                   </p>
                </div>
             </motion.div>
          </div>

          {/* Recording UI Overlay */}
          <AnimatePresence>
            {interactionMode === "voice" && (
              <motion.div 
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                className="absolute inset-0 flex items-end justify-center pb-24 z-30 pointer-events-none"
              >
                <div className="relative group pointer-events-auto">
                    {isRecording && (
                      <div className="absolute inset-0 bg-red-500/20 rounded-full animate-ping scale-150 blur-xl px-24 py-24" />
                    )}
                    
                    <button
                      disabled={isBusy}
                      onPointerDown={(e) => {
                        e.preventDefault();
                        try { (e.currentTarget as HTMLButtonElement).setPointerCapture(e.pointerId); } catch {}
                        startRecording();
                      }}
                      onPointerUp={(e) => { e.preventDefault(); stopRecording(); }}
                      onPointerCancel={(e) => { e.preventDefault(); stopRecording(); }}
                      className={`relative z-40 w-28 h-28 rounded-full flex flex-col items-center justify-center transition-all duration-300 shadow-3xl transform active:scale-90 touch-none select-none ${
                        isRecording 
                          ? "bg-red-500 scale-110 shadow-red-500/40" 
                          : "bg-white/10 backdrop-blur-xl border border-white/20 hover:bg-white/20 hover:scale-105"
                      } disabled:opacity-40`}
                    >
                      {isRecording ? (
                        <>
                          <div className="flex gap-1 mb-2">
                            {[1, 2, 3].map(i => (
                              <div key={i} className={`w-1 bg-white rounded-full animate-wave`} style={{ height: '12px', animationDelay: `${i * 0.1}s` }} />
                            ))}
                          </div>
                          <MicOff size={24} className="text-white" />
                        </>
                      ) : (
                        <>
                          <Mic size={32} className="text-white mb-1" />
                          <span className="text-[10px] font-black text-white/50 uppercase tracking-widest">Parler</span>
                        </>
                      )}
                    </button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* RIGHT - Modern Chat Panel */}
        <div className="w-full lg:w-[450px] bg-[#F8FAFC] flex flex-col h-full border-l border-slate-200/60 shadow-[-10px_0_30px_rgba(0,0,0,0.05)]">
          <div className="px-6 py-5 bg-white border-b border-slate-100 flex items-center justify-between shrink-0">
             <div className="flex items-center gap-2">
                <div className="p-2 bg-primary/10 rounded-lg text-primary">
                  <History size={18} />
                </div>
                <h3 className="font-bold text-slate-800 text-sm tracking-tight">Timeline Simulation</h3>
             </div>
             <div className="flex -space-x-2">
                <div className="w-7 h-7 rounded-full border-2 border-white bg-slate-200 flex items-center justify-center overflow-hidden">
                   <img src={avaDoctorImage} className="w-full h-full object-cover" />
                </div>
                <div className="w-7 h-7 rounded-full border-2 border-white bg-primary text-white flex items-center justify-center text-[10px] font-bold">
                   ME
                </div>
             </div>
          </div>

          <div className="flex-1 overflow-y-auto px-6 py-4 custom-scrollbar space-y-6">
            <AnimatePresence initial={false}>
              {messages.map((msg, idx) => (
                <motion.div 
                  initial={{ opacity: 0, x: msg.sender === "rep" ? 20 : -20 }}
                  animate={{ opacity: 1, x: 0 }}
                  key={msg.id} 
                  className={`flex items-end gap-2 ${msg.sender === "rep" ? "flex-row-reverse" : "flex-row"}`}
                >
                  <div className={`w-6 h-6 rounded-full shrink-0 flex items-center justify-center text-[8px] font-bold ${
                    msg.sender === "rep" ? "bg-slate-200 text-slate-500" : "bg-primary/20 text-primary"
                  }`}>
                    {msg.sender === "rep" ? "VOUS" : "DR"}
                  </div>
                  
                  <div className={`relative max-w-[85%] px-4 py-3 rounded-2xl text-sm leading-relaxed shadow-sm ${
                    msg.sender === "rep" 
                      ? "bg-slate-800 text-white rounded-br-none" 
                      : "bg-white border border-slate-100 text-slate-700 rounded-bl-none"
                  }`}>
                    {msg.text}
                    {msg.sender === "doctor" && idx === messages.length - 1 && isPlayingAudio && (
                      <div className="mt-2 flex gap-0.5">
                         {[1,2,3,4,5].map(i => (
                           <motion.div 
                             key={i}
                             animate={{ height: ["4px", "12px", "4px"] }}
                             transition={{ duration: 0.5, repeat: Infinity, delay: i * 0.1 }}
                             className="w-1 bg-primary/50"
                           />
                         ))}
                      </div>
                    )}
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>

            {lastTranscription && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="p-3 bg-primary/5 border border-primary/10 rounded-2xl border-dashed">
                <div className="flex items-center gap-2 mb-2">
                   <div className="w-1.5 h-1.5 rounded-full bg-primary" />
                   <span className="text-[10px] font-bold text-primary uppercase tracking-widest">Transcription micro</span>
                </div>
                <p className="text-xs text-slate-600 italic leading-relaxed">"{lastTranscription}"</p>
              </motion.div>
            )}

            {lastVoiceAnalysis && (
              <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}>
                 <DetailedVoiceAnalysisCard analysis={lastVoiceAnalysis} />
              </motion.div>
            )}

            {isBusy && (
              <div className="flex items-center gap-3 p-4 bg-white/50 backdrop-blur-sm rounded-2xl border border-slate-100">
                <div className="flex gap-1">
                   <div className="w-1.5 h-1.5 bg-primary rounded-full animate-bounce" style={{ animationDelay: '0s' }} />
                   <div className="w-1.5 h-1.5 bg-primary rounded-full animate-bounce" style={{ animationDelay: '0.2s' }} />
                   <div className="w-1.5 h-1.5 bg-primary rounded-full animate-bounce" style={{ animationDelay: '0.4s' }} />
                </div>
                <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Le médecin réfléchit...</span>
              </div>
            )}

            {error && (
              <motion.div initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} className="p-4 bg-red-50 border border-red-100 rounded-2xl flex items-center gap-3">
                <div className="p-1.5 bg-red-500 text-white rounded-lg"><AlertCircle size={14} /></div>
                <p className="text-xs text-red-700 font-medium">{error}</p>
              </motion.div>
            )}

            <div ref={messagesEndRef} className="h-4" />
          </div>

          {/* Footer Input Zone */}
          <div className="px-6 py-6 bg-white border-t border-slate-100 shrink-0">
            {/* AI Coaching Tip */}
            <div className="mb-4 group">
               <div className="bg-slate-50 border border-slate-100 rounded-2xl p-4 transition-all hover:bg-white hover:border-primary/20 hover:shadow-md cursor-default">
                  <div className="flex items-center gap-2 mb-1.5">
                    <Zap size={14} className="text-amber-500 fill-amber-500" />
                    <span className="text-[10px] font-bold text-slate-800 uppercase tracking-widest">AVA Coach Insight</span>
                  </div>
                  <p className="text-[11px] text-slate-500 leading-relaxed">
                    {interactionMode === "voice" 
                      ? "Maintenez le bouton au centre de l'écran pour enregistrer votre voix."
                      : "Utilisez des questions ouvertes pour amener le médecin à dévoiler ses besoins réels."}
                  </p>
               </div>
            </div>

            {interactionMode === "text" && (
              <form onSubmit={sendText} className="relative group">
                <input
                  type="text"
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  placeholder="Écrivez votre réponse ici..."
                  disabled={isBusy}
                  className="w-full bg-slate-50 border border-slate-200 rounded-2xl pl-5 pr-14 py-4 text-sm focus:ring-4 focus:ring-primary/10 focus:border-primary focus:bg-white outline-none transition-all disabled:opacity-50 placeholder:text-slate-400 font-medium text-slate-700 shadow-inner"
                />
                <button
                  type="submit"
                  disabled={isBusy || !inputText.trim()}
                  className="absolute right-2 top-1/2 -translate-y-1/2 w-10 h-10 bg-primary hover:bg-primary/90 text-white rounded-xl shadow-lg shadow-primary/20 flex items-center justify-center transition-all active:scale-95 disabled:opacity-30 disabled:grayscale"
                >
                  <Send size={18} />
                </button>
              </form>
            )}

            {interactionMode === "voice" && (
              <div className="flex justify-center border-t border-slate-50 pt-4">
                 <div className="flex items-center gap-2 text-[10px] font-bold text-slate-400 uppercase tracking-widest">
                    <span className="w-1 h-1 rounded-full bg-slate-300" />
                    Interface audio active
                    <span className="w-1 h-1 rounded-full bg-slate-300" />
                 </div>
              </div>
            )}
          </div>
        </div>
      </div>
      
      {/* Global CSS for custom animations */}
      <style>{`
        @keyframes wave {
          0%, 100% { height: 4px; opacity: 0.5; }
          50% { height: 16px; opacity: 1; }
        }
        .animate-wave {
          animation: wave 1s ease-in-out infinite;
        }
        .custom-scrollbar::-webkit-scrollbar {
          width: 4px;
        }
        .custom-scrollbar::-webkit-scrollbar-track {
          background: transparent;
        }
        .custom-scrollbar::-webkit-scrollbar-thumb {
          background: #E2E8F0;
          border-radius: 10px;
        }
        .custom-scrollbar::-webkit-scrollbar-thumb:hover {
          background: #CBD5E1;
        }
      `}</style>
    </div>
  );
}