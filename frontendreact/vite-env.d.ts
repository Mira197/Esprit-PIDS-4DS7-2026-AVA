/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_BO2_API_BASE: string;
  readonly VITE_GROQ_API_KEY_BO2: string;
  readonly VITE_ELEVENLABS_API_KEY_BO2: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
