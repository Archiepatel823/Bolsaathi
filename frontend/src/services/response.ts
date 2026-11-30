const unavailable = 'The shopping backend is unavailable. Start the FastAPI server on port 8000, then retry.';

export async function readApiResponse<T>(response: Response): Promise<T> {
  const body = await response.text();
  let result: unknown;
  try {
    result = JSON.parse(body);
  } catch {
    throw new Error(response.status >= 500 ? unavailable : 'The shopping API returned an empty or invalid response. Check the backend and retry.');
  }
  const payload = result && typeof result === 'object' ? result as Record<string, unknown> : null;
  if (!response.ok) {
    const error = payload?.error;
    const message = error && typeof error === 'object' && 'message' in error ? error.message : null;
    throw new Error(typeof message === 'string' ? message : response.status >= 500 ? unavailable : 'The request could not be completed.');
  }
  if (!payload || !('data' in payload)) throw new Error('The shopping API returned an unexpected response. Check the backend and retry.');
  return payload.data as T;
}
