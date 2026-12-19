/**
 * The Android app's link to the desktop Ultron.
 *
 * Synced: the PC answered at the saved Tailscale address with the pairing key,
 * so the phone uses the PC's brain, tools, voice and shared history.
 * Standalone: no PC in reach, so the phone talks to a cloud model with the
 * user's own key, speaks with Android's voice, and queues chat lines to upload
 * to the PC's history on the next sync.
 *
 * On the PC (browser HUD or desktop app) none of this applies: hub() is '' and
 * every call stays same-origin, exactly as before.
 */
import { invoke } from '@tauri-apps/api/core';
import { authHeaders, isTauri } from './api';

export type PhoneLink = {
  address: string; // https://my-pc.tail1234.ts.net (from Settings on the PC)
  key: string; // pairing key shown on the PC
  cloudBase: string; // OpenAI-compatible endpoint for standalone mode
  cloudKey: string;
  cloudModel: string;
};

const LINK = 'ultron.phone';
const QUEUE = 'ultron.phone.queue';
const DEFAULTS: PhoneLink = {
  address: '',
  key: '',
  cloudBase: 'https://openrouter.ai/api/v1',
  cloudKey: '',
  cloudModel: 'google/gemini-2.5-flash',
};

/** OpenRouter: skip the model's silent "thinking" before it answers (much faster first word).
 * Other endpoints get nothing extra: some reject fields they don't know. */
export const fastCloud = (base: string): Record<string, unknown> =>
  /openrouter\.ai/.test(base) ? { reasoning: { enabled: false } } : {};

export const onPhone = (): boolean => isTauri() && /Android/i.test(navigator.userAgent);

export function loadLink(): PhoneLink {
  try {
    return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(LINK) || '{}') };
  } catch {
    return DEFAULTS;
  }
}

export function saveLink(l: PhoneLink): void {
  const address = l.address.trim().replace(/\/+$/, '');
  localStorage.setItem(LINK, JSON.stringify({ ...l, address }));
  // The message-alert service reports new messages to the PC with these.
  if (onPhone()) void invoke('plugin:ultronvoice|set_link', { address, key: l.key }).catch(() => undefined);
}

let synced = false;
export const isSynced = (): boolean => !onPhone() || synced;

/** Prefix for Ultron API calls: '' on the PC, the PC's address on a synced phone. */
export const hub = (): string => (onPhone() && synced ? loadLink().address : '');

/** Is the PC reachable right now? Updates hub(). On sync, uploads queued chat. */
export async function checkLink(): Promise<boolean> {
  if (!onPhone()) return true;
  const { address, key } = loadLink();
  let ok = false;
  if (address && key) {
    try {
      const r = await fetch(`${address}/v1/ultron/phone`, {
        headers: { 'X-Ultron-Phone': key },
        signal: AbortSignal.timeout(3000),
      });
      ok = r.ok;
    } catch {
      ok = false;
    }
  }
  const was = synced;
  synced = ok;
  if (ok && !was) await flushQueue();
  return ok;
}

// ------------------------------------------------------------- shared history
export type HistoryEntry = { id: string; ts: number; role: 'user' | 'ultron'; text: string; from?: string };

function readQueue(): HistoryEntry[] {
  try {
    return JSON.parse(localStorage.getItem(QUEUE) || '[]');
  } catch {
    return [];
  }
}

async function postHistory(entries: HistoryEntry[], headers: Record<string, string>): Promise<boolean> {
  try {
    const r = await fetch(`${hub()}/v1/ultron/history`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...headers },
      body: JSON.stringify({ entries }),
    });
    return r.ok;
  } catch {
    return false;
  }
}

async function flushQueue(): Promise<void> {
  const q = readQueue();
  if (q.length && (await postHistory(q, authHeaders()))) localStorage.removeItem(QUEUE);
}

/** Store one exchange in the shared history (or queue it until the PC is back). */
export async function logTurn(user: string, reply: string): Promise<void> {
  const ts = Date.now() / 1000;
  const from = onPhone() ? 'phone' : 'pc';
  const id = () => `${from}-${crypto.randomUUID()}`;
  const entries: HistoryEntry[] = [
    { id: id(), ts, role: 'user', text: user, from },
    { id: id(), ts: ts + 0.001, role: 'ultron', text: reply, from },
  ];
  if (isSynced() && (await postHistory(entries, authHeaders()))) return;
  if (onPhone()) localStorage.setItem(QUEUE, JSON.stringify([...readQueue(), ...entries].slice(-400)));
}

export async function fetchHistory(limit = 30): Promise<HistoryEntry[]> {
  if (!isSynced()) return readQueue().slice(-limit);
  try {
    const r = await fetch(`${hub()}/v1/ultron/history?limit=${limit}`, { headers: authHeaders() });
    return r.ok ? ((await r.json()).entries as HistoryEntry[]) : [];
  } catch {
    return [];
  }
}

// ------------------------------------------------- Android speech in and out
// Android's WebView has no Web Speech API, so the app's VoicePlugin (Kotlin)
// uses the phone's own recognizer and text-to-speech.

/** Listen for one sentence. Resolves '' on silence or no match. */
export async function listenOnce(lang: string): Promise<string> {
  const r = await invoke<{ text?: string }>('plugin:ultronvoice|listen', { lang });
  return r?.text ?? '';
}

export async function speakNative(text: string, lang: string): Promise<void> {
  await invoke('plugin:ultronvoice|speak', { text, lang });
}

export function stopNative(): void {
  void invoke('plugin:ultronvoice|stop').catch(() => undefined);
}

// --------------------------------------------- calls, texts and WhatsApp on the phone
export type Contact = { name: string; number: string };
export type PhoneAction = { kind: 'call' | 'sms' | 'whatsapp'; name: string; number: string; message: string };

const VERBS: Array<[RegExp, PhoneAction['kind']]> = [
  [/^(?:please\s+)?(?:call|ring|dial|phone)\s+(.+)$/i, 'call'],
  [/^(?:please\s+)?(?:send\s+(?:a\s+)?)?(?:whats\s?app|wa)(?:\s+message)?(?:\s+to)?\s+(.+)$/i, 'whatsapp'],
  [/^(?:please\s+)?(?:send\s+(?:a\s+)?)?(?:text|sms|message)(?:\s+message)?(?:\s+to)?\s+(.+)$/i, 'sms'],
];
const DIGITS = /^(\+?[\d\s().-]{7,})(?:\s+(.*))?$/;

/** "WhatsApp mom saying I'll be late" -> who and what, using the phone's contacts. */
export function parsePhoneCommand(text: string, contacts: Contact[]): PhoneAction | string | null {
  const said = text.replace(/^\W*(?:hey\s+|ok\s+)?(?:ultron|optimus)\W*/i, '').trim().replace(/[.!?]+$/, '');
  for (const [re, kind] of VERBS) {
    const m = said.match(re);
    if (!m) continue;
    const rest = m[1].trim();
    let name = '';
    let number = '';
    let message = '';
    const d = rest.match(DIGITS);
    if (d) {
      number = d[1].replace(/[^\d+]/g, '');
      name = number;
      message = d[2] ?? '';
    } else {
      // The longest contact name the sentence starts with ("Ravi Kumar" before "Ravi").
      const lower = rest.toLowerCase();
      const hits = contacts
        .filter((c) => lower === c.name.toLowerCase() || lower.startsWith(c.name.toLowerCase() + ' '))
        .sort((a, b) => b.name.length - a.name.length);
      const first = contacts.filter((c) => c.name.toLowerCase().split(/\s+/)[0] === lower.split(/\s+/)[0]);
      const hit = hits[0] ?? (first.length === 1 ? first[0] : undefined);
      const word = rest.split(/\s+/)[0];
      if (!hit && first.length > 1) return `You have more than one ${word}: say the full name.`;
      if (!hit) return `I couldn't find ${word} in your contacts.`;
      name = hit.name;
      number = hit.number;
      message = hits[0] ? rest.slice(hit.name.length) : rest.split(/\s+/).slice(1).join(' ');
    }
    message = message.replace(/^\s*(?:saying|that|to say|and say|:)\s*/i, '').trim();
    if (kind !== 'call' && !message) return 'What should the message say?';
    return { kind, name, number, message };
  }
  return null;
}

export function confirmText(a: PhoneAction): string {
  if (a.kind === 'call') return `Call ${a.name}? Say yes to call, or cancel.`;
  const how = a.kind === 'sms' ? 'text' : 'WhatsApp';
  return `I'll ${how} ${a.name}: “${a.message}”. Say yes to send, or cancel.`;
}

let contactCache: Contact[] | null = null;
export async function phoneContacts(): Promise<Contact[]> {
  if (contactCache) return contactCache;
  const r = await invoke<{ contacts?: Contact[] }>('plugin:ultronvoice|contacts').catch(() => ({ contacts: [] as Contact[] }));
  contactCache = r.contacts ?? [];
  return contactCache;
}

/** Do it (after the user's yes). Returns what to say. */
export async function runPhoneAction(a: PhoneAction): Promise<string> {
  const args = a.kind === 'call' ? { number: a.number } : { number: a.number, message: a.message };
  try {
    const r = await invoke<{ said?: string }>(`plugin:ultronvoice|${a.kind}`, args);
    return r?.said ?? 'Done.';
  } catch (e) {
    return `That didn't work: ${String(e)}`;
  }
}

/** Is message-alert access on? open=true opens Android's setting for it. */
export async function messageAlerts(open: boolean): Promise<boolean> {
  const r = await invoke<{ on?: boolean }>('plugin:ultronvoice|alerts', { open }).catch(() => ({ on: false }));
  return !!r.on;
}

// ------------------------------------------------------------- always listen
// WakeService (Kotlin) hears the wake word while the app is closed and opens it.

/** start / stop / status of the background wake word; resolves whether it is on. */
export async function alwaysListen(op: 'start' | 'stop' | 'status', name = '', lang = ''): Promise<boolean> {
  const r = await invoke<{ on?: boolean }>('plugin:ultronvoice|wake', { op, name, lang });
  return !!r.on;
}

/** What was said after the wake word while the app was closed: '' none, ' ' just the wake word. */
export async function takeHeard(): Promise<string> {
  const r = await invoke<{ heard?: string }>('plugin:ultronvoice|wake', { op: 'take' }).catch(() => ({ heard: '' }));
  return r.heard ?? '';
}

/** Delete the chats kept on this phone (those not yet uploaded to the PC). */
export const clearLocalHistory = (): void => localStorage.removeItem(QUEUE);

export type PhonePerms = Record<'microphone' | 'phone' | 'sms' | 'contacts' | 'notifications' | 'phoneControl' | 'alerts' | 'always', boolean>;

/** This phone's permissions, or (grant) ask Android for one: microphone, phone, sms, contacts, notifications. */
export const phonePerms = (grant = ''): Promise<PhonePerms> =>
  invoke<PhonePerms>('plugin:ultronvoice|control', grant ? { op: 'grant', text: grant } : { op: 'perms' });

const NAME = 'ultron.phone.name';
/** The name Ultron answers to on this phone ('' = just Ultron). */
export const phoneName = (): string => localStorage.getItem(NAME) ?? '';
export const savePhoneName = (name: string): void => localStorage.setItem(NAME, name.trim());
