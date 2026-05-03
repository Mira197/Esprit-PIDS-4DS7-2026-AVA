const AVATAR_API_BASE = 'http://127.0.0.1:5000';
const DEFAULT_SOURCE_URL = import.meta.env.VITE_DID_SOURCE_URL || '';

export type AvatarTalkResponse = {
  talk_id?: string | null;
  status?: string | null;
  video_url?: string | null;
  raw?: unknown;
};

export async function requestAvatarTalk(text: string, sourceUrl?: string): Promise<AvatarTalkResponse> {
  const response = await fetch(`${AVATAR_API_BASE}/avatar/talk`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, sourceUrl: sourceUrl || DEFAULT_SOURCE_URL }),
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data?.error || data?.detail || 'Avatar generation failed');
  }

  return data as AvatarTalkResponse;
}