import React, { useState } from 'react';
import { View, Text, ScrollView, TouchableOpacity, StyleSheet, RefreshControl } from 'react-native';
import { C, DEVICE_COLOR } from '../theme';
import { SectionHeader, StatusBadge } from '../components/ui';
import type { DeviceInfo } from '../hooks/useAdmin';

function fmtAgo(secs: number) {
  if (secs < 2)  return 'just now';
  if (secs < 60) return `${Math.floor(secs)}s ago`;
  return `${Math.floor(secs/60)}m ${Math.floor(secs%60)}s ago`;
}

function fmtTime(iso: string) {
  try { return new Date(iso).toLocaleTimeString('en-US', { hour12: false }); }
  catch { return iso; }
}

function deviceLabel(d: DeviceInfo) {
  if (d.type === 'chair') return 'Chair Unit (Seat 3)';
  if (d.type === 'timer') return 'Timer Keeper';
  if (d.type === 'seat')  return `Seat ${d.seat} Unit`;
  return d.device_id;
}

function deviceIcon(d: DeviceInfo) {
  if (d.type === 'chair') return '⚑';
  if (d.type === 'timer') return '⏱';
  return `${d.seat}`;
}

interface Props { devices: DeviceInfo[]; refreshing: boolean; onRefresh: () => void; }

export default function DevicesTab({ devices, refreshing, onRefresh }: Props) {
  const [selected, setSelected] = useState<string | null>(null);

  const sel = devices.find(d => d.device_id === selected);

  const sorted = [...devices].sort((a, b) => {
    if (a.online !== b.online) return a.online ? -1 : 1;
    const order: Record<string,number> = { chair:0, seat:1, timer:2 };
    return (order[a.type]??9) - (order[b.type]??9);
  });

  return (
    <View style={s.root}>
      <ScrollView
        contentContainerStyle={s.scroll}
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={onRefresh}
            tintColor="#d4a843"
            colors={["#d4a843"]}
            progressBackgroundColor="#0f1117"
          />
        }
      >

        <SectionHeader title="ESP32 Devices"
          sub={`${devices.filter(d=>d.online).length} online · tap a device for details`} />

        {sorted.length === 0 && (
          <View style={s.emptyCard}>
            <Text style={s.emptyTxt}>No devices detected</Text>
            <Text style={s.emptyHint}>Power on your ESP32 units</Text>
          </View>
        )}

        {sorted.map(d => (
          <TouchableOpacity
            key={d.device_id}
            style={[s.card, !d.online && s.cardOffline,
                    selected === d.device_id && s.cardSel]}
            onPress={() => setSelected(selected === d.device_id ? null : d.device_id)}
            activeOpacity={0.8}
          >
            {/* Card header */}
            <View style={s.cardTop}>
              <View style={[s.iconCircle,
                { backgroundColor: `${DEVICE_COLOR[d.type]||C.sub}22`,
                  borderColor: DEVICE_COLOR[d.type]||C.sub }]}>
                <Text style={[s.iconTxt, { color: DEVICE_COLOR[d.type]||C.sub }]}>
                  {deviceIcon(d)}
                </Text>
              </View>
              <View style={s.cardInfo}>
                <Text style={s.cardTitle}>{deviceLabel(d)}</Text>
                <Text style={s.cardSub}>
                  {d.ip !== 'ESPNow' ? d.ip : 'ESPNow'}
                  {' · '}fw {d.firmware}
                </Text>
              </View>
              <StatusBadge online={d.online} />
            </View>

            {/* Last seen */}
            <View style={s.cardMeta}>
              <Text style={s.metaItem}>
                Last seen: {fmtAgo(d.last_seen_ago)}
              </Text>
              {d.last_action && d.last_action !== '—' && (
                <Text style={s.metaItem}>
                  Last action: <Text style={{ color: C.accent }}>{d.last_action}</Text>
                </Text>
              )}
              <Text style={s.metaItem}>MAC: {d.device_id}</Text>
            </View>

            {/* Expanded: button log */}
            {selected === d.device_id && (
              <View style={s.logSection}>
                <Text style={s.logTitle}>BUTTON LOG (last 20)</Text>
                {d.button_log.length === 0 ? (
                  <Text style={s.logEmpty}>No button presses recorded</Text>
                ) : (
                  [...d.button_log].reverse().map((entry, i) => (
                    <View key={i} style={s.logRow}>
                      <Text style={s.logTime}>{fmtTime(entry.time)}</Text>
                      <Text style={[s.logAction, {
                        color: entry.action === 'for'     ? C.for
                               : entry.action === 'against' ? C.against
                               : entry.action === 'abstain' ? C.sub
                               : C.accent
                      }]}>
                        {entry.action.toUpperCase()}
                      </Text>
                    </View>
                  ))
                )}
              </View>
            )}
          </TouchableOpacity>
        ))}

        {/* All seats status overview */}
        <SectionHeader title="Seat Status Overview" />
        <View style={s.seatOverview}>
          {[1,2,3,4,5].map(n => {
            const d = devices.find(dev =>
              (dev.type === 'seat' || dev.type === 'chair') && dev.seat === n);
            const online = d?.online ?? false;
            return (
              <View key={n} style={[s.seatChip,
                { borderColor: online ? C.for : C.against,
                  backgroundColor: online ? '#0d2a17' : '#2a0d0d' }]}>
                <Text style={[s.seatChipNum, { color: online ? C.for : C.against }]}>
                  {n === 3 ? '⚑' : n}
                </Text>
                <Text style={[s.seatChipLbl, { color: online ? C.for : C.against }]}>
                  {online ? 'ON' : 'OFF'}
                </Text>
              </View>
            );
          })}
          {/* Timer keeper */}
          {(() => {
            const t = devices.find(d => d.type === 'timer');
            const online = t?.online ?? false;
            return (
              <View style={[s.seatChip, { minWidth: 60,
                borderColor: online ? C.timer : C.against,
                backgroundColor: online ? '#001a1f' : '#2a0d0d' }]}>
                <Text style={[s.seatChipNum, { color: online ? C.timer : C.against, fontSize:16 }]}>
                  ⏱
                </Text>
                <Text style={[s.seatChipLbl, { color: online ? C.timer : C.against }]}>
                  {online ? 'ON' : 'OFF'}
                </Text>
              </View>
            );
          })()}
        </View>

      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root:   { flex:1, backgroundColor:C.bg },
  scroll: { padding:16, paddingBottom:40 },

  emptyCard:  { backgroundColor:C.panel, borderRadius:10, borderWidth:1,
                borderColor:C.border, padding:24, alignItems:'center', gap:6 },
  emptyTxt:   { color:C.sub, fontSize:14, fontWeight:'600' },
  emptyHint:  { color:C.dim, fontSize:12 },

  card:       { backgroundColor:C.panel, borderRadius:12, borderWidth:1,
                borderColor:C.border, padding:14, marginBottom:10 },
  cardOffline:{ opacity:0.6 },
  cardSel:    { borderColor:C.timer },
  cardTop:    { flexDirection:'row', alignItems:'center', gap:12 },
  iconCircle: { width:44, height:44, borderRadius:22, borderWidth:1,
                justifyContent:'center', alignItems:'center' },
  iconTxt:    { fontSize:16, fontWeight:'800' },
  cardInfo:   { flex:1 },
  cardTitle:  { fontSize:15, fontWeight:'700', color:C.text },
  cardSub:    { fontSize:11, color:C.sub, marginTop:2 },
  cardMeta:   { marginTop:10, paddingTop:10, borderTopWidth:1, borderColor:C.border, gap:4 },
  metaItem:   { fontSize:12, color:C.sub },

  logSection: { marginTop:10, paddingTop:10, borderTopWidth:1, borderColor:C.border },
  logTitle:   { fontSize:10, color:C.dim, letterSpacing:1.5, marginBottom:8,
                textTransform:'uppercase' },
  logEmpty:   { fontSize:12, color:C.dim, fontStyle:'italic' },
  logRow:     { flexDirection:'row', justifyContent:'space-between',
                paddingVertical:4, borderBottomWidth:1, borderColor:C.border },
  logTime:    { fontSize:12, color:C.sub, fontFamily:'monospace' },
  logAction:  { fontSize:12, fontWeight:'700', letterSpacing:1 },

  seatOverview: { flexDirection:'row', gap:8, flexWrap:'wrap' },
  seatChip:     { flex:1, minWidth:48, borderRadius:10, borderWidth:1,
                  paddingVertical:12, alignItems:'center', gap:4 },
  seatChipNum:  { fontSize:20, fontWeight:'800' },
  seatChipLbl:  { fontSize:9, fontWeight:'700', letterSpacing:1 },
});
