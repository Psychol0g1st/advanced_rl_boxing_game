import { FightEnv } from '../arena/FightEnv.js';

const envs = new Map<string, FightEnv>();

export function getServerEnv(sessionId = 'default'): FightEnv {
  const safeSessionId = sessionId.trim().slice(0, 120) || 'default';
  let env = envs.get(safeSessionId);
  if (!env) {
    env = new FightEnv(1);
    envs.set(safeSessionId, env);
  }
  return env;
}
