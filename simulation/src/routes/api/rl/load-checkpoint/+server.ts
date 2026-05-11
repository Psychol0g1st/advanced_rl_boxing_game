import { json, type RequestHandler } from '@sveltejs/kit';
import { env as env_private } from '$env/dynamic/private';

const INFERENCE_URL = env_private.RL_INFERENCE_URL ?? 'http://127.0.0.1:8001';

export const POST: RequestHandler = async ({ request }) => {
  const body = await request.json().catch(() => ({})) as { filename?: string };

  if (!body.filename) {
    return json({ error: 'Missing "filename" in request body' }, { status: 400 });
  }

  try {
    const res = await fetch(`${INFERENCE_URL}/load-checkpoint`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filename: body.filename }),
      signal: AbortSignal.timeout(10000), // model loading can take a few seconds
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