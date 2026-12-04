import React from 'react';
import {
  View, Text, ScrollView, StyleSheet, TouchableOpacity,
  RefreshControl, Alert,
} from 'react-native';
import { C } from '../theme';
import type { LogEntry } from '../hooks/useAdmin';

interface Props {
  log:        LogEntry[];
  onClear:    () => void;
  refreshing: boolean;
  onRefresh:  () => void;
}

export default function LogTab({ log, onClear, refreshing, onRefresh }: Props) {
  const handleClear = () => {
    Alert.alert(
      'Clear Log?',
      'Remove all activity log entries.',
      [
        { text: 'Cancel', style: 'cancel' },
        { text: 'Clear', style: 'destructive', onPress: onClear },
      ]
    );
  };

  return (
    <View style={s.root}>
      <View style={s.header}>
        <View>
          <Text style={s.title}>ACTIVITY LOG</Text>
          <Text style={s.sub}>{log.length} events</Text>
        </View>
        <TouchableOpacity style={s.clearBtn} onPress={handleClear} disabled={log.length === 0}>
          <Text style={[s.clearTxt, log.length === 0 && { opacity: 0.3 }]}>
            🗑  CLEAR
          </Text>
        </TouchableOpacity>
      </View>

      <ScrollView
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
        {log.length === 0 && (
          <View style={s.emptyWrap}>
            <Text style={s.emptyIcon}>📋</Text>
            <Text style={s.emptyTxt}>No activity yet</Text>
            <Text style={s.emptyHint}>Events will appear here as the meeting runs</Text>
          </View>
        )}
        {log.map((entry, i) => (
          <View key={i} style={[s.row, i === log.length - 1 && { borderBottomWidth: 0 }]}>
            <Text style={s.time}>{entry.time}</Text>
            <View style={[s.colorBar, { backgroundColor: entry.color }]} />
            <Text style={[s.msg, { color: entry.color }]}>{entry.msg}</Text>
          </View>
        ))}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root:     { flex:1, backgroundColor:C.bg },
  header:   { flexDirection:'row', alignItems:'center', justifyContent:'space-between',
              paddingHorizontal:16, paddingVertical:12,
              borderBottomWidth:1, borderColor:C.border, backgroundColor:C.panel },
  title:    { fontSize:12, fontWeight:'800', color:C.text, letterSpacing:1.5 },
  sub:      { fontSize:11, color:C.sub, marginTop:2 },
  clearBtn: { borderWidth:1, borderColor:C.against, borderRadius:8,
              paddingHorizontal:14, paddingVertical:8 },
  clearTxt: { color:C.against, fontSize:12, fontWeight:'700' },
  scroll:   { padding:16, paddingBottom:40 },
  emptyWrap:{ alignItems:'center', paddingTop:60, gap:10 },
  emptyIcon:{ fontSize:40 },
  emptyTxt: { color:C.sub, fontSize:16, fontWeight:'600' },
  emptyHint:{ color:C.dim, fontSize:13, textAlign:'center' },
  row:      { flexDirection:'row', alignItems:'flex-start', gap:10,
              paddingVertical:9, borderBottomWidth:1, borderColor:C.border },
  time:     { fontSize:11, color:C.dim, fontFamily:'monospace',
              minWidth:60, paddingTop:1 },
  colorBar: { width:3, borderRadius:2, alignSelf:'stretch', minHeight:16 },
  msg:      { fontSize:13, flex:1, lineHeight:19 },
});
