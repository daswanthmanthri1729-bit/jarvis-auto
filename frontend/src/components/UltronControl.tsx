// The app's control screens: Keys, Permissions and Chats (History).
// Everything is saved on this PC by Ultron's own server; keys are never shown back,
// only their last 4 characters.
import { useCallback, useEffect, useMemo, useState } from 'react';
import { X } from 'lucide-react';
import { authHeaders } from '../lib/api';
import { alwaysListen, clearLocalHistory, fetchHistory, hub, loadLink, messageAlerts, onPhone, phoneName, phonePerms, saveLink, type HistoryEntry, type PhonePerms } from '../lib/phone';
import { openControlSettings } from '../lib/phoneControl';

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  if (onPhone() && !hub()) throw new Error('Your PC is not linked. Link it in Settings > Phone, then try again.');
  const r = await fetch(hub() + path, {
    method,
    headers: authHeaders(body === undefined ? {} : { 'Content-Type': 'application/json' }),
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.detail === 'Only from this PC' ? 'This works only in the app on your PC.' : d.detail || `Error ${r.status}`);
  return d as T;
}

function Drawer({ title, wide, onClose, children }: { title: string; wide?: boolean; onClose: () => void; children: React.ReactNode }) {
  return (
    <div className="jv-scrim" onClick={onClose}>
      <aside className={`jv-drawer ${wide ? 'jv-actions' : ''}`} role="dialog" aria-label={title} onClick={(e) => e.stopPropagation()}>
        <div className="jv-drawer-head">
          <h2>{title}</h2>
          <button className="jv-icon" onClick={onClose} aria-label={`Close ${title}`}>
            <X size={18} />
          </button>
        </div>
        {children}
      </aside>
    </div>
  );
}

// ------------------------------------------------------------------------- Keys
type KeyRow = { name: string; label: string; hint: string; use?: string; now?: boolean };
type KeysState = { provider: string; brains: (KeyRow & { id: string })[]; others: KeyRow[] };

function KeyInput({ row, onSave }: { row: KeyRow; onSave: (name: string, value: string) => Promise<void> }) {
  const [value, setValue] = useState('');
  const [busy, setBusy] = useState(false);
  const save = async (v: string) => {
    setBusy(true);
    try {
      await onSave(row.name, v);
      setValue('');
    } finally {
      setBusy(false);
    }
  };
  return (
    <label>
      <span>
        {row.label} {row.hint ? <small className="jv-ok">saved {row.hint}</small> : <small>not set</small>}
        {row.use && <small> · {row.use}</small>}
      </span>
      <span className="jv-keyrow">
        <input
          type={row.name.endsWith('_URL') || row.name === 'GMAIL_ADDRESS' ? 'text' : 'password'}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder={row.hint ? 'Paste to replace' : 'Paste here'}
          autoComplete="off"
          spellCheck={false}
        />
        <button className="jv-reset" disabled={busy || !value.trim()} onClick={() => void save(value)}>
          Save
        </button>
        {row.hint && (
          <button className="jv-reset" disabled={busy} onClick={() => void save('')} aria-label={`Remove ${row.label}`}>
            Remove
          </button>
        )}
      </span>
    </label>
  );
}

/** On the phone: its own brain key, used when the PC is out of reach. PC keys stay on the PC. */
function PhoneKeysDrawer({ onClose }: { onClose: () => void }) {
  const [link, setLink] = useState(loadLink);
  const [msg, setMsg] = useState('');
  const set = (k: 'cloudBase' | 'cloudKey' | 'cloudModel') => (e: { target: { value: string } }) => setLink({ ...link, [k]: e.target.value });
  return (
    <Drawer title="API keys" onClose={onClose}>
      <p className="jv-hint">
        This phone's brain key, saved only on this phone. When your PC is linked, Ultron uses the PC's brain and keys;
        change those in the app on your PC.
      </p>
      {msg && <p className="jv-hint jv-msg" role="status">{msg}</p>}
      <fieldset>
        <legend>Brain (online)</legend>
        <label>
          Endpoint
          <input value={link.cloudBase} onChange={set('cloudBase')} />
        </label>
        <label>
          Key
          <input type="password" autoComplete="off" value={link.cloudKey} onChange={set('cloudKey')} placeholder="sk-or-..." />
        </label>
        <label>
          Model
          <input value={link.cloudModel} onChange={set('cloudModel')} />
        </label>
        <button className="jv-reset" onClick={() => (saveLink(link), setMsg(link.cloudKey ? 'Key saved on this phone.' : 'Key removed.'))}>
          Save
        </button>
      </fieldset>
    </Drawer>
  );
}

export function KeysDrawer({ onClose }: { onClose: () => void }) {
  return onPhone() ? <PhoneKeysDrawer onClose={onClose} /> : <PcKeysDrawer onClose={onClose} />;
}

function PcKeysDrawer({ onClose }: { onClose: () => void }) {
  const [state, setState] = useState<KeysState | null>(null);
  const [msg, setMsg] = useState('');
  useEffect(() => {
    call<KeysState>('/v1/ultron/keys').then(setState, (e) => setMsg(e.message));
  }, []);
  const save = useCallback(async (body: Record<string, string>, done: string) => {
    try {
      setState(await call<KeysState>('/v1/ultron/keys', 'POST', body));
      setMsg(done);
    } catch (e) {
      setMsg((e as Error).message);
      throw e;
    }
  }, []);
  const brain = state?.brains.find((b) => b.id === state.provider);
  return (
    <Drawer title="API keys" onClose={onClose}>
      <p className="jv-hint">Saved only on this PC, in your .openjarvis folder. Never paste a key into a chat.</p>
      {msg && <p className="jv-hint jv-msg" role="status">{msg}</p>}
      {state && (
        <>
          <fieldset>
            <legend>Brain (online)</legend>
            <label>
              Which brain answers you
              <select
                value={state.provider}
                onChange={(e) => void save({ provider: e.target.value }, 'Brain changed. It works from your next question.').catch(() => undefined)}
              >
                <option value="">Default (OmniRoute, free combo)</option>
                {state.brains.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.label}
                    {b.hint ? '' : ' (needs its key)'}
                  </option>
                ))}
              </select>
            </label>
            {brain && <KeyInput row={brain} onSave={(name, value) => save({ name, value }, value ? 'Key saved. It works from your next question.' : 'Key removed.')} />}
            {brain && !brain.hint && <p className="jv-hint">Paste the {brain.label} key above, or Ultron can't answer with this brain.</p>}
          </fieldset>
          <fieldset>
            <legend>Other services (optional)</legend>
            {state.others.map((row) => (
              <KeyInput
                key={row.name}
                row={row}
                onSave={(name, value) =>
                  save({ name, value }, !value ? 'Removed.' : row.now ? 'Saved.' : 'Saved. Quit Ultron from the tray and start it again to use it.')
                }
              />
            ))}
          </fieldset>
          <p className="jv-hint">
            Zerodha (real money) keys stay in the trading folder’s .env on purpose; see LAPTOP.md section 3.
          </p>
        </>
      )}
    </Drawer>
  );
}

// ------------------------------------------------------------------ Permissions
type Group = { id: string; label: string; on: boolean; ask: boolean };
type PermsState = { groups: Group[]; always_ask: string };

const PHONE_PERMS: Array<[keyof PhonePerms, string, string]> = [
  ['microphone', 'Microphone', 'Hear you.'],
  ['contacts', 'Contacts', 'Find who to call or text by name.'],
  ['phone', 'Phone calls', 'Call when you say yes.'],
  ['sms', 'Text messages', 'Send texts when you say yes.'],
  ['notifications', 'Notifications', 'Show "Ultron is listening" and "Ultron heard you".'],
  ['alerts', 'Message alerts', 'Say who sent a new WhatsApp, text or missed call.'],
  ['phoneControl', 'Phone control', 'Open apps, tap, type and scroll for you.'],
  ['always', 'Always listen', 'Hear its name while the app is closed.'],
];

/** On the phone: Android's permissions for Ultron, each with a button to turn it on. */
function PhonePermissionsDrawer({ onClose }: { onClose: () => void }) {
  const [perms, setPerms] = useState<PhonePerms | null>(null);
  const [msg, setMsg] = useState('');
  const refresh = useCallback(() => phonePerms().then(setPerms, (e) => setMsg(String(e))), []);
  useEffect(() => {
    void refresh();
    const back = () => document.visibilityState === 'visible' && void refresh(); // after Android's settings screen
    document.addEventListener('visibilitychange', back);
    return () => document.removeEventListener('visibilitychange', back);
  }, [refresh]);
  const turnOn = (k: keyof PhonePerms) => {
    if (k === 'alerts') return void messageAlerts(true);
    if (k === 'phoneControl') return void openControlSettings();
    if (k === 'always') return void alwaysListen('start', phoneName() || 'Ultron').then(refresh, (e) => setMsg(String(e)));
    void phonePerms(k).then(setPerms, (e) => setMsg(String(e)));
  };
  return (
    <Drawer title="Permissions" onClose={onClose}>
      <p className="jv-hint">What Ultron may use on this phone. Calls, texts and WhatsApp still ask for your spoken yes every time.</p>
      {msg && <p className="jv-hint jv-msg" role="status">{msg}</p>}
      <ul className="jv-actions">
        {PHONE_PERMS.map(([k, label, why]) => (
          <li key={k} className="jv-keyrow">
            <span>
              <b>{label}</b>: {why}
            </span>
            {perms?.[k] ? (
              <span aria-label={`${label} on`}>On</span>
            ) : (
              <button className="jv-reset" onClick={() => turnOn(k)}>
                Turn on
              </button>
            )}
          </li>
        ))}
      </ul>
    </Drawer>
  );
}

export function PermissionsDrawer({ onClose }: { onClose: () => void }) {
  return onPhone() ? <PhonePermissionsDrawer onClose={onClose} /> : <PcPermissionsDrawer onClose={onClose} />;
}

function PcPermissionsDrawer({ onClose }: { onClose: () => void }) {
  const [state, setState] = useState<PermsState | null>(null);
  const [msg, setMsg] = useState('');
  useEffect(() => {
    call<PermsState>('/v1/ultron/permissions').then(setState, (e) => setMsg(e.message));
  }, []);
  const set = (body: Record<string, unknown>) =>
    call<PermsState>('/v1/ultron/permissions', 'POST', body).then(
      (s) => (setState(s), setMsg('')),
      (e) => setMsg(e.message),
    );
  return (
    <Drawer title="Permissions" wide onClose={onClose}>
      <p className="jv-hint">What Ultron may do by itself. Off: it says it isn't allowed. “Ask first”: it asks for your yes before risky steps.</p>
      {msg && <p className="jv-hint jv-msg" role="status">{msg}</p>}
      {state && (
        <>
          <div className="jv-keyrow">
            <button className="jv-reset" onClick={() => void set({ all: true })}>
              Allow everything, don’t ask
            </button>
            <button className="jv-reset" onClick={() => void set({ reset: true })}>
              Allow everything, ask first
            </button>
          </div>
          <ol className="jv-perms">
            {state.groups.map((g) => (
              <li key={g.id} className={g.on ? '' : 'jv-off'}>
                <label className="jv-check">
                  <input type="checkbox" checked={g.on} onChange={(e) => void set({ group: g.id, on: e.target.checked })} />
                  {g.label}
                </label>
                <label className="jv-check jv-askfirst">
                  <input type="checkbox" checked={g.ask} disabled={!g.on} onChange={(e) => void set({ group: g.id, ask: e.target.checked })} />
                  Ask first
                </label>
              </li>
            ))}
          </ol>
          <p className="jv-hint">{state.always_ask}</p>
        </>
      )}
    </Drawer>
  );
}

// ------------------------------------------------------------------------ Chats
export function ChatsDrawer({ onClose }: { onClose: () => void }) {
  const [entries, setEntries] = useState<HistoryEntry[] | null>(null);
  const [q, setQ] = useState('');
  const [msg, setMsg] = useState('');
  const [sure, setSure] = useState(false);
  const local = onPhone() && !hub(); // phone without its PC: the chats kept on the phone
  useEffect(() => {
    if (local) return void fetchHistory(500).then(setEntries);
    call<{ entries: HistoryEntry[] }>('/v1/ultron/history?limit=500').then(
      (d) => setEntries(d.entries),
      (e) => (setMsg(e.message), setEntries([])),
    );
  }, [local]);
  const days = useMemo(() => {
    const words = q.trim().toLowerCase();
    const out = new Map<string, HistoryEntry[]>();
    for (const e of entries ?? []) {
      if (words && !e.text.toLowerCase().includes(words)) continue;
      const day = new Date(e.ts * 1000).toLocaleDateString([], { weekday: 'long', day: 'numeric', month: 'long' });
      out.set(day, [...(out.get(day) ?? []), e]);
    }
    return [...out].reverse(); // newest day first, each day read top to bottom
  }, [entries, q]);
  const clear = () =>
    (local ? Promise.resolve(clearLocalHistory()) : call('/v1/ultron/history', 'DELETE')).then(
      () => (setEntries([]), setSure(false), setMsg('All chats deleted.')),
      (e) => setMsg(e.message),
    );
  return (
    <Drawer title="Chats" wide onClose={onClose}>
      <p className="jv-hint">Everything you said to Ultron and what it answered, typed or by voice, newest day first. {local ? 'Saved on this phone; they move to your PC when you link it.' : 'Saved on this PC.'}</p>
      <label>
        Search
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Words in a chat" />
      </label>
      {msg && <p className="jv-hint jv-msg" role="status">{msg}</p>}
      {entries && !days.length && <p className="jv-hint">{q ? 'No chat has those words.' : 'No chats yet.'}</p>}
      {days.map(([day, list]) => (
        <section key={day} className="jv-day">
          <h3>{day}</h3>
          <ol>
            {list.map((e) => (
              <li key={e.id} className={e.role === 'user' ? 'jv-you' : ''}>
                <div>
                  <b>{e.role === 'user' ? 'You' : 'Ultron'}</b>
                  <time>
                    {new Date(e.ts * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    {e.id.startsWith('voice-') ? ' · voice' : e.from === 'phone' ? ' · phone' : ''}
                  </time>
                </div>
                <span>{e.text}</span>
              </li>
            ))}
          </ol>
        </section>
      ))}
      {!!entries?.length &&
        (sure ? (
          <div className="jv-keyrow">
            <button className="jv-reset" onClick={() => void clear()}>
              Yes, delete all chats
            </button>
            <button className="jv-reset" onClick={() => setSure(false)}>
              Keep them
            </button>
          </div>
        ) : (
          <button className="jv-reset" onClick={() => setSure(true)}>
            Delete all chats…
          </button>
        ))}
    </Drawer>
  );
}
