// SetupScreen.tsx
// First screen: enter server IP, pick your seat.
// Remembers both between app launches.

import React, { useState, useEffect } from 'react';
import {
  View, Text, TextInput, TouchableOpacity, StyleSheet,
  ScrollView, ActivityIndicator, KeyboardAvoidingView, Platform,
} from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { C } from '../theme';
import type { ServerState } from '../useServer';

interface Props {
  onConnect: (ip: string, seat: string, isPresident: boolean) => void;
}

const SEATS = ['1', '2', '3', '4', '5'];

export default function SetupScreen({ onConnect }: Props) {
  const [ip,          setIp]          = useState('');
  const [selSeat,     setSelSeat]     = useState('');
  const [loading,     setLoading]     = useState(false);
  const [error,       setError]       = useState('');
  const [serverState, setServerState] = useState<ServerState | null>(null);

  // Load saved values
  useEffect(() => {
    AsyncStorage.multiGet(['serverIp', 'seat']).then(pairs => {
      const saved: Record<string, string> = {};
      pairs.forEach(([k, v]) => { if (v) saved[k] = v; });
      if (saved.serverIp) { setIp(saved.serverIp); fetchState(saved.serverIp); }
      if (saved.seat)     setSelSeat(saved.seat);
    });
  }, []);

  const fetchState = async (ipAddr: string) => {
    if (!ipAddr.trim()) return;
    setLoading(true);
    setError('');
    try {
      const r = await fetch(`http://${ipAddr.trim()}:5000/api/state`,
                            { signal: AbortSignal.timeout(4000) });
      if (!r.ok) throw new Error('Server error');
      setServerState(await r.json());
    } catch {
      setError('Cannot reach server — check IP and WiFi');
      setServerState(null);
    } finally {
      setLoading(false);
    }
  };

  const handleConnect = async () => {
    if (!ip.trim())    { setError('Enter server IP address'); return; }
    if (!selSeat)      { setError('Select your seat'); return; }

    await AsyncStorage.multiSet([['serverIp', ip.trim()], ['seat', selSeat]]);
    const isPresident = serverState?.president_district === selSeat;
    onConnect(ip.trim(), selSeat, isPresident);
  };

  const presDistrict = serverState?.president_district || '';
  const members      = serverState?.members || [];

  const getSeatName = (seat: string) => {
    const m = members.find(m => m.district === seat);
    return m?.name || `Seat ${seat}`;
  };

  return (
    <KeyboardAvoidingView
      style={s.root}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <ScrollView contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled">

        {/* Header */}
        <Text style={s.org}>{serverState?.org_name || 'VOTING SYSTEM'}</Text>
        <Text style={s.title}>COUNCIL VOTING</Text>
        <Text style={s.sub}>Connect to your meeting server</Text>

        {/* IP Input */}
        <Text style={s.label}>Server IP Address</Text>
        <View style={s.ipRow}>
          <TextInput
            style={s.input}
            value={ip}
            onChangeText={v => { setIp(v); setError(''); setServerState(null); }}
            placeholder="e.g. 192.168.1.100"
            placeholderTextColor={C.dim}
            keyboardType="decimal-pad"
            autoCapitalize="none"
            returnKeyType="done"
            onSubmitEditing={() => fetchState(ip)}
          />
          <TouchableOpacity
            style={[s.findBtn, loading && s.findBtnDim]}
            onPress={() => fetchState(ip)}
            disabled={loading}
          >
            {loading
              ? <ActivityIndicator color={C.timer} size="small" />
              : <Text style={s.findTxt}>FIND</Text>
            }
          </TouchableOpacity>
        </View>

        {/* Server status */}
        {serverState && (
          <View style={s.foundRow}>
            <View style={[s.dot, { backgroundColor: C.for }]} />
            <Text style={[s.foundTxt, { color: C.for }]}>
              Connected — {serverState.org_name}
            </Text>
          </View>
        )}

        {/* Seat selector */}
        <Text style={[s.label, { marginTop: 28 }]}>Select Your Seat</Text>
        <View style={s.seatGrid}>
          {SEATS.map(seat => {
            const selected   = selSeat === seat;
            const isPresident = seat === presDistrict;
            const name       = getSeatName(seat);
            return (
              <TouchableOpacity
                key={seat}
                style={[
                  s.seatTile,
                  selected     && s.seatSelected,
                  isPresident  && s.seatPresident,
                ]}
                onPress={() => { setSelSeat(seat); setError(''); }}
                activeOpacity={0.75}
              >
                {isPresident && (
                  <Text style={s.presidentBadge}>★ PRESIDENT</Text>
                )}
                <Text style={[
                  s.seatNum,
                  selected    && { color: C.vote },
                  isPresident && { color: C.accent },
                ]}>
                  Seat {seat}
                </Text>
                {serverState && (
                  <Text style={[
                    s.seatName,
                    selected    && { color: C.text },
                    isPresident && { color: C.accent },
                  ]}>
                    {name}
                  </Text>
                )}
              </TouchableOpacity>
            );
          })}
        </View>

        {/* Error */}
        {error ? <Text style={s.error}>{error}</Text> : null}

        {/* Connect */}
        <TouchableOpacity
          style={[s.connectBtn, (!ip || !selSeat) && s.connectDim]}
          onPress={handleConnect}
          activeOpacity={0.8}
        >
          <Text style={s.connectTxt}>
            {selSeat ? `ENTER AS SEAT ${selSeat}` : 'SELECT A SEAT'}
          </Text>
        </TouchableOpacity>

        <Text style={s.hint}>
          Make sure you are connected to the{'\n'}MeetingVoting WiFi hotspot
        </Text>

      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  root:        { flex: 1, backgroundColor: C.bg },
  scroll:      { padding: 24, paddingTop: 60 },
  org:         { fontFamily: 'System', fontSize: 13, letterSpacing: 3,
                 color: C.accent, textAlign: 'center', marginBottom: 4,
                 textTransform: 'uppercase' },
  title:       { fontSize: 32, fontWeight: '800', color: C.text,
                 textAlign: 'center', letterSpacing: 2, marginBottom: 6 },
  sub:         { fontSize: 14, color: C.sub, textAlign: 'center', marginBottom: 36 },
  label:       { fontSize: 11, color: C.sub, letterSpacing: 1.5,
                 textTransform: 'uppercase', marginBottom: 8 },
  ipRow:       { flexDirection: 'row', gap: 10, marginBottom: 8 },
  input:       { flex: 1, backgroundColor: C.panel, borderWidth: 1,
                 borderColor: C.border, borderRadius: 8, paddingHorizontal: 14,
                 paddingVertical: 12, color: C.text, fontSize: 16 },
  findBtn:     { backgroundColor: C.panel, borderWidth: 1, borderColor: C.timer,
                 borderRadius: 8, paddingHorizontal: 16, justifyContent: 'center',
                 alignItems: 'center', minWidth: 64 },
  findBtnDim:  { opacity: 0.5 },
  findTxt:     { color: C.timer, fontWeight: '700', fontSize: 13, letterSpacing: 1 },
  foundRow:    { flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 4 },
  dot:         { width: 8, height: 8, borderRadius: 4 },
  foundTxt:    { fontSize: 13 },
  seatGrid:    { flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginBottom: 8 },
  seatTile:    { flex: 1, minWidth: '45%', backgroundColor: C.panel,
                 borderWidth: 1, borderColor: C.border, borderRadius: 10,
                 padding: 16, alignItems: 'center', gap: 4 },
  seatSelected:  { borderColor: C.vote, backgroundColor: '#050f28' },
  seatPresident: { borderColor: C.accent, backgroundColor: '#1a1200' },
  presidentBadge: { fontSize: 10, color: C.accent, fontWeight: '700',
                    letterSpacing: 1, marginBottom: 2 },
  seatNum:     { fontSize: 16, fontWeight: '700', color: C.sub },
  seatName:    { fontSize: 12, color: C.sub, textAlign: 'center' },
  error:       { color: C.against, fontSize: 13, textAlign: 'center',
                 marginVertical: 12 },
  connectBtn:  { backgroundColor: C.accent, borderRadius: 10, paddingVertical: 16,
                 alignItems: 'center', marginTop: 20 },
  connectDim:  { opacity: 0.4 },
  connectTxt:  { color: '#000', fontWeight: '800', fontSize: 16, letterSpacing: 1.5 },
  hint:        { textAlign: 'center', color: C.dim, fontSize: 12,
                 marginTop: 20, lineHeight: 18 },
});
