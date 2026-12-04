import React, { useCallback } from 'react';
import {
  View, Text, ScrollView, StyleSheet, RefreshControl,
  TouchableOpacity, Alert,
} from 'react-native';
import { C, MODE_COLOR, MODE_LABEL, DEVICE_COLOR } from '../theme';
import { StatCard, SectionHeader, StatusBadge } from '../components/ui';
import type { ServerState, DeviceInfo } from '../hooks/useAdmin';

function fmtTime(s: number) {
  s = Math.max(0, Math.floor(s));
  return `${Math.floor(s/60)}:${(s%60).toString().padStart(2,'0')}`;
}

function deviceLabel(d: DeviceInfo) {
  if (d.type === 'chair') return '⚑ Chair (Seat 3)';
  if (d.type === 'timer') return '⏱ Timer Keeper';
  if (d.type === 'seat')  return `Seat ${d.seat}`;
  return d.device_id.substring(0, 12);
}

// ── Context-aware quick action bar ───────────────────────────────
// Shows the most useful 1-2 actions for the current meeting state.
interface QuickAction {
  label:   string;
  color:   string;
  outline?: boolean;
  onPress: () => void;
}

function getQuickActions(
  mode: string,
  timer: any,
  onMotion:  () => void,
  onVote:    () => void,
  onClear:   () => void,
  onStart:   () => void,
  onStop:    () => void,
  onEnd:     () => void,
  onActivate:() => void,
): QuickAction[] {
  switch (mode) {
    case 'idle':
      return [
        { label: '⚑  CALL MOTION',   color: C.motion, onPress: onMotion },
        { label: '⏱  START TIMER',    color: C.timer,  onPress: onActivate, outline: true },
      ];
    case 'motion':
      return [
        { label: '✓  START VOTE',     color: C.vote,    onPress: onVote },
        { label: '✕  CANCEL MOTION',  color: C.against, onPress: onClear, outline: true },
      ];
    case 'vote':
      return [
        { label: '✕  CLEAR ALL',      color: C.against, onPress: onClear },
      ];
    case 'timer':
      if (timer?.running) {
        return [
          { label: '⏸  PAUSE TIMER',  color: C.motion, onPress: onStop },
          { label: '✕  END TIMER',     color: C.against, onPress: onEnd, outline: true },
        ];
      } else {
        return [
          { label: '▶  RESUME TIMER', color: C.for,    onPress: onStart },
          { label: '✕  END TIMER',    color: C.against, onPress: onEnd, outline: true },
        ];
      }
    default:
      return [];
  }
}

interface Props {
  state:      ServerState;
  devices:    DeviceInfo[];
  refreshing: boolean;
  onRefresh:  () => void;
  onMotion:   () => void;
  onVote:     () => void;
  onClear:    () => void;
  onTimerStart:    () => void;
  onTimerStop:     () => void;
  onTimerEnd:      () => void;
  onTimerActivate: () => void;
}

export default function DashboardTab({
  state, devices, refreshing, onRefresh,
  onMotion, onVote, onClear,
  onTimerStart, onTimerStop, onTimerEnd, onTimerActivate,
}: Props) {
  const mode      = state.mode;
  const modeColor = MODE_COLOR[mode] || C.sub;
  const votes     = state.votes;
  const timer     = state.timer;
  const online    = devices.filter(d => d.online).length;
  const offline   = devices.filter(d => !d.online).length;

  const tally = { for: 0, against: 0, abstain: 0 };
  Object.values(votes).forEach(v => { if (v && v in tally) tally[v as keyof typeof tally]++; });
  const totalVoted = tally.for + tally.against + tally.abstain;

  const sorted = [...devices].sort((a, b) => {
    if (a.online !== b.online) return a.online ? -1 : 1;
    const order: Record<string,number> = { chair:0, seat:1, timer:2 };
    return (order[a.type]??9) - (order[b.type]??9);
  });

  const quickActions = getQuickActions(
    mode, timer,
    onMotion,
    onVote,
    () => Alert.alert('Clear Everything?',
      'This will end the current motion, vote, and timer.',
      [{ text:'Cancel', style:'cancel' }, { text:'Clear', style:'destructive', onPress: onClear }]),
    onTimerStart,
    onTimerStop,
    () => Alert.alert('End Timer?', 'Return to standby.',
      [{ text:'Cancel', style:'cancel' }, { text:'End', style:'destructive', onPress: onTimerEnd }]),
    onTimerActivate,
  );

  return (
    <ScrollView
      style={s.root}
      contentContainerStyle={s.scroll}
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          onRefresh={onRefresh}
          tintColor={C.accent}
          colors={[C.accent]}
          progressBackgroundColor={C.panel}
        />
      }
    >
      {/* Mode banner */}
      <View style={[s.modeBanner, { borderColor: modeColor, backgroundColor: `${modeColor}18` }]}>
        <View style={[s.modeDot, { backgroundColor: modeColor }]} />
        <Text style={[s.modeTxt, { color: modeColor }]}>
          {MODE_LABEL[mode] || mode.toUpperCase()}
        </Text>
        <Text style={s.orgTxt}>{state.org_name}</Text>
      </View>

      {/* ── QUICK ACTIONS ── */}
      {quickActions.length > 0 && (
        <View style={s.quickRow}>
          {quickActions.map((qa, i) => (
            <TouchableOpacity
              key={i}
              style={[
                s.quickBtn,
                qa.outline
                  ? { backgroundColor: 'transparent', borderColor: qa.color, borderWidth: 1 }
                  : { backgroundColor: qa.color },
                quickActions.length === 1 && { flex: 1 },
              ]}
              onPress={qa.onPress}
              activeOpacity={0.75}
            >
              <Text style={[s.quickBtnTxt, qa.outline && { color: qa.color }]}>
                {qa.label}
              </Text>
            </TouchableOpacity>
          ))}
        </View>
      )}

      {/* Stats row */}
      <View style={s.statsRow}>
        <StatCard label="Online"  value={online}  color={online  > 0 ? C.for     : C.sub} />
        <StatCard label="Offline" value={offline} color={offline > 0 ? C.against : C.sub} />
        <StatCard label="Voted"   value={`${totalVoted}/5`}
                  color={mode === 'vote' ? C.vote : C.sub} />
      </View>

      {/* Vote tally */}
      {mode === 'vote' && (
        <>
          <SectionHeader title="Vote Tally" />
          <View style={s.tallyRow}>
            {(['for','against','abstain'] as const).map(v => (
              <View key={v} style={[s.tallyCard,
                { borderColor: v==='for' ? C.for : v==='against' ? C.against : C.abstain }]}>
                <Text style={[s.tallyNum,
                  { color: v==='for' ? C.for : v==='against' ? C.against : C.sub }]}>
                  {tally[v]}
                </Text>
                <Text style={s.tallyLbl}>{v.toUpperCase()}</Text>
              </View>
            ))}
          </View>
          {/* Per-seat breakdown */}
          <View style={s.seatGrid}>
            {state.members.map(m => {
              const v  = votes[m.district];
              const vc = v === 'for' ? C.for : v === 'against' ? C.against
                       : v === 'abstain' ? C.sub : C.dim;
              return (
                <View key={m.district} style={[s.seatChip, { borderColor: vc }]}>
                  <Text style={s.seatChipName}>{m.name || `Seat ${m.district}`}</Text>
                  <Text style={[s.seatChipVote, { color: vc }]}>
                    {v ? v.toUpperCase() : '—'}
                  </Text>
                </View>
              );
            })}
          </View>
        </>
      )}

      {/* Motion status */}
      {mode === 'motion' && (
        <>
          <SectionHeader title="Motion Status" />
          <View style={s.motionCard}>
            {[
              { role:'MOTION', data: state.motion?.mover,    bg: C.motion, fg: '#000' },
              { role:'SECOND', data: state.motion?.seconder, bg: C.bg,    fg: C.motion },
            ].map(({ role, data, bg, fg }) => (
              <View key={role} style={[s.motionRow, role==='SECOND' && { borderTopWidth:1, borderColor:C.border }]}>
                <View style={[s.motionFlag, { backgroundColor: bg,
                  ...(role==='SECOND' ? { borderWidth:1, borderColor:C.motion } : {}) }]}>
                  <Text style={{ color:fg, fontWeight:'800', fontSize:11 }}>{role}</Text>
                </View>
                <Text style={s.motionName}>
                  {data ? `${data.name} · Seat ${data.district}` : `Awaiting ${role.toLowerCase()}…`}
                </Text>
                {data && <Text style={{ color: C.motion, fontSize:18 }}>✓</Text>}
              </View>
            ))}
          </View>
        </>
      )}

      {/* Timer */}
      {mode === 'timer' && timer.active && (
        <>
          <SectionHeader title="Public Comment Timer" />
          <View style={[s.timerCard, { borderColor: timer.running ? C.timer : C.sub }]}>
            {timer.speaker_name ? (
              <Text style={s.timerSpeaker}>{timer.speaker_name}</Text>
            ) : null}
            <Text style={[s.timerClock, {
              color: timer.remaining_seconds <= 0 ? C.against
                     : timer.running ? C.timer : C.sub
            }]}>
              {fmtTime(timer.remaining_seconds)}
            </Text>
            <View style={s.pbTrack}>
              <View style={[s.pbBar, {
                width: `${Math.round((timer.remaining_seconds/(timer.total_seconds||1))*100)}%` as any,
                backgroundColor: timer.remaining_seconds/timer.total_seconds < 0.15
                  ? C.against : C.timer,
              }]} />
            </View>
            <View style={s.timerMeta}>
              <Text style={s.timerStatus}>
                {timer.running ? '▶ Running' : '⏸ Paused'}
              </Text>
              {timer.donations > 0 && (
                <Text style={s.timerStatus}>+{timer.donations} donations</Text>
              )}
              <Text style={s.timerStatus}>Total: {fmtTime(timer.total_seconds)}</Text>
            </View>
          </View>
        </>
      )}

      {/* Device list */}
      <SectionHeader title="Connected Devices"
        sub={`${online} online · ${offline} offline · pull down to refresh`} />
      {sorted.map(d => (
        <View key={d.device_id} style={[s.deviceRow, !d.online && s.deviceOffline]}>
          <View style={[s.devicePip, { backgroundColor: DEVICE_COLOR[d.type] || C.sub }]} />
          <View style={s.deviceInfo}>
            <Text style={s.deviceName}>{deviceLabel(d)}</Text>
            <Text style={s.deviceSub}>
              {d.ip !== 'ESPNow' ? `${d.ip}  ·  ` : 'ESPNow  ·  '}
              {d.last_action !== '—' ? d.last_action : 'no action yet'}
            </Text>
          </View>
          <StatusBadge online={d.online} />
        </View>
      ))}
      {devices.length === 0 && (
        <View style={s.emptyCard}>
          <Text style={s.emptyTxt}>No ESP32 devices detected</Text>
          <Text style={s.emptyHint}>Power on your seat units and timer keeper</Text>
        </View>
      )}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  root:   { flex:1, backgroundColor:C.bg },
  scroll: { padding:16, paddingBottom:40 },

  modeBanner: { flexDirection:'row', alignItems:'center', gap:10, padding:14,
                borderRadius:10, borderWidth:1, marginBottom:12 },
  modeDot:    { width:10, height:10, borderRadius:5 },
  modeTxt:    { fontWeight:'800', fontSize:15, letterSpacing:1, flex:1 },
  orgTxt:     { fontSize:11, color:C.sub },

  quickRow:   { flexDirection:'row', gap:10, marginBottom:14 },
  quickBtn:   { flex:1, borderRadius:10, paddingVertical:14,
                alignItems:'center', justifyContent:'center' },
  quickBtnTxt:{ color:'#fff', fontWeight:'800', fontSize:13, letterSpacing:0.5 },

  statsRow:   { flexDirection:'row', gap:10, marginBottom:4 },

  tallyRow:   { flexDirection:'row', gap:10, marginBottom:10 },
  tallyCard:  { flex:1, backgroundColor:C.panel, borderRadius:10, borderWidth:1,
                padding:12, alignItems:'center', gap:4 },
  tallyNum:   { fontSize:24, fontWeight:'800' },
  tallyLbl:   { fontSize:10, color:C.sub, letterSpacing:1 },

  seatGrid:   { flexDirection:'row', flexWrap:'wrap', gap:8, marginBottom:4 },
  seatChip:   { backgroundColor:C.panel, borderRadius:8, borderWidth:1,
                paddingHorizontal:12, paddingVertical:8, flex:1, minWidth:'45%' },
  seatChipName: { fontSize:11, color:C.sub, marginBottom:2 },
  seatChipVote: { fontSize:14, fontWeight:'700', letterSpacing:1 },

  motionCard: { backgroundColor:C.panel, borderRadius:10, borderWidth:1,
                borderColor:C.border, overflow:'hidden', marginBottom:4 },
  motionRow:  { flexDirection:'row', alignItems:'center', padding:12, gap:12 },
  motionFlag: { paddingHorizontal:8, paddingVertical:5, borderRadius:5 },
  motionName: { flex:1, color:C.text, fontSize:14, fontWeight:'600' },

  timerCard:   { backgroundColor:C.panel, borderRadius:10, borderWidth:1,
                 padding:16, alignItems:'center', gap:8, marginBottom:4 },
  timerSpeaker:{ fontSize:16, fontWeight:'700', color:C.timer },
  timerClock:  { fontSize:56, fontWeight:'800', letterSpacing:2 },
  pbTrack:     { width:'90%', height:8, backgroundColor:C.border,
                 borderRadius:4, overflow:'hidden' },
  pbBar:       { height:'100%', borderRadius:4 },
  timerMeta:   { flexDirection:'row', gap:16 },
  timerStatus: { fontSize:12, color:C.sub },

  deviceRow:    { flexDirection:'row', alignItems:'center', backgroundColor:C.panel,
                  borderRadius:10, borderWidth:1, borderColor:C.border,
                  padding:12, marginBottom:8, gap:12 },
  deviceOffline:{ opacity:0.55 },
  devicePip:    { width:4, height:40, borderRadius:2 },
  deviceInfo:   { flex:1 },
  deviceName:   { fontSize:14, fontWeight:'700', color:C.text, marginBottom:3 },
  deviceSub:    { fontSize:11, color:C.sub },

  emptyCard:  { backgroundColor:C.panel, borderRadius:10, borderWidth:1,
                borderColor:C.border, padding:24, alignItems:'center', gap:6 },
  emptyTxt:   { color:C.sub, fontSize:14, fontWeight:'600' },
  emptyHint:  { color:C.dim, fontSize:12 },
});
