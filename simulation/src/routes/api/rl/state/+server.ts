import { json, type RequestHandler } from '@sveltejs/kit';
import { getServerEnv } from '$lib/server/rl_env';

export const GET: RequestHandler = ({ url }) => {
  const sessionId = url.searchParams.get('sessionId') ?? 'default';
  const env = getServerEnv(sessionId);
  return json({
    protocolVersion: 1,
    sessionId,
    state: env.getState(),
    observations: [env.getObservation(0), env.getObservation(1)]
  });
};
