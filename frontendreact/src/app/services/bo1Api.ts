export type LanguageCode = "fr" | "en" | "ar";
export type InteractionMode = "text" | "voice";

export interface SimulationConfig {
  doctor_name: string;
  doctor_specialty: string;
  doctor_style: string;
  difficulty: string;
  product_focus: string;
  visit_format: string;
  language: LanguageCode;
}

export interface SimulationStartRequest {
  user_id?: string;
  config: SimulationConfig;
  interaction_mode: InteractionMode;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface VocalMessage {
  role: "user" | "assistant";
  content: string;
  audio_mp3_base64?: string | null;
}

export interface SimulationStartResponse {
  session_id: string;
  simulation_active: boolean;
  config: SimulationConfig;
  context_loaded: boolean;
}

export interface SimulationMessageResponse {
  session_id: string;
  assistant_text: string;
  messages: ChatMessage[];
}

export interface SimulationVoiceResponse {
  session_id: string;
  transcription: string;
  assistant_text: string;
  audio_mp3_base64?: string | null;
  voice_analysis?: Record<string, unknown> | null;
  messages: ChatMessage[];
  vocal_messages: VocalMessage[];
}

export interface SimulationEvaluateResponse {
  session_id: string;
  score_data: Record<string, any>;
  coach_feedback?: string | null;
  recommendations: Array<Record<string, any>>;
  progression?: Record<string, any> | null;
}

export interface ProgressionStateResponse {
  user_id: string;
  state: Record<string, any>;
  summary: Record<string, any>;
}

export interface ProgressionUpdateRequest {
  user_id: string;
  event: string;
  score?: number;
  scores?: Record<string, any>;
  mode?: string;
  meta?: Record<string, any>;
}

export interface ProgressionHistoryResponse {
  user_id: string;
  competences: Record<string, any>;
}

export interface StartMicroSimRequest {
  mode: string;
  product: string;
  difficulty: string;
  groq_api_key?: string;
}

export interface StartMicroSimResponse {
  mode: string;
  product: string;
  difficulty: string;
  first_message: string;
  messages: any[];
}

export interface ContinueMicroSimRequest {
  mode: string;
  product: string;
  difficulty: string;
  user_text: string;
  messages: ChatMessage[];
  groq_api_key?: string;
}

export interface ContinueMicroSimResponse {
  messages: ChatMessage[];
}

export type QuizGenerationMode = "auto" | "new" | "cached";

export interface MicroSimEvaluateRequest {
  mode: string;
  difficulty: string;
  groq_api_key?: string;
  first_message?: string | null;
  messages: ChatMessage[];
}

export interface MicroSimEvaluateResponse {
  focus: string;
  focus_score: number;
  score: Record<string, any>;
}

export interface AvatarTalkResponse {
  talk_id: string | null;
  video_url?: string | null;
  status: string;
}

const BO1_API_PREFIX = "/api/bo1";

function getApiBaseUrl() {
  // In development, use relative paths (proxied through Vite dev server)
  // In production, use configured URL or fallback to relative paths
  if ((import.meta as any).env.DEV) {
    return "";
  }
  return (
    (import.meta as any).env?.VITE_BO1_API_BASE_URL ||
    (import.meta as any).env?.VITE_API_BASE_URL ||
    ""
  );
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${getApiBaseUrl()}${path}`;
  let res: Response;
  try {
    res = await fetch(url, init);
  } catch (err: any) {
    const msg =
      err?.name === "TypeError"
        ? `Failed to fetch: cannot reach API (request: ${path}). Is the FastAPI server running at port 8000?`
        : `Request failed for ${path}`;
    throw new Error(msg);
  }
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }

  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return (await res.json()) as T;
  }

  // For non-JSON, caller should use specific helpers.
  return (await res.json()) as T;
}

export const bo1Api = {
  health: () => apiFetch<{ status: "ok" }>(`/health`),

  startSimulation: (payload: SimulationStartRequest) =>
    apiFetch<SimulationStartResponse>(`${BO1_API_PREFIX}/simulation/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  sendMessage: (params: { session_id: string; text: string; groq_api_key?: string }) =>
    apiFetch<SimulationMessageResponse>(`${BO1_API_PREFIX}/simulation/message`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(params),
    }),

  sendVoiceMessage: async (params: {
    session_id: string;
    file: Blob;
    filename: string;
    groq_api_key?: string;
    elevenlabs_api_key?: string;
    enable_tts?: boolean;
  }) => {
    const fd = new FormData();
    fd.append("session_id", params.session_id);
    fd.append("file", params.file, params.filename);
    if (params.groq_api_key) fd.append("groq_api_key", params.groq_api_key);
    if (params.elevenlabs_api_key) fd.append("elevenlabs_api_key", params.elevenlabs_api_key);
    if (typeof params.enable_tts === "boolean") fd.append("enable_tts", String(params.enable_tts));

    return apiFetch<SimulationVoiceResponse>(`${BO1_API_PREFIX}/simulation/voice`, {
      method: "POST",
      body: fd,
    });
  },

  evaluateSimulation: (params: { session_id: string; groq_api_key?: string; user_id?: string }) =>
    apiFetch<SimulationEvaluateResponse>(`${BO1_API_PREFIX}/simulation/evaluate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(params),
    }),

  generatePdfReport: async (session_id: string) => {
    const fd = new FormData();
    fd.append("session_id", session_id);
    const url = `${getApiBaseUrl()}${BO1_API_PREFIX}/report/pdf`;
    const res = await fetch(url, { method: "POST", body: fd });
    if (!res.ok) {
      throw new Error(`${res.status} ${res.statusText}`);
    }
    return await res.blob();
  },

  generateQuiz: (params?: {
    n?: number;
    topic?: string;
    product?: string;
    generation?: QuizGenerationMode;
    groq_api_key?: string;
  }) =>
    apiFetch<any[]>(`${BO1_API_PREFIX}/training/quiz`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        n: params?.n ?? 5,
        topic: params?.topic ?? "Tous",
        product: params?.product ?? "Fersang",
        generation: params?.generation ?? "auto",
        groq_api_key: params?.groq_api_key,
      }),
    }),

  generateSituationalQuiz: (params?: {
    n?: number;
    topic?: string;
    product?: string;
    generation?: QuizGenerationMode;
    groq_api_key?: string;
  }) =>
    apiFetch<any[]>(`${BO1_API_PREFIX}/training/situational-quiz`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        n: params?.n ?? 4,
        topic: params?.topic ?? "Tous",
        product: params?.product ?? "Fersang",
        generation: params?.generation ?? "auto",
        groq_api_key: params?.groq_api_key,
      }),
    }),

  generateFlashcards: (
    params:
      | {
          topic?: string;
          product?: string;
          n?: number;
          generation?: QuizGenerationMode;
          groq_api_key?: string;
        }
      | string,
    groq_api_key?: string
  ) => {
    const body =
      typeof params === "string"
        ? { topic: params, groq_api_key }
        : {
            topic: params?.topic ?? "mixte",
            product: params?.product,
            n: params?.n,
            generation: params?.generation,
            groq_api_key: params?.groq_api_key,
          };
    return apiFetch<any[]>(`${BO1_API_PREFIX}/training/flashcards`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  },

  microSim: (payload: {
    mode: string;
    product: string;
    difficulty: string;
    user_text: string;
    messages: ChatMessage[];
    groq_api_key?: string;
  }) =>
    apiFetch<{ messages: ChatMessage[] }>(`${BO1_API_PREFIX}/training/micro-simulation`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getRecommendations: (score_data: any, max_recs = 3) =>
    apiFetch<any[]>(`${BO1_API_PREFIX}/training/recommendations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ score_data, max_recs }),
    }),

  getProgression: (user_id: string) => apiFetch<ProgressionStateResponse>(`${BO1_API_PREFIX}/progression/${user_id}`),

  updateProgression: (payload: ProgressionUpdateRequest) =>
    apiFetch<ProgressionStateResponse>(`${BO1_API_PREFIX}/progression/update`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  // ========== NOUVELLES MÉTHODES ==========

  getProgressionHistory: (user_id: string) =>
    apiFetch<ProgressionHistoryResponse>(`${BO1_API_PREFIX}/progression/${user_id}/history`, {
      method: "GET",
    }),

  startMicroSim: (payload: StartMicroSimRequest) =>
    apiFetch<StartMicroSimResponse>(`${BO1_API_PREFIX}/training/micro-simulation/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  continueMicroSim: (payload: ContinueMicroSimRequest) =>
    apiFetch<ContinueMicroSimResponse>(`${BO1_API_PREFIX}/training/micro-simulation`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  evaluateMicroSim: (payload: MicroSimEvaluateRequest) =>
    apiFetch<MicroSimEvaluateResponse>(`${BO1_API_PREFIX}/training/micro-simulation/evaluate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  createAvatarTalk: (text: string, language: LanguageCode = "fr") =>
    apiFetch<AvatarTalkResponse>(`${BO1_API_PREFIX}/avatar/talk`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, language }),
    }),

  getAvatarTalkStatus: (talkId: string) => apiFetch<AvatarTalkResponse>(`${BO1_API_PREFIX}/avatar/talk/${encodeURIComponent(talkId)}`),

  getAvatarVideoProxyUrl: (videoUrl: string) => {
    const base = getApiBaseUrl();
    return `${base}${BO1_API_PREFIX}/avatar/video-proxy?url=${encodeURIComponent(videoUrl)}`;
  },
};

export function ensureUserId(): string {
  const key = "ava_user_id";
  const existing = localStorage.getItem(key);
  if (existing) return existing;
  const newId = `u_${Math.random().toString(16).slice(2)}_${Date.now()}`;
  localStorage.setItem(key, newId);
  return newId;
}

export const bo1Storage = {
  setSession(session_id: string) {
    sessionStorage.setItem("bo1_session_id", session_id);
  },
  getSession(): string | null {
    return sessionStorage.getItem("bo1_session_id");
  },
  setConfig(config: SimulationConfig, interaction_mode: InteractionMode) {
    sessionStorage.setItem("bo1_config", JSON.stringify(config));
    sessionStorage.setItem("bo1_interaction_mode", interaction_mode);
  },
  getConfig(): { config: SimulationConfig; interaction_mode: InteractionMode } | null {
    const c = sessionStorage.getItem("bo1_config");
    const m = sessionStorage.getItem("bo1_interaction_mode") as InteractionMode | null;
    if (!c || !m) return null;
    try {
      return { config: JSON.parse(c), interaction_mode: m };
    } catch {
      return null;
    }
  },
  setEvaluation(result: SimulationEvaluateResponse) {
    sessionStorage.setItem("bo1_evaluation", JSON.stringify(result));
  },
  getEvaluation(): SimulationEvaluateResponse | null {
    const raw = sessionStorage.getItem("bo1_evaluation");
    if (!raw) return null;
    try {
      return JSON.parse(raw);
    } catch {
      return null;
    }
  },
};