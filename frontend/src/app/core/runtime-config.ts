/**
 * Runtime configuration injected by the container entrypoint into /env.js,
 * so the same image works locally, in CI and on EC2 without rebuilding.
 */
interface RuntimeEnv {
  apiBaseUrl?: string;
}

export function apiBaseUrl(): string {
  const env = (globalThis as { __env?: RuntimeEnv }).__env;
  const base = env?.apiBaseUrl?.trim();
  return (base && base.length > 0 ? base : '/api').replace(/\/$/, '');
}
