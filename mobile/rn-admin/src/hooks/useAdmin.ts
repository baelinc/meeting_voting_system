import { useState, useEffect, useRef, useCallback } from 'react';
import { io, Socket } from 'socket.io-client';

export interface DeviceInfo {
  device_id:        string;
  type:             string;
  seat:             number | null;
  ip:               string;
  firmware:         string;
  online:           boolean;
  last_seen_ago:    number;
  last_action:      string;
  last_action_time: string;
  registered_at:    string;
  button_log:       { action: string; time: string }[];
}

export interface ServerState {
  mode:               string;
  votes:              Record<string, string | null>;
  motion:             { mover?: any; seconder?: any };
  timer:              {
    active: boolean; running: boolean;
    total_seconds: number; remaining_seconds: number;
    donations: number; speaker_name: string;
  };
  members:            { district: string; seat: number; name: string }[];
  org_name:           string;
  president_district: string;
  timer_config:       { default_seconds: number; max_donations: number };
}

export interface ServerConfig {
  org_name:              string;
  president_district:    string;
  timer_default_seconds: number;
  timer_max_donations:   number;
  members:               Record<string, { seat: number }>;
  colors:                Record<string, string>;
}

export interface LogEntry { time: string; msg: string; color: string; }

type ConnStatus = 'disconnected' | 'connecting' | 'connected' | 'error';

const DEFAULT_STATE: ServerState = {
  mode: 'idle', votes: {}, motion: {},
  timer: { active:false, running:false, total_seconds:180,
           remaining_seconds:180, donations:0, speaker_name:'' },
  members: [], org_name: 'VOTING SYSTEM', president_district: '',
  timer_config: { default_seconds:180, max_donations:3 },
};

export function useAdmin(serverIp: string | null) {
  const [state,    setState]    = useState<ServerState>(DEFAULT_STATE);
  const [devices,  setDevices]  = useState<DeviceInfo[]>([]);
  const [config,   setConfig]   = useState<ServerConfig | null>(null);
  const [status,   setStatus]   = useState<ConnStatus>('disconnected');
  const [error,    setError]    = useState('');
  const [eventLog, setEventLog] = useState<LogEntry[]>([]);
  const [unreadLog,setUnreadLog]= useState(0);   // count since last time Log tab viewed
  const socketRef  = useRef<Socket | null>(null);

  const addLog = useCallback((msg: string, color = '#6b7589') => {
    const time = new Date().toLocaleTimeString('en-US', { hour12: false });
    setEventLog(prev => [{ time, msg, color }, ...prev].slice(0, 200));
    setUnreadLog(prev => prev + 1);
  }, []);

  const clearLog  = useCallback(() => { setEventLog([]);  setUnreadLog(0); }, []);
  const markLogRead = useCallback(() => setUnreadLog(0), []);

  const baseUrl = serverIp ? `http://${serverIp}:5000` : null;

  const post = useCallback(async (path: string, body?: object) => {
    if (!baseUrl) return null;
    try {
      const r = await fetch(`${baseUrl}${path}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body || {}),
        signal: AbortSignal.timeout(3000),
      });
      return await r.json();
    } catch { return null; }
  }, [baseUrl]);

  const get = useCallback(async (path: string) => {
    if (!baseUrl) return null;
    try {
      const r = await fetch(`${baseUrl}${path}`, { signal: AbortSignal.timeout(4000) });
      return await r.json();
    } catch { return null; }
  }, [baseUrl]);

  // ── Refresh all data from server ─────────────────────────────────
  const refreshAll = useCallback(async () => {
    if (!baseUrl) return;
    const [s, d, c] = await Promise.all([
      fetch(`${baseUrl}/api/state`,   { signal: AbortSignal.timeout(4000) }).then(r=>r.json()).catch(()=>null),
      fetch(`${baseUrl}/api/devices`, { signal: AbortSignal.timeout(4000) }).then(r=>r.json()).catch(()=>null),
      fetch(`${baseUrl}/api/config`,  { signal: AbortSignal.timeout(4000) }).then(r=>r.json()).catch(()=>null),
    ]);
    if (s) setState(s);
    if (d) setDevices(d);
    if (c) setConfig(c);
    addLog('↻ Refreshed from server', '#6b7589');
  }, [baseUrl, addLog]);

  // ── Connect ───────────────────────────────────────────────────────
  const connect = useCallback((ip: string) => {
    socketRef.current?.disconnect();
    setStatus('connecting');
    setError('');

    const url = `http://${ip}:5000`;

    // Initial fetches
    fetch(`${url}/api/state`,   { signal: AbortSignal.timeout(4000) }).then(r=>r.json()).then(setState).catch(()=>{});
    fetch(`${url}/api/devices`, { signal: AbortSignal.timeout(4000) }).then(r=>r.json()).then(setDevices).catch(()=>{});
    fetch(`${url}/api/config`,  { signal: AbortSignal.timeout(4000) }).then(r=>r.json()).then(setConfig).catch(()=>{});

    const sock = io(url, {
      transports: ['websocket', 'polling'],
      timeout: 5000, reconnection: true, reconnectionDelay: 2000,
    });

    sock.on('connect',       () => { setStatus('connected'); setError(''); addLog('Connected to server', '#1fbe5a'); });
    sock.on('disconnect',    () => { setStatus('disconnected'); addLog('Disconnected', '#e63b3b'); });
    sock.on('connect_error', () => { setStatus('error'); setError(`Cannot reach ${ip}:5000`); });

    sock.on('state_update', (d: ServerState) => {
      setState(prev => {
        if (prev.mode !== d.mode) {
          const labels: Record<string,string> = {
            idle:'STANDBY', motion:'MOTION MODE', vote:'VOTE IN PROGRESS', timer:'PUBLIC COMMENT'
          };
          addLog(`Mode → ${labels[d.mode] || d.mode.toUpperCase()}`,
                 d.mode==='idle' ? '#6b7589' : d.mode==='motion' ? '#f0a000'
                 : d.mode==='vote' ? '#3a7ef5' : '#22d3ee');
        }
        // Log vote changes
        if (d.mode === 'vote') {
          Object.entries(d.votes).forEach(([seat, vote]) => {
            const prevVote = prev.votes[seat];
            if (vote && vote !== prevVote) {
              const vc = vote==='for' ? '#1fbe5a' : vote==='against' ? '#e63b3b' : '#4a5568';
              addLog(`Seat ${seat} voted ${vote.toUpperCase()}`, vc);
            }
          });
        }
        return d;
      });
    });

    sock.on('devices_update', (d: DeviceInfo[]) => {
      setDevices(prev => {
        d.forEach(dev => {
          const old = prev.find(p => p.device_id === dev.device_id);
          if (!old && dev.online) {
            addLog(`${deviceLabel(dev)} connected`, '#1fbe5a');
          } else if (old && old.online !== dev.online) {
            addLog(`${deviceLabel(dev)} went ${dev.online ? 'ONLINE' : 'OFFLINE'}`,
                   dev.online ? '#1fbe5a' : '#e63b3b');
          }
        });
        return d;
      });
    });

    socketRef.current = sock;
  }, [addLog]);

  useEffect(() => {
    if (serverIp) connect(serverIp);
    return () => { socketRef.current?.disconnect(); };
  }, [serverIp, connect]);

  // ── API actions ───────────────────────────────────────────────────
  const doMotion      = () => { addLog('→ MOTION MODE',          '#f0a000'); return post('/api/secretary/motion'); };
  const doVote        = () => { addLog('→ START VOTE',           '#3a7ef5'); return post('/api/secretary/vote');   };
  const doClear       = () => { addLog('→ CLEAR ALL',            '#e63b3b'); return post('/api/secretary/clear');  };
  const timerActivate = (mult=1, spk='') => { addLog(`→ TIMER ACTIVATE ×${mult}`, '#22d3ee'); return post('/api/timer/activate', { multiplier:mult, speaker_name:spk }); };
  const timerStart    = () => { addLog('→ TIMER START',          '#22d3ee'); return post('/api/timer/start');      };
  const timerStop     = () => { addLog('→ TIMER PAUSE',          '#f0a000'); return post('/api/timer/stop');       };
  const timerDonate   = () => { addLog('→ DONATE TIME',          '#22d3ee'); return post('/api/timer/donate');     };
  const timerEnd      = () => { addLog('→ TIMER END',            '#e63b3b'); return post('/api/timer/end');        };
  const timerOverride = (secs: number) => { addLog(`→ OVERRIDE ${fmtTime(secs)}`, '#22d3ee'); return post('/api/timer/override', { seconds:secs }); };
  const setSpeaker    = (name: string) => { addLog(`→ Speaker: "${name}"`, '#22d3ee'); return post('/api/timer/set_speaker', { speaker_name:name }); };

  const saveOrgName  = (name: string, pres: string) => {
    addLog(`Config: org="${name}" president=Seat${pres||'none'}`, '#d4a843');
    return post('/api/config/org', { org_name:name, president_district:pres });
  };
  const saveTimerCfg = (secs: number, maxDon: number) => {
    addLog(`Config: timer=${fmtTime(secs)} max_donations=${maxDon}`, '#d4a843');
    return post('/api/config/timer', { timer_default_seconds:secs, timer_max_donations:maxDon });
  };

  const refreshConfig = async () => {
    const c = await get('/api/config');
    if (c) setConfig(c);
    return c;
  };

  return {
    state, devices, config, status, error,
    eventLog, unreadLog, clearLog, markLogRead,
    connect, refreshAll, refreshConfig,
    doMotion, doVote, doClear,
    timerActivate, timerStart, timerStop, timerDonate, timerEnd, timerOverride, setSpeaker,
    saveOrgName, saveTimerCfg,
  };
}

function deviceLabel(d: DeviceInfo) {
  if (d.type === 'chair') return 'Chair (Seat 3)';
  if (d.type === 'timer') return 'Timer Keeper';
  if (d.type === 'seat')  return `Seat ${d.seat}`;
  return d.device_id.substring(0, 12);
}

function fmtTime(s: number) {
  s = Math.max(0, Math.floor(s));
  return `${Math.floor(s/60)}:${(s%60).toString().padStart(2,'0')}`;
}
