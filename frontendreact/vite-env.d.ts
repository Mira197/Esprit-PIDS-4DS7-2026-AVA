/// <reference types="vite/client" />

declare module '*.css';

declare module '*.png' {
  const src: string;
  export default src;
}

interface ImportMetaEnv {
  readonly VITE_BO2_API_BASE: string;
  readonly VITE_GROQ_API_KEY_BO2: string;
  readonly VITE_ELEVENLABS_API_KEY_BO2: string;
  readonly VITE_DID_SOURCE_URL: string;
  readonly VITE_ENABLE_ELEVENLABS: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
