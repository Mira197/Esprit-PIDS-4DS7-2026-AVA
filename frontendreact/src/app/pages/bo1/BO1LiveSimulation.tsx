import React, { useEffect, useMemo, useRef, useState } from "react";
import { motion } from "motion/react";
import { useNavigate } from "react-router";
import { 
  ChevronRight, Mic, MicOff, MessageSquare, Zap, 
  Volume2, Loader2, AlertCircle, Activity
} from "lucide-react";
import { bo1Api, bo1Storage, ensureUserId, type ChatMessage } from "../../services/bo1Api";

const avaDoctorImage = new URL("../../../assets/avaDoctor.png", import.meta.url).href;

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

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const recordStartedAtRef = useRef<number>(0);
  const isStoppingRef = useRef<boolean>(false);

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
          
          if (res.audio_mp3_base64 && !isPlayingAudio) {
            const audio = new Audio(`data:audio/mp3;base64,${res.audio_mp3_base64}`);
            audio.play();
            setIsPlayingAudio(true);
            audio.onended = () => setIsPlayingAudio(false);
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

  return (
    <div className="h-screen bg-slate-900 flex flex-col overflow-hidden">
      {/* Top Bar */}
      <div className="absolute top-4 left-1/2 -translate-x-1/2 z-50 w-full max-w-4xl px-4">
        <motion.div
          initial={{ y: -50, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          className="bg-white/95 backdrop-blur-md border border-slate-200 rounded-2xl shadow-xl p-3 flex items-center justify-between gap-4"
        >
          <div className="flex items-center gap-3 px-4">
            <div className="flex items-center gap-2">
              <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
              <span className="text-sm font-semibold text-slate-800">BO1 Live</span>
            </div>
            <span className="text-xs text-slate-500">Session: {sessionId?.slice(0, 8) || "—"}</span>
            <span className="text-xs px-2 py-1 bg-slate-100 rounded-full">
              {interactionMode === "voice" ? "🎤 Vocal" : "💬 Texte"}
            </span>
          </div>
          <div className="flex items-center gap-3 pr-2">
            <button
              disabled={isBusy}
              onClick={endSession}
              className="px-4 py-2 bg-red-50 hover:bg-red-100 text-red-600 border border-red-200 rounded-lg text-sm font-medium transition-colors disabled:opacity-60"
            >
              Terminer
            </button>
          </div>
        </motion.div>
      </div>

      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 h-full">
        {/* LEFT - Doctor Avatar */}
        <div className="lg:col-span-8 relative bg-gradient-to-br from-slate-800 via-slate-900 to-slate-950 flex flex-col justify-center items-center">
          <div className="relative w-full h-full max-h-[85vh] max-w-4xl mx-auto p-8 flex items-center justify-center">
            <div className="relative w-full h-full rounded-2xl overflow-hidden shadow-2xl border border-white/10">
              <div className="absolute inset-0 bg-black/30 z-10" />
              <img 
                src={avaDoctorImage} 
                alt="Doctor" 
                className="relative z-0 w-full h-full object-cover object-top"
              />
              
              <div className="absolute top-6 left-6 z-20 flex items-center gap-3">
                <div className="flex items-center gap-2 px-3 py-1.5 bg-red-500/80 backdrop-blur-md text-white rounded-full">
                  <div className="w-2 h-2 bg-white rounded-full animate-pulse" />
                  <span className="text-xs font-bold">LIVE</span>
                </div>
                <div className="px-3 py-1.5 bg-black/50 backdrop-blur-md rounded-full">
                  <span className="text-xs text-white">Dr. {stored?.config?.doctor_name || "Médecin"}</span>
                </div>
              </div>

              {/* Voice recording button overlay */}
              {interactionMode === "voice" && (
                <div className="absolute bottom-8 left-1/2 -translate-x-1/2 z-20">
                  <button
                    disabled={isBusy}
                    onPointerDown={(e) => {
                      e.preventDefault();
                      try {
                        (e.currentTarget as HTMLButtonElement).setPointerCapture(e.pointerId);
                      } catch {
                        // ignore
                      }
                      startRecording();
                    }}
                    onPointerUp={(e) => {
                      e.preventDefault();
                      stopRecording();
                    }}
                    onPointerCancel={(e) => {
                      e.preventDefault();
                      stopRecording();
                    }}
                    className={`px-6 py-4 rounded-full transition-all shadow-lg ${
                      isRecording 
                        ? "bg-red-500 text-white scale-110 animate-pulse" 
                        : "bg-white text-slate-800 hover:bg-slate-100"
                    } disabled:opacity-60 select-none touch-none`}
                  >
                    {isRecording ? (
                      <span className="flex items-center gap-2"><MicOff size={20} /> Enregistrement...</span>
                    ) : (
                      <span className="flex items-center gap-2"><Mic size={20} /> Parler</span>
                    )}
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* RIGHT - Conversation Panel */}
        <div className="lg:col-span-4 bg-white flex flex-col h-full shadow-xl">
          <div className="p-4 border-b border-slate-100 bg-white">
            <h3 className="font-semibold text-slate-800 flex items-center gap-2">
              <MessageSquare size={18} className="text-primary" />
              Conversation
            </h3>
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {messages.map((msg) => (
              <motion.div 
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                key={msg.id} 
                className={`flex ${msg.sender === "rep" ? "justify-end" : "justify-start"}`}
              >
                <div className={`max-w-[85%] rounded-2xl p-3 ${
                  msg.sender === "rep" 
                    ? "bg-primary text-white rounded-br-none" 
                    : "bg-slate-100 text-slate-800 rounded-bl-none"
                }`}>
                  <p className="text-sm leading-relaxed">{msg.text}</p>
                </div>
              </motion.div>
            ))}

            {lastTranscription && (
              <div className="p-3 bg-blue-50 border border-blue-200 rounded-lg">
                <div className="font-semibold text-blue-800 text-xs mb-1">📝 Transcription</div>
                <div className="text-sm text-slate-700 italic">"{lastTranscription}"</div>
              </div>
            )}

            {/* Analyse vocale détaillée */}
            {lastVoiceAnalysis && <DetailedVoiceAnalysisCard analysis={lastVoiceAnalysis} />}

            {lastAudioB64 && (
              <div className="flex items-center gap-2 p-2 bg-slate-100 rounded-lg">
                <button onClick={playLastAudio} className="p-2 bg-primary text-white rounded-lg">
                  <Volume2 size={16} />
                </button>
                <span className="text-xs text-slate-600">Réponse audio disponible</span>
              </div>
            )}

            {isBusy && (
              <div className="flex justify-center py-4">
                <Loader2 size={24} className="animate-spin text-primary" />
              </div>
            )}

            {error && (
              <div className="p-3 bg-red-50 border border-red-200 rounded-lg flex items-start gap-2">
                <AlertCircle size={16} className="text-red-500 mt-0.5 shrink-0" />
                <span className="text-sm text-red-600">{error}</span>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Input Area */}
          <div className="p-4 border-t border-slate-100 bg-white">
            <motion.div className="mb-4 p-3 bg-indigo-50 border border-indigo-100 rounded-lg flex items-start gap-3">
              <Zap size={16} className="text-indigo-600 mt-0.5 shrink-0" />
              <div>
                <span className="text-xs font-semibold text-indigo-800 block mb-0.5">💡 Conseil AVA</span>
                <p className="text-xs text-slate-600">
                  {interactionMode === "voice" 
                    ? "Parlez clairement. Après l'enregistrement, la réponse du médecin sera lue automatiquement."
                    : "Posez 2-4 questions ouvertes avant d'argumenter. Structurez : besoin → avantage → preuve."}
                </p>
              </div>
            </motion.div>

            {interactionMode === "text" ? (
              <form onSubmit={sendText} className="relative">
                <input
                  type="text"
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  placeholder="Votre message..."
                  disabled={isBusy}
                  className="w-full bg-slate-50 border border-slate-200 rounded-xl pl-4 pr-12 py-3 focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none transition-all disabled:opacity-50"
                />
                <button
                  type="submit"
                  disabled={isBusy || !inputText.trim()}
                  className="absolute right-2 top-1/2 -translate-y-1/2 p-2 bg-primary text-white rounded-lg hover:bg-primary/90 disabled:opacity-50"
                >
                  <ChevronRight size={18} />
                </button>
              </form>
            ) : (
              <div className="text-center text-sm text-slate-500 py-2">
                Appuyez et maintenez le bouton <Mic size={14} className="inline" /> pour enregistrer
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}