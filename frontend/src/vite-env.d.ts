/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Origin of the API when the UI is hosted apart from it (for example `https://api.example.org`). Empty: same origin. */
  readonly VITE_API_BASE?: string;
}
interface ImportMeta {
  readonly env: ImportMetaEnv;
}
