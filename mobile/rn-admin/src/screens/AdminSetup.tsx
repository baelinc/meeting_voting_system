import React, { useState, useEffect } from 'react';
import {
  View, Text, TextInput, TouchableOpacity, StyleSheet,
  ActivityIndicator, KeyboardAvoidingView, Platform,
} from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { C } from '../theme';

interface Props { onConnect: (ip: string) => void; }

export default function AdminSetup({ onConnect }: Props) {
  const [ip,      setIp]      = useState('');
  const [loading, setLoading] = useState(false);
  const [error,   setError]   = useState('');

  useEffect(() => {
    AsyncStorage.getItem('adminServerIp').then(v => { if (v) setIp(v); });
  }, []);

  const handleConnect = async () => {
    const addr = ip.trim();
    if (!addr) { setError('Enter the server IP address'); return; }
    setLoading(true); setError('');
    try {
      const r = await fetch(`http://${addr}:5000/api/state`,
                            { signal: AbortSignal.timeout(4000) });
      if (!r.ok) throw new Error();
      await AsyncStorage.setItem('adminServerIp', addr);
      onConnect(addr);
    } catch {
      setError(`Cannot reach ${addr}:5000 — check IP and WiFi`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <KeyboardAvoidingView style={s.root}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <View style={s.center}>
        <Text style={s.badge}>ADMIN</Text>
        <Text style={s.title}>MEETING SYSTEM</Text>
        <Text style={s.org}>City of Sulphur</Text>
        <Text style={s.sub}>
          Connect to the DisplayNative server{'\n'}to manage your meeting system
        </Text>

        <Text style={s.label}>SERVER IP ADDRESS</Text>
        <TextInput
          style={[s.input, error ? s.inputErr : {}]}
          value={ip}
          onChangeText={v => { setIp(v); setError(''); }}
          placeholder="192.168.1.x  or  10.42.0.1"
          placeholderTextColor={C.dim}
          keyboardType="decimal-pad"
          autoCapitalize="none"
          returnKeyType="go"
          onSubmitEditing={handleConnect}
        />
        <Text style={s.hint}>
          The IP is shown in the status bar of DisplayNative.exe
        </Text>

        {error ? <Text style={s.error}>{error}</Text> : null}

        <TouchableOpacity
          style={[s.btn, loading && s.btnDim]}
          onPress={handleConnect}
          disabled={loading}
          activeOpacity={0.8}
        >
          {loading
            ? <ActivityIndicator color="#000" />
            : <Text style={s.btnTxt}>CONNECT AS ADMINISTRATOR</Text>
          }
        </TouchableOpacity>

        <Text style={s.note}>
          Connect to the MeetingVoting hotspot first
        </Text>
      </View>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  root:     { flex:1, backgroundColor:C.bg },
  center:   { flex:1, justifyContent:'center', padding:32 },
  badge:    { alignSelf:'center', backgroundColor:C.against,
              color:'#fff', fontWeight:'800', fontSize:11, letterSpacing:3,
              paddingHorizontal:12, paddingVertical:4, borderRadius:4, marginBottom:16 },
  title:    { fontSize:30, fontWeight:'800', color:C.text, textAlign:'center',
              letterSpacing:2, marginBottom:4 },
  org:      { fontSize:16, color:C.accent, textAlign:'center', fontWeight:'700',
              letterSpacing:2, marginBottom:8 },
  sub:      { fontSize:13, color:C.sub, textAlign:'center', lineHeight:20, marginBottom:36 },
  label:    { fontSize:11, color:C.sub, letterSpacing:1.5,
              textTransform:'uppercase', marginBottom:8 },
  input:    { backgroundColor:C.panel, borderWidth:1, borderColor:C.border,
              borderRadius:10, paddingHorizontal:16, paddingVertical:14,
              color:C.text, fontSize:16, marginBottom:6 },
  inputErr: { borderColor:C.against },
  hint:     { fontSize:11, color:C.dim, marginBottom:16 },
  error:    { color:C.against, fontSize:13, textAlign:'center', marginBottom:12 },
  btn:      { backgroundColor:C.accent, borderRadius:10, paddingVertical:16,
              alignItems:'center', marginTop:8 },
  btnDim:   { opacity:0.5 },
  btnTxt:   { color:'#000', fontWeight:'800', fontSize:14, letterSpacing:1 },
  note:     { color:C.dim, fontSize:11, textAlign:'center', marginTop:16 },
});
