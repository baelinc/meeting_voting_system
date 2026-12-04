import React from 'react';
import { View, Text, TouchableOpacity, StyleSheet, ActivityIndicator } from 'react-native';
import { C } from '../theme';

// ── Section header ─────────────────────────────────────────────────
export function SectionHeader({ title, sub }: { title: string; sub?: string }) {
  return (
    <View style={sh.wrap}>
      <Text style={sh.title}>{title}</Text>
      {sub && <Text style={sh.sub}>{sub}</Text>}
    </View>
  );
}
const sh = StyleSheet.create({
  wrap:  { marginBottom: 10, marginTop: 20 },
  title: { fontSize: 11, fontWeight: '700', color: C.sub,
           letterSpacing: 2, textTransform: 'uppercase' },
  sub:   { fontSize: 12, color: C.dim, marginTop: 2 },
});

// ── Action button ─────────────────────────────────────────────────
interface BtnProps {
  label: string; color: string; onPress: () => void;
  disabled?: boolean; small?: boolean; outline?: boolean;
}
export function ActionBtn({ label, color, onPress, disabled, small, outline }: BtnProps) {
  return (
    <TouchableOpacity
      style={[
        btn.base,
        small  && btn.small,
        outline ? { backgroundColor: 'transparent', borderColor: color, borderWidth: 1 }
                : { backgroundColor: color },
        disabled && btn.disabled,
      ]}
      onPress={onPress}
      disabled={disabled}
      activeOpacity={0.75}
    >
      <Text style={[btn.txt, outline && { color }]}>{label}</Text>
    </TouchableOpacity>
  );
}
const btn = StyleSheet.create({
  base:     { borderRadius: 8, paddingVertical: 12, paddingHorizontal: 16,
              alignItems: 'center', justifyContent: 'center' },
  small:    { paddingVertical: 8, paddingHorizontal: 12 },
  disabled: { opacity: 0.35 },
  txt:      { color: '#fff', fontWeight: '700', fontSize: 13, letterSpacing: 0.5 },
});

// ── Status badge ─────────────────────────────────────────────────
export function StatusBadge({ online }: { online: boolean }) {
  return (
    <View style={[sb.wrap, { backgroundColor: online ? '#0d2a17' : '#2a0d0d',
                              borderColor: online ? C.for : C.against }]}>
      <View style={[sb.dot, { backgroundColor: online ? C.for : C.against }]} />
      <Text style={[sb.txt, { color: online ? C.for : C.against }]}>
        {online ? 'ONLINE' : 'OFFLINE'}
      </Text>
    </View>
  );
}
const sb = StyleSheet.create({
  wrap: { flexDirection:'row', alignItems:'center', gap:5, paddingHorizontal:8,
          paddingVertical:3, borderRadius:12, borderWidth:1 },
  dot:  { width:6, height:6, borderRadius:3 },
  txt:  { fontSize:10, fontWeight:'700', letterSpacing:1 },
});

// ── Connection status bar ─────────────────────────────────────────
export function ConnBar({ status, ip, error }: { status:string; ip:string|null; error:string }) {
  const color = status==='connected' ? C.for : status==='connecting' ? C.accent : C.against;
  return (
    <View style={[cb.bar, { borderColor: color }]}>
      {status === 'connecting'
        ? <ActivityIndicator size="small" color={color} />
        : <View style={[cb.dot, { backgroundColor: color }]} />
      }
      <Text style={[cb.txt, { color }]}>
        {status==='connected'  ? `Connected — ${ip}:5000`
         : status==='connecting' ? 'Connecting…'
         : error || 'Disconnected'}
      </Text>
    </View>
  );
}
const cb = StyleSheet.create({
  bar: { flexDirection:'row', alignItems:'center', gap:8, paddingHorizontal:14,
         paddingVertical:7, borderRadius:8, borderWidth:1, backgroundColor: C.panel },
  dot: { width:8, height:8, borderRadius:4 },
  txt: { fontSize:12, fontWeight:'600' },
});

// ── Stat card ─────────────────────────────────────────────────────
export function StatCard({ label, value, color }: { label:string; value:string|number; color?:string }) {
  return (
    <View style={sc.card}>
      <Text style={[sc.val, color ? { color } : {}]}>{value}</Text>
      <Text style={sc.lbl}>{label}</Text>
    </View>
  );
}
const sc = StyleSheet.create({
  card: { flex:1, backgroundColor:C.panel, borderRadius:10, borderWidth:1,
          borderColor:C.border, padding:14, alignItems:'center', gap:4 },
  val:  { fontSize:26, fontWeight:'800', color:C.text },
  lbl:  { fontSize:10, color:C.sub, letterSpacing:1.5, textTransform:'uppercase' },
});
