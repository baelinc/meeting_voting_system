// Meeting System Admin App v1.0
// Designed by Johnathan Evans — City of Sulphur

import React, { useState, useCallback, useEffect } from 'react';
import {
  View, Text, TouchableOpacity, StyleSheet, SafeAreaView, Alert,, StatusBar, SafeAreaView} from 'react-native';


import AdminSetup   from './src/screens/AdminSetup';
import DashboardTab from './src/screens/DashboardTab';
import ControlTab   from './src/screens/ControlTab';
import DevicesTab   from './src/screens/DevicesTab';
import ConfigTab    from './src/screens/ConfigTab';
import LogTab       from './src/screens/LogTab';
import { useAdmin } from './src/hooks/useAdmin';
import { C, MODE_COLOR, MODE_LABEL } from './src/theme';

type Tab = 'dashboard' | 'control' | 'devices' | 'config' | 'log';

const TABS: { id: Tab; label: string; icon: string }[] = [
  { id: 'dashboard', label: 'DASH',    icon: '◼' },
  { id: 'control',   label: 'CONTROL', icon: '⚙' },
  { id: 'devices',   label: 'DEVICES', icon: '📡' },
  { id: 'config',    label: 'CONFIG',  icon: '🔧' },
  { id: 'log',       label: 'LOG',     icon: '📋' },
];

export default function App() {
  const [serverIp,   setServerIp]   = useState<string | null>(null);
  const [activeTab,  setActiveTab]  = useState<Tab>('dashboard');
  const [refreshing, setRefreshing] = useState(false);

  const admin = useAdmin(serverIp);

  // Mark log as read when Log tab is opened
  useEffect(() => {
    if (activeTab === 'log') admin.markLogRead();
  }, [activeTab]);

  const handleConnect = useCallback((ip: string) => {
    setServerIp(ip);
    admin.connect(ip);
  }, [admin]);

  const handleDisconnect = () => {
    Alert.alert(
      'Disconnect?',
      `Disconnect from ${serverIp}:5000?`,
      [
        { text: 'Cancel', style: 'cancel' },
        { text: 'Disconnect', style: 'destructive',
          onPress: () => { setServerIp(null); setActiveTab('dashboard'); } },
      ]
    );
  };

  const handleRefresh = useCallback(async () => {
    setRefreshing(true);
    await admin.refreshAll();
    setRefreshing(false);
  }, [admin]);

  const handleTabPress = (tab: Tab) => {
    setActiveTab(tab);
    if (tab === 'log') admin.markLogRead();
  };

  if (!serverIp) {
    return (
      <>
        <StatusBar barStyle='light-content' backgroundColor={C.bg} />
        <AdminSetup onConnect={handleConnect} />
      </>
    );
  }

  const mode       = admin.state.mode;
  const modeColor  = MODE_COLOR[mode] || C.sub;
  const modeLabel  = MODE_LABEL[mode] || mode.toUpperCase();
  const connColor  = admin.status === 'connected' ? C.for
                   : admin.status === 'connecting' ? C.accent : C.against;

  return (
    <>
      <StatusBar barStyle='light-content' backgroundColor={C.bg} />
      <SafeAreaView style={s.root}>

        {/* ── Top bar ── */}
        <View style={s.topBar}>
          {/* Left: org name + mode */}
          <View style={s.topLeft}>
            <Text style={s.topOrg} numberOfLines={1}>{admin.state.org_name}</Text>
            <View style={s.modeRow}>
              <View style={[s.modeDot, { backgroundColor: modeColor }]} />
              <Text style={[s.modeLbl, { color: modeColor }]}>{modeLabel}</Text>
            </View>
          </View>

          {/* Right: connection + disconnect */}
          <View style={s.topRight}>
            <View style={s.connRow}>
              <View style={[s.connDot, { backgroundColor: connColor }]} />
              <Text style={[s.connTxt, { color: connColor }]}>
                {admin.status === 'connected'  ? serverIp
                 : admin.status === 'connecting' ? 'Connecting…'
                 : 'Offline'}
              </Text>
            </View>
            <TouchableOpacity onPress={handleDisconnect} style={s.discBtn}>
              <Text style={s.discTxt}>✕</Text>
            </TouchableOpacity>
          </View>
        </View>

        {/* ── Content ── */}
        <View style={s.content}>
          {activeTab === 'dashboard' && (
            <DashboardTab
              state      = {admin.state}
              devices    = {admin.devices}
              refreshing = {refreshing}
              onRefresh  = {handleRefresh}
              onMotion   = {admin.doMotion}
              onVote     = {admin.doVote}
              onClear    = {admin.doClear}
              onTimerStart    = {admin.timerStart}
              onTimerStop     = {admin.timerStop}
              onTimerEnd      = {admin.timerEnd}
              onTimerActivate = {() => admin.timerActivate(1, '')}
            />
          )}
          {activeTab === 'control' && (
            <ControlTab
              mode         = {mode}
              timer        = {admin.state.timer}
              timerConfig  = {admin.state.timer_config}
              onMotion     = {admin.doMotion}
              onVote       = {admin.doVote}
              onClear      = {admin.doClear}
              onActivate   = {admin.timerActivate}
              onStart      = {admin.timerStart}
              onStop       = {admin.timerStop}
              onDonate     = {admin.timerDonate}
              onEnd        = {admin.timerEnd}
              onOverride   = {admin.timerOverride}
              onSetSpeaker = {admin.setSpeaker}
            />
          )}
          {activeTab === 'devices' && (
            <DevicesTab
              devices    = {admin.devices}
              refreshing = {refreshing}
              onRefresh  = {handleRefresh}
            />
          )}
          {activeTab === 'config' && (
            <ConfigTab
              config       = {admin.config}
              onSaveOrg    = {admin.saveOrgName}
              onSaveTimer  = {admin.saveTimerCfg}
              onRefresh    = {admin.refreshConfig}
            />
          )}
          {activeTab === 'log' && (
            <LogTab
              log        = {admin.eventLog}
              onClear    = {admin.clearLog}
              refreshing = {refreshing}
              onRefresh  = {handleRefresh}
            />
          )}
        </View>

        {/* ── Bottom tab bar ── */}
        <View style={s.tabBar}>
          {TABS.map(tab => {
            const isActive = activeTab === tab.id;
            const showBadge = tab.id === 'log' && admin.unreadLog > 0 && !isActive;
            return (
              <TouchableOpacity
                key={tab.id}
                style={[s.tabItem, isActive && s.tabItemActive]}
                onPress={() => handleTabPress(tab.id)}
                activeOpacity={0.7}
              >
                <View style={s.tabIconWrap}>
                  <Text style={s.tabIcon}>{tab.icon}</Text>
                  {showBadge && (
                    <View style={s.badge}>
                      <Text style={s.badgeTxt}>
                        {admin.unreadLog > 99 ? '99+' : admin.unreadLog}
                      </Text>
                    </View>
                  )}
                </View>
                <Text style={[s.tabLabel, isActive && s.tabLabelActive]}>
                  {tab.label}
                </Text>
              </TouchableOpacity>
            );
          })}
        </View>

      </SafeAreaView>
    </>
  );
}

const s = StyleSheet.create({
  root:    { flex:1, backgroundColor:C.bg },

  topBar:  { flexDirection:'row', alignItems:'center', justifyContent:'space-between',
             paddingHorizontal:14, paddingVertical:10,
             borderBottomWidth:1, borderColor:C.border,
             backgroundColor:C.panel, gap:12 },
  topLeft: { flex:1, gap:3 },
  topOrg:  { fontSize:13, color:C.accent, fontWeight:'800', letterSpacing:1 },
  modeRow: { flexDirection:'row', alignItems:'center', gap:6 },
  modeDot: { width:7, height:7, borderRadius:4 },
  modeLbl: { fontSize:11, fontWeight:'700', letterSpacing:0.5 },
  topRight:{ alignItems:'flex-end', gap:4 },
  connRow: { flexDirection:'row', alignItems:'center', gap:5 },
  connDot: { width:7, height:7, borderRadius:4 },
  connTxt: { fontSize:11, fontWeight:'600' },
  discBtn: { paddingHorizontal:6, paddingVertical:2 },
  discTxt: { color:C.sub, fontSize:16 },

  content: { flex:1 },

  tabBar:       { flexDirection:'row', borderTopWidth:1, borderColor:C.border,
                  backgroundColor:C.panel, paddingBottom:6, paddingTop:2 },
  tabItem:      { flex:1, alignItems:'center', paddingVertical:6, gap:3 },
  tabItemActive:{ borderTopWidth:2, borderColor:C.accent },
  tabIconWrap:  { position:'relative' },
  tabIcon:      { fontSize:18 },
  tabLabel:     { fontSize:9, color:C.sub, fontWeight:'600', letterSpacing:0.8 },
  tabLabelActive:{ color:C.accent },
  badge:        { position:'absolute', top:-5, right:-10, backgroundColor:C.against,
                  borderRadius:8, minWidth:16, height:16,
                  justifyContent:'center', alignItems:'center', paddingHorizontal:3 },
  badgeTxt:     { color:'#fff', fontSize:9, fontWeight:'800' },
});
