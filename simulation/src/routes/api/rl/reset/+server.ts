import { json, type RequestHandler } from '@sveltejs/kit';
import { getServerEnv } from '$lib/server/rl_env';
import { ACTION_NAMES } from '$lib/types';

export const POST: RequestHandler = async ({ request }) => {
  const body = await request.json().catch(() => ({})) as { seed?: number; sessionId?: string };
  const sessionId = body.sessionId ?? 'default';
  const env = getServerEnv(sessionId);
  const observations = env.reset(body.seed ?? Date.now());

  return json({
    protocolVersion: 1,
    sessionId,
    observations,
    state: env.getState(),
    actionSpace: {
      type: 'discrete',
      n: 13,
      actions: ACTION_NAMES
    }
  });
};
