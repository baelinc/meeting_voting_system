// useServer.ts
// Manages connection to the DisplayNative server over WiFi.
// Polls /api/state on connect, then updates via SocketIO state_update events.

import { useState, useEffect, useRef, useCallback } from 'react';
import { io, Socket } from 'socket.io-client';

export interface Member {
  district: string;
  seat:     number;
  name:     string;
}

export interface Motion {
  mover?:    { district: string; name: string } | null;
  seconder?: { district: string; name: string } | null;
}

export interface TimerState {
  active:             boolean;
  running:            boolean;
  total_seconds:      number;
  remaining_seconds:  number;
  donations:          number;
  speaker_name:       string;
}

export interface ServerState {
  mode:               string;
  votes:              Record<string, string | null>;
  motion:             Motion;
  timer:              TimerState;
  members:            Member[];
  org_name:           string;
  president_district: string;
  timer_config:       { default_seconds: number; max_donations: number };
}

const DEFAULT_STATE: ServerState = {
  mode:               'idle',
  votes:              {},
  motion:             {},
  timer:              { active: false, running: false, total_seconds: 180,
                        remaining_seconds: 180, donations: 0, speaker_name: '' },
  members:            [],
  org_name:           'VOTING SYSTEM',
  president_district: '',
  timer_config:       { default_seconds: 180, max_donations: 3 },
};

type ConnStatus = 'disconnected' | 'connecting' | 'connected' | 'error';

export function useServer(serverIp: string | null) {
  const [state,    setState]    = useState<ServerState>(DEFAULT_STATE);
  const [status,   setStatus]   = useState<ConnStatus>('disconnected');
  const [errorMsg, setErrorMsg] = useState('');
  const socketRef  = useRef<Socket | null>(null);

  const connect = useCallback((ip: string) => {
    // Clean up existing connection
    socketRef.current?.disconnect();

    setStatus('connecting');
    setErrorMsg('');

    const url = `http://${ip}:5000`;

    // Fetch initial state via HTTP
    fetch(`${url}/api/state`, { signal: AbortSignal.timeout(4000) })
      .then(r => r.json())
      .then(data => setState(data))
      .catch(() => {});

    // Connect SocketIO for live updates
    const sock = io(url, {
      transports:        ['websocket', 'polling'],
      timeout:           5000,
      reconnection:      true,
      reconnectionDelay: 2000,
    });

    sock.on('connect', () => {
      setStatus('connected');
      setErrorMsg('');
    });

    sock.on('disconnect', () => setStatus('disconnected'));

    sock.on('connect_error', (e) => {
      setStatus('error');
      setErrorMsg(`Cannot reach server at ${ip}:5000`);
    });

    sock.on('state_update', (data: ServerState) => {
      setState(data);
    });

    socketRef.current = sock;
  }, []);

  useEffect(() => {
    if (serverIp) connect(serverIp);
    return () => { socketRef.current?.disconnect(); };
  }, [serverIp, connect]);

  // ── API calls ──────────────────────────────────────────────────────
  const post = useCallback(async (path: string, body?: object) => {
    if (!serverIp) return null;
    try {
      const r = await fetch(`http://${serverIp}:5000${path}`, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify(body || {}),
        signal:  AbortSignal.timeout(3000),
      });
      return await r.json();
    } catch {
      return null;
    }
  }, [serverIp]);

  const castVote = useCallback((seat: string, button: 'for' | 'against' | 'abstain') =>
    post('/api/button', { seat, button }), [post]);

  const doMotion = useCallback(() => post('/api/secretary/motion'), [post]);
  const doVote   = useCallback(() => post('/api/secretary/vote'),   [post]);
  const doClear  = useCallback(() => post('/api/secretary/clear'),  [post]);

  const timerActivate = useCallback((mult = 1, speaker = '') =>
    post('/api/timer/activate', { multiplier: mult, speaker_name: speaker }), [post]);
  const timerStart    = useCallback(() => post('/api/timer/start'),   [post]);
  const timerStop     = useCallback(() => post('/api/timer/stop'),    [post]);
  const timerDonate   = useCallback(() => post('/api/timer/donate'),  [post]);
  const timerEnd      = useCallback(() => post('/api/timer/end'),     [post]);
  const timerOverride = useCallback((seconds: number) =>
    post('/api/timer/override', { seconds }), [post]);

  return {
    state, status, errorMsg, connect,
    castVote,
    doMotion, doVote, doClear,
    timerActivate, timerStart, timerStop, timerDonate, timerEnd, timerOverride,
  };
}
