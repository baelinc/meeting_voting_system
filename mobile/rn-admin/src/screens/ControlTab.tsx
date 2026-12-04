import React, { useState } from 'react';
import { View, Text, TextInput, ScrollView, StyleSheet, Alert, TouchableOpacity } from 'react-native';
import { C, MODE_COLOR, MODE_LABEL } from '../theme';
import { SectionHeader, ActionBtn } from '../components/ui';

function fmtTime(s: number) {
  s = Math.max(0, Math.floor(s));
  return `${Math.floor(s/60)}:${(s%60).toString().padStart(2,'0')}`;
}

interface Props {
  mode:           string;
  timer:          any;
  timerConfig:    { default_seconds: number; max_donations: number };
  onMotion:       () => void;
  onVote:         () => void;
  onClear:        () => void;
  onActivate:     (mult: number, speaker: string) => void;
  onStart:        () => void;
  onStop:         () => void;
  onDonate:       () => void;
  onEnd:          () => void;
  onOverride:     (secs: number) => void;
  onSetSpeaker:   (name: string) => void;
}

export default function ControlTab({
  mode, timer, timerConfig,
  onMotion, onVote, onClear,
  onActivate, onStart, onStop, onDonate, onEnd, onOverride, onSetSpeaker,
}: Props) {
  const [speakerName,  setSpeakerName]  = useState('');
  const [mult,         setMult]         = useState(1);
  const [overrideInput,setOverrideInput]= useState('');

  const modeColor = MODE_COLOR[mode] || C.sub;
  const defaultSecs = timerConfig?.default_seconds || 180;

  const handleOverride = () => {
    const raw = overrideInput.trim();
    if (!raw) return;
    let secs = 0;
    if (raw.includes(':')) {
      const [m, s] = raw.split(':').map(Number);
      secs = (m || 0) * 60 + (s || 0);
    } else {
      const val = parseInt(raw);
      if (raw.length <= 2)      secs = val;
      else { secs = Math.floor(val/100)*60 + (val%100); }
    }
    if (secs <= 0) { Alert.alert('Invalid time', 'Enter time as M:SS or MMSS'); return; }
    onOverride(secs);
    setOverrideInput('');
  };

  const handleSetSpeaker = () => {
    onSetSpeaker(speakerName);
  };

  return (
    <ScrollView style={s.root} contentContainerStyle={s.scroll}>

      {/* Current mode */}
      <View style={[s.modeBanner, { borderColor: modeColor }]}>
        <Text style={[s.modeLbl, { color: modeColor }]}>
          {MODE_LABEL[mode] || mode.toUpperCase()}
        </Text>
      </View>

      {/* ── SESSION CONTROL ── */}
      <SectionHeader title="Session Control" sub="Start and end meeting phases" />
      <View style={s.btnGrid}>
        <ActionBtn label="⚑  MOTION MODE"  color={C.motion}  onPress={onMotion} />
        <ActionBtn label="✓  START VOTE"   color={C.vote}    onPress={onVote} />
      </View>
      <ActionBtn
        label="✕  CLEAR ALL — Return to Standby"
        color={C.against}
        onPress={() => Alert.alert('Clear Everything?',
          'This will end the current motion, vote, and timer.',
          [{ text:'Cancel', style:'cancel' }, { text:'Clear', style:'destructive', onPress: onClear }])}
        outline
      />

      {/* ── TIMER CONTROL ── */}
      <SectionHeader title="Public Comment Timer"
        sub={`Default: ${fmtTime(defaultSecs)} per speaker`} />

      {/* Live timer display */}
      {mode === 'timer' && timer?.active && (
        <View style={[s.timerDisplay, {
          borderColor: timer.running ? C.timer : C.sub,
          backgroundColor: timer.running ? '#001a1f' : C.panel,
        }]}>
          <Text style={[s.timerBig, {
            color: timer.remaining_seconds <= 0 ? C.against
                   : timer.running ? C.timer : C.sub
          }]}>
            {fmtTime(timer.remaining_seconds)}
          </Text>
          <Text style={s.timerStatus}>
            {timer.running ? '▶ Running' : '⏸ Paused'}
            {timer.speaker_name ? `  ·  ${timer.speaker_name}` : ''}
          </Text>
          <View style={s.pbTrack}>
            <View style={[s.pbBar, {
              width: `${Math.round((timer.remaining_seconds/(timer.total_seconds||1))*100)}%` as any,
              backgroundColor: timer.remaining_seconds/timer.total_seconds < 0.15
                ? C.against : C.timer,
            }]} />
          </View>
        </View>
      )}

      {/* Speaker name */}
      <Text style={s.fieldLabel}>SPEAKER NAME</Text>
      <View style={s.inputRow}>
        <TextInput
          style={s.input}
          value={speakerName}
          onChangeText={setSpeakerName}
          placeholder="Enter speaker name…"
          placeholderTextColor={C.dim}
        />
        <TouchableOpacity style={s.setBtn} onPress={handleSetSpeaker}>
          <Text style={s.setBtnTxt}>SET</Text>
        </TouchableOpacity>
      </View>

      {/* Multiplier */}
      <Text style={[s.fieldLabel, { marginTop: 14 }]}>TIME MULTIPLIER</Text>
      <View style={s.multRow}>
        {[1,2,3,4].map(m => (
          <TouchableOpacity
            key={m}
            style={[s.multBtn, mult === m && s.multBtnSel]}
            onPress={() => setMult(m)}
          >
            <Text style={[s.multBtnTxt, mult === m && { color: '#000' }]}>×{m}</Text>
            <Text style={[s.multBtnSub, mult === m && { color: '#000' }]}>
              {fmtTime(defaultSecs * m)}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      {/* Timer action buttons */}
      <View style={[s.btnGrid, { marginTop: 10 }]}>
        <ActionBtn label="▶ ACTIVATE" color={C.timer}
          onPress={() => onActivate(mult, speakerName)} />
        <ActionBtn label="▶ START"    color={C.for}
          onPress={onStart} disabled={mode !== 'timer'} />
      </View>
      <View style={s.btnGrid}>
        <ActionBtn label="⏸ PAUSE"   color={C.motion}
          onPress={onStop}   disabled={mode !== 'timer'} />
        <ActionBtn label="+ DONATE"  color='#4040c0'
          onPress={onDonate} disabled={mode !== 'timer'} />
      </View>
      <ActionBtn label="✕  END TIMER" color={C.against} outline
        onPress={() => Alert.alert('End Timer?', 'Return to standby.',
          [{ text:'Cancel', style:'cancel' }, { text:'End', style:'destructive', onPress: onEnd }])}
        disabled={mode !== 'timer'} />

      {/* Override time */}
      <SectionHeader title="Override Timer"
        sub="Set an exact custom time (M:SS or MMSS format)" />
      <View style={s.inputRow}>
        <TextInput
          style={s.input}
          value={overrideInput}
          onChangeText={setOverrideInput}
          placeholder="e.g. 5:00  or  500"
          placeholderTextColor={C.dim}
          keyboardType="decimal-pad"
        />
        <TouchableOpacity style={[s.setBtn, { borderColor: C.timer }]} onPress={handleOverride}>
          <Text style={[s.setBtnTxt, { color: C.timer }]}>SET</Text>
        </TouchableOpacity>
      </View>
      <Text style={s.overrideHint}>
        5:00 → 5 minutes  ·  130 → 1:30  ·  1500 → 15:00
      </Text>

    </ScrollView>
  );
}

const s = StyleSheet.create({
  root:    { flex:1, backgroundColor: C.bg },
  scroll:  { padding:16, paddingBottom:40 },

  modeBanner: { backgroundColor:C.panel, borderRadius:8, borderWidth:1,
                paddingHorizontal:14, paddingVertical:10, marginBottom:4,
                alignItems:'center' },
  modeLbl:    { fontWeight:'800', fontSize:14, letterSpacing:2 },

  btnGrid: { flexDirection:'row', gap:10, marginBottom:10 },

  timerDisplay: { borderRadius:10, borderWidth:1, padding:16,
                  alignItems:'center', gap:6, marginBottom:12 },
  timerBig:     { fontSize:52, fontWeight:'800', letterSpacing:2 },
  timerStatus:  { fontSize:12, color:C.sub },
  pbTrack:      { width:'90%', height:8, backgroundColor:C.border,
                  borderRadius:4, overflow:'hidden' },
  pbBar:        { height:'100%', borderRadius:4 },

  fieldLabel: { fontSize:11, color:C.sub, letterSpacing:1.5,
                textTransform:'uppercase', marginBottom:6 },
  inputRow:   { flexDirection:'row', gap:10, marginBottom:4 },
  input:      { flex:1, backgroundColor:C.panel, borderWidth:1, borderColor:C.border,
                borderRadius:8, paddingHorizontal:14, paddingVertical:10,
                color:C.text, fontSize:15 },
  setBtn:     { backgroundColor:C.panel, borderWidth:1, borderColor:C.accent,
                borderRadius:8, paddingHorizontal:16, justifyContent:'center' },
  setBtnTxt:  { color:C.accent, fontWeight:'700', fontSize:12 },

  multRow:    { flexDirection:'row', gap:8, marginBottom:4 },
  multBtn:    { flex:1, backgroundColor:C.panel, borderRadius:8, borderWidth:1,
                borderColor:C.border, paddingVertical:10, alignItems:'center', gap:2 },
  multBtnSel: { backgroundColor:C.timer, borderColor:C.timer },
  multBtnTxt: { color:C.timer, fontWeight:'800', fontSize:14 },
  multBtnSub: { color:C.sub, fontSize:10 },

  overrideHint: { fontSize:11, color:C.dim, marginTop:4, marginBottom:8 },
});
