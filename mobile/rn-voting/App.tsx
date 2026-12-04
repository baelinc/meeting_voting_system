// App.tsx
// Root component. Manages setup → voting navigation.

import React, { useState, useCallback } from 'react';


import SetupScreen  from './src/screens/SetupScreen';
import VotingScreen from './src/screens/VotingScreen';
import { useServer } from './src/useServer';

export default function App() {
  const [serverIp,     setServerIp]     = useState<string | null>(null);
  const [seat,         setSeat]         = useState<string>('');
  const [isPresident,  setIsPresident]  = useState(false);
  const [screen,       setScreen]       = useState<'setup' | 'voting'>('setup');

  const {
    state, status, connect,
    castVote,
    doMotion, doVote, doClear,
  } = useServer(serverIp);

  const handleConnect = useCallback((ip: string, s: string, pres: boolean) => {
    setServerIp(ip);
    setSeat(s);
    setIsPresident(pres);
    connect(ip);
    setScreen('voting');
  }, [connect]);

  const handleBack = useCallback(() => {
    setScreen('setup');
    setServerIp(null);
  }, []);

  // Keep president status in sync with server state
  const actuallyPresident = state.president_district === seat;

  return (
    <>
      <StatusBar style="light" backgroundColor="#08090d" />
      {screen === 'setup' ? (
        <SetupScreen onConnect={handleConnect} />
      ) : (
        <VotingScreen
          seat         = {seat}
          isPresident  = {actuallyPresident}
          state        = {state}
          status       = {status}
          onVote       = {(button) => castVote(seat, button)}
          onMotion     = {doMotion}
          onStartVote  = {doVote}
          onClear      = {doClear}
          onBack       = {handleBack}
        />
      )}
    </>
  );
}
