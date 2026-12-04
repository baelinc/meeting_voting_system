import React, { useState, useEffect } from 'react';
import {
  View, Text, TextInput, ScrollView, StyleSheet,
  TouchableOpacity, Alert, Switch,
} from 'react-native';
import { C } from '../theme';
import { SectionHeader, ActionBtn } from '../components/ui';
import type { ServerConfig } from '../hooks/useAdmin';

interface Props {
  config:       ServerConfig | null;
  onSaveOrg:    (name: string, president: string) => Promise<any>;
  onSaveTimer:  (secs: number, maxDon: number) => Promise<any>;
  onRefresh:    () => Promise<any>;
}

export default function ConfigTab({ config, onSaveOrg, onSaveTimer, onRefresh }: Props) {
  const [orgName,    setOrgName]    = useState('');
  const [president,  setPresident]  = useState('');
  const [timerSecs,  setTimerSecs]  = useState('');
  const [maxDon,     setMaxDon]     = useState('');
  const [saving,     setSaving]     = useState(false);
  const [savedMsg,   setSavedMsg]   = useState('');

  useEffect(() => {
    if (config) {
      setOrgName(config.org_name || '');
      setPresident(config.president_district || '');
      setTimerSecs(String(config.timer_default_seconds || 180));
      setMaxDon(String(config.timer_max_donations || 3));
    }
  }, [config]);

  const showSaved = (msg = 'Saved!') => {
    setSavedMsg(msg);
    setTimeout(() => setSavedMsg(''), 2500);
  };

  const handleSaveOrg = async () => {
    setSaving(true);
    await onSaveOrg(orgName, president);
    setSaving(false);
    showSaved('Organization settings saved');
  };

  const handleSaveTimer = async () => {
    const secs = parseInt(timerSecs);
    const don  = parseInt(maxDon);
    if (isNaN(secs) || secs < 30)  { Alert.alert('Invalid', 'Minimum timer is 30 seconds'); return; }
    if (isNaN(don)  || don < 1)    { Alert.alert('Invalid', 'Minimum 1 donation allowed');  return; }
    setSaving(true);
    await onSaveTimer(secs, don);
    setSaving(false);
    showSaved('Timer settings saved');
  };

  function fmtTime(s: number) {
    s = Math.max(0, Math.floor(s));
    return `${Math.floor(s/60)}:${(s%60).toString().padStart(2,'0')}`;
  }

  const timerSecsNum = parseInt(timerSecs) || 0;

  return (
    <ScrollView style={s.root} contentContainerStyle={s.scroll}>

      {savedMsg ? (
        <View style={s.savedBanner}>
          <Text style={s.savedTxt}>✓  {savedMsg}</Text>
        </View>
      ) : null}

      {/* ── ORGANIZATION ── */}
      <SectionHeader title="Organization" sub="Shown on the main display" />

      <Text style={s.fieldLabel}>ORGANIZATION NAME</Text>
      <TextInput
        style={s.input}
        value={orgName}
        onChangeText={setOrgName}
        placeholder="e.g. City of Sulphur"
        placeholderTextColor={C.dim}
      />

      <Text style={[s.fieldLabel, { marginTop: 16 }]}>COUNCIL PRESIDENT — SEAT</Text>
      <Text style={s.fieldHint}>
        The president's seat gets motion, vote, and timer controls on their voter app.
      </Text>
      <View style={s.seatPicker}>
        {['', '1','2','3','4','5'].map(seat => (
          <TouchableOpacity
            key={seat}
            style={[s.seatBtn,
              president === seat && s.seatBtnSel,
              seat === '' && { minWidth: 80 }]}
            onPress={() => setPresident(seat)}
          >
            <Text style={[s.seatBtnTxt, president === seat && { color: '#000' }]}>
              {seat === '' ? 'None' : `Seat ${seat}`}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      <ActionBtn
        label={saving ? 'Saving…' : 'SAVE ORGANIZATION SETTINGS'}
        color={C.accent}
        onPress={handleSaveOrg}
        disabled={saving}
      />

      {/* ── TIMER ── */}
      <SectionHeader title="Public Comment Timer" sub="Default time per speaker" />

      <Text style={s.fieldLabel}>DEFAULT SECONDS PER SPEAKER</Text>
      <View style={s.inputRow}>
        <TextInput
          style={[s.input, { flex: 1 }]}
          value={timerSecs}
          onChangeText={setTimerSecs}
          keyboardType="number-pad"
          placeholder="180"
          placeholderTextColor={C.dim}
        />
        <View style={s.timeBadge}>
          <Text style={s.timeBadgeTxt}>
            {timerSecsNum > 0 ? fmtTime(timerSecsNum) : '--:--'}
          </Text>
        </View>
      </View>

      {/* Quick presets */}
      <View style={s.presetRow}>
        {[60,90,120,180,240,300].map(p => (
          <TouchableOpacity
            key={p}
            style={[s.preset, timerSecs === String(p) && s.presetSel]}
            onPress={() => setTimerSecs(String(p))}
          >
            <Text style={[s.presetTxt, timerSecs === String(p) && { color:'#000' }]}>
              {fmtTime(p)}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      <Text style={[s.fieldLabel, { marginTop: 16 }]}>MAX TIME DONATIONS PER SPEAKER</Text>
      <Text style={s.fieldHint}>
        Each donation adds one default time block to the speaker's clock.
      </Text>
      <View style={s.inputRow}>
        {['1','2','3','4','5'].map(n => (
          <TouchableOpacity
            key={n}
            style={[s.seatBtn, maxDon === n && s.seatBtnSel]}
            onPress={() => setMaxDon(n)}
          >
            <Text style={[s.seatBtnTxt, maxDon === n && { color: '#000' }]}>{n}</Text>
          </TouchableOpacity>
        ))}
      </View>

      <ActionBtn
        label={saving ? 'Saving…' : 'SAVE TIMER SETTINGS'}
        color={C.timer}
        onPress={handleSaveTimer}
        disabled={saving}
        outline
      />

      {/* ── READ-ONLY CONFIG DUMP ── */}
      <SectionHeader title="Current Config (read-only)" />
      {config && (
        <View style={s.configDump}>
          {Object.entries(config).map(([k, v]) => {
            if (k === 'colors' || k === 'members') return null;
            return (
              <View key={k} style={s.configRow}>
                <Text style={s.configKey}>{k}</Text>
                <Text style={s.configVal}>{String(v)}</Text>
              </View>
            );
          })}
        </View>
      )}

      <TouchableOpacity style={s.refreshBtn} onPress={onRefresh}>
        <Text style={s.refreshTxt}>↻  Refresh Config from Server</Text>
      </TouchableOpacity>

    </ScrollView>
  );
}

const s = StyleSheet.create({
  root:    { flex:1, backgroundColor:C.bg },
  scroll:  { padding:16, paddingBottom:40 },

  savedBanner: { backgroundColor:'#0d2a17', borderRadius:8, borderWidth:1,
                 borderColor:C.for, padding:12, marginBottom:12, alignItems:'center' },
  savedTxt:    { color:C.for, fontWeight:'700', fontSize:14 },

  fieldLabel: { fontSize:11, color:C.sub, letterSpacing:1.5,
                textTransform:'uppercase', marginBottom:6 },
  fieldHint:  { fontSize:12, color:C.dim, marginBottom:8, lineHeight:18 },

  input:      { backgroundColor:C.panel, borderWidth:1, borderColor:C.border,
                borderRadius:8, paddingHorizontal:14, paddingVertical:12,
                color:C.text, fontSize:15, marginBottom:8 },
  inputRow:   { flexDirection:'row', gap:10, alignItems:'center', marginBottom:8 },

  timeBadge:    { backgroundColor:C.panel, borderRadius:8, borderWidth:1,
                  borderColor:C.timer, paddingHorizontal:14, paddingVertical:12 },
  timeBadgeTxt: { color:C.timer, fontWeight:'800', fontSize:15 },

  presetRow:  { flexDirection:'row', flexWrap:'wrap', gap:8, marginBottom:16 },
  preset:     { backgroundColor:C.panel, borderRadius:8, borderWidth:1,
                borderColor:C.border, paddingHorizontal:14, paddingVertical:8 },
  presetSel:  { backgroundColor:C.timer, borderColor:C.timer },
  presetTxt:  { color:C.sub, fontWeight:'700', fontSize:13 },

  seatPicker: { flexDirection:'row', flexWrap:'wrap', gap:8, marginBottom:16 },
  seatBtn:    { backgroundColor:C.panel, borderRadius:8, borderWidth:1,
                borderColor:C.border, paddingHorizontal:14, paddingVertical:10,
                minWidth:52, alignItems:'center' },
  seatBtnSel: { backgroundColor:C.accent, borderColor:C.accent },
  seatBtnTxt: { color:C.sub, fontWeight:'700', fontSize:13 },

  configDump: { backgroundColor:C.panel, borderRadius:10, borderWidth:1,
                borderColor:C.border, padding:12, marginBottom:10 },
  configRow:  { flexDirection:'row', justifyContent:'space-between',
                paddingVertical:5, borderBottomWidth:1, borderColor:C.border },
  configKey:  { fontSize:12, color:C.sub, fontFamily:'monospace' },
  configVal:  { fontSize:12, color:C.text, fontFamily:'monospace', flex:1,
                textAlign:'right' },

  refreshBtn: { borderWidth:1, borderColor:C.border, borderRadius:8,
                paddingVertical:12, alignItems:'center', marginTop:4 },
  refreshTxt: { color:C.sub, fontSize:13, fontWeight:'600' },
});
