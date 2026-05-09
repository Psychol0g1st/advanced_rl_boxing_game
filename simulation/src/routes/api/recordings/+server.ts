import { json } from '@sveltejs/kit';
import { readFile, readdir } from 'node:fs/promises';
import { resolve } from 'node:path';
import type { RequestHandler } from './$types';

const RECORDINGS_DIR = resolve(import.meta.dirname, '../../../../../rl_agent/recordings');

export const GET: RequestHandler = async ({ url }) => {
  const file = url.searchParams.get('file');

  if (file) {
    // Validate: no path traversal
    const safeName = file.replace(/[^a-zA-Z0-9_\-\.]/g, '');
    if (safeName !== file || !safeName.endsWith('.json')) {
      return json({ error: 'Invalid filename' }, { status: 400 });
    }

    try {
      const content = await readFile(resolve(RECORDINGS_DIR, safeName), 'utf-8');
      return json(JSON.parse(content));
    } catch {
      return json({ error: 'Recording not found' }, { status: 404 });
    }
  }

  // List available recordings
  try {
    const files = await readdir(RECORDINGS_DIR);
    const jsonFiles = files
      .filter((f) => f.endsWith('.json'))
      .map((f) => ({
        name: f,
        label: f.replace('.json', '').replace(/_/g, ' '),
      }));
    return json({ recordings: jsonFiles });
  } catch (err) {
    err instanceof Error && console.error('Error reading recordings directory:', err.message);
    console.log('No recordings directory found, returning empty list');
    return json({ recordings: [] });
  }
};
