export const origin = (import.meta.env.VITE_API_ORIGIN || '').trim().replace(/\/+$/, '');
async function request(path: string, options?: RequestInit): Promise<Response> {
  try {
    return await fetch(`${origin}/api/v1${path}`, options);
  } catch (error) {
    if (error instanceof TypeError) {
      throw new Error(`Cannot reach the shopping API. Check that the backend is running and CORS_ORIGINS includes ${location.origin}. For local development, leave VITE_API_ORIGIN empty and restart Vite.`);
    }
    throw error;
  }
}
let initializing: Promise<string> | null = null;
export async function session(): Promise<string> {
  const existing = localStorage.getItem('bolsaathi-session');
  if (existing) return existing;
  if (!initializing) initializing = request('/sessions', {method:'POST'}).then(async r => {
    if (!r.ok) throw new Error('Cannot connect to the shopping service. Check that the backend is running.');
    const {data} = await r.json(); localStorage.setItem('bolsaathi-session', data.token); return data.token as string;
  }).finally(() => { initializing = null; });
  return initializing;
}
export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const token = await session();
  const response = await request(path, {method, headers: {'Content-Type':'application/json', Authorization:`Bearer ${token}`, ...(method !== 'GET' ? {'Idempotency-Key': crypto.randomUUID()} : {})}, body:body === undefined ? undefined : JSON.stringify(body)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error?.message || 'The request could not be completed.');
  return result.data;
}
