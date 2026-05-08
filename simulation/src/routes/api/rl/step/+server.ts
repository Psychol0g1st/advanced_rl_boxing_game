import { json, type RequestHandler } from '@sveltejs/kit';
import { getServerEnv } from '$lib/server/rl_env';
import { Action } from '$lib/types';

export const POST: RequestHandler = async ({ request }) => {
  const body = await request.json().catch(() => ({})) as {
    actions?: [number, number];
    autoReset?: boolean;
    seed?: number;
    sessionId?: string;
  };

  const sessionId = body.sessionId ?? 'default';
  const env = getServerEnv(sessionId);
  if (env.getState().done && body.autoReset) {
    env.reset(body.seed ?? Date.now());
  }

  const actions: [Action | number, Action | number] = Array.isArray(body.actions) && body.actions.length === 2
    ? [body.actions[0], body.actions[1]]
    : [Action.Idle, Action.Idle];

  const result = env.step(actions);

  return json({
    protocolVersion: 1,
    sessionId,
    ...result,
    state: env.getState()
  });
};
