import { json, type RequestHandler } from '@sveltejs/kit';
import { env as env_private } from '$env/dynamic/private';

const INFERENCE_URL = env_private.RL_INFERENCE_URL ?? 'http://127.0.0.1:8001';

export const POST: RequestHandler = async ({ request }) => {
  const body = await request.json().catch(() => ({}));

  try {
    const res = await fetch(`${INFERENCE_URL}/predict`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(2000), // 2s timeout
    });

    if (!res.ok) {
      const errBody = await res.text().catch(() => 'Unknown error');
      return json({ error: `Inference server error: ${res.status}`, detail: errBody }, { status: 502 });
    }

    const data = await res.json();
    return json(data);
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    return json({ error: 'Inference server unreachable', detail: message }, { status: 503 });
  }
};
