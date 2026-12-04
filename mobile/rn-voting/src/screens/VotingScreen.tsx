// VotingScreen.tsx
// Main voting screen for council members.
// Shows current mode, vote buttons, motion status, timer, and tally.

import React, { useState, useEffect, useRef } from 'react';
import {
  View, Text, TouchableOpacity, StyleSheet,
  ScrollView, Vibration, Animated,
} from 'react-native';
import { C, VOTE_COLOR, MODE_COLOR, MODE_LABEL } from '../theme';
import type { ServerState } from '../useServer';

interface Props {
  seat:        string;
  isPresident: boolean;
  state:       ServerState;
  status:      string;
  onVote:      (button: 'for' | 'against' | 'abstain') => Promise<any>;
  onMotion?:   () => void;
  onStartVote?: () => void;
  onClear?:    () => void;
  onBack:      () => void;
}

function fmtTime(s: number) {
  s = Math.max(0, Math.floor(s));
  return `${Math.floor(s / 60)}:${(s % 60).toString().padStart(2, '0')}`;
}

export default function VotingScreen({
  seat, isPresident, state, status, onVote,
  onMotion, onStartVote, onClear, onBack,
}: Props) {
  const [myVote,    setMyVote]    = useState<string | null>(null);
  const [feedback,  setFeedback]  = useState('');
  const fadeAnim = useRef(new Animated.Value(0)).current;

  const mode    = state.mode;
  const votes   = state.votes;
  const motion  = state.motion;
  const timer   = state.timer;
  const members = state.members;

  const myName = members.find(m => m.district === seat)?.name || `Seat ${seat}`;
  const modeColor = MODE_COLOR[mode] || C.sub;

  // Reset my vote when mode changes to idle
  useEffect(() => {
    if (mode === 'idle') setMyVote(null);
  }, [mode]);

  // Sync my vote from server state
  useEffect(() => {
    const serverVote = votes[seat];
    if (serverVote && serverVote !== myVote) setMyVote(serverVote);
  }, [votes, seat]);

  const showFeedback = (msg: string) => {
    setFeedback(msg);
    Animated.sequence([
      Animated.timing(fadeAnim, { toValue: 1, duration: 150, useNativeDriver: true }),
      Animated.delay(1400),
      Animated.timing(fadeAnim, { toValue: 0, duration: 300, useNativeDriver: true }),
    ]).start();
  };

  const handleVote = async (button: 'for' | 'against' | 'abstain') => {
    if (mode !== 'vote' && mode !== 'motion') return;
    Vibration.vibrate(40);
    const r = await onVote(button);
    if (r?.status === 'ok') {
      setMyVote(button);
      const labels = { for: '✓ FOR', against: '✗ AGAINST', abstain: '— ABSTAIN' };
      showFeedback(`Voted: ${labels[button]}`);
    } else {
      showFeedback('Vote not accepted');
    }
  };

  // Tally
  const tally = { for: 0, against: 0, abstain: 0 };
  Object.values(votes).forEach(v => { if (v && v in tally) tally[v as keyof typeof tally]++; });
  const totalVoted = tally.for + tally.against + tally.abstain;

  const canVote = mode === 'vote' || mode === 'motion';

  return (
    <View style={s.root}>

      {/* Header */}
      <View style={s.header}>
        <TouchableOpacity onPress={onBack} style={s.backBtn}>
          <Text style={s.backTxt}>← CHANGE SEAT</Text>
        </TouchableOpacity>
        <View style={[s.modeBadge, { borderColor: modeColor }]}>
          <View style={[s.modeDot, { backgroundColor: modeColor }]} />
          <Text style={[s.modeTxt, { color: modeColor }]}>
            {MODE_LABEL[mode] || mode.toUpperCase()}
          </Text>
        </View>
        <View style={[s.connDot, {
          backgroundColor: status === 'connected' ? C.for : C.against
        }]} />
      </View>

      {/* Seat name */}
      <View style={s.nameRow}>
        <Text style={s.seatName}>{myName}</Text>
        {isPresident && <Text style={s.presLabel}>★ PRESIDENT</Text>}
        <Text style={s.seatSub}>Seat {seat}</Text>
      </View>

      <ScrollView contentContainerStyle={s.scroll} showsVerticalScrollIndicator={false}>

        {/* ── TIMER mode ── */}
        {mode === 'timer' && timer.active && (
          <View style={s.timerCard}>
            <Text style={s.timerLabel}>PUBLIC COMMENT — TIME REMAINING</Text>
            {timer.speaker_name ? (
              <Text style={s.timerSpeaker}>{timer.speaker_name}</Text>
            ) : null}
            <Text style={[
              s.timerClock,
              { color: timer.remaining_seconds <= 0 ? C.against
                       : timer.running ? C.timer : C.sub }
            ]}>
              {fmtTime(timer.remaining_seconds)}
            </Text>
            {/* Progress bar */}
            <View style={s.pbTrack}>
              <View style={[
                s.pbBar,
                {
                  width: `${Math.round((timer.remaining_seconds / (timer.total_seconds || 1)) * 100)}%`,
                  backgroundColor: timer.remaining_seconds / timer.total_seconds < 0.15
                    ? C.against : C.timer,
                }
              ]} />
            </View>
            {timer.donations > 0 && (
              <Text style={s.timerDon}>
                +{timer.donations} time donation{timer.donations !== 1 ? 's' : ''}
              </Text>
            )}
          </View>
        )}

        {/* ── MOTION mode ── */}
        {mode === 'motion' && (
          <View style={s.motionCard}>
            <View style={[s.motionSlot, motion.mover && s.motionSlotFilled]}>
              <View style={[s.motionFlag, { backgroundColor: C.motion }]}>
                <Text style={[s.motionFlagTxt, { color: '#000' }]}>MOTION</Text>
              </View>
              <Text style={s.motionMember}>
                {motion.mover
                  ? `${motion.mover.name} (Seat ${motion.mover.district})`
                  : 'Awaiting motion…'}
              </Text>
            </View>
            <View style={[s.motionSlot, motion.seconder && s.motionSlotFilled]}>
              <View style={[s.motionFlag, { backgroundColor: C.bg, borderWidth: 1, borderColor: C.motion }]}>
                <Text style={[s.motionFlagTxt, { color: C.motion }]}>SECOND</Text>
              </View>
              <Text style={s.motionMember}>
                {motion.seconder
                  ? `${motion.seconder.name} (Seat ${motion.seconder.district})`
                  : 'Awaiting second…'}
              </Text>
            </View>
            <Text style={s.motionHint}>
              Press FOR to make or second the motion
            </Text>
          </View>
        )}

        {/* ── VOTE tally ── */}
        {mode === 'vote' && (
          <View style={s.tallyRow}>
            {(['for', 'against', 'abstain'] as const).map(v => (
              <View key={v} style={s.tallyBlock}>
                <View style={[s.tallyCircle, {
                  borderColor: VOTE_COLOR[v],
                  backgroundColor: `${VOTE_COLOR[v]}22`,
                }]}>
                  <Text style={[s.tallyNum, { color: VOTE_COLOR[v] }]}>
                    {tally[v]}
                  </Text>
                </View>
                <Text style={[s.tallyLbl, { color: VOTE_COLOR[v] }]}>
                  {v.toUpperCase()}
                </Text>
              </View>
            ))}
            <View style={s.tallyBlock}>
              <View style={[s.tallyCircle, { borderColor: C.sub, backgroundColor: C.panel }]}>
                <Text style={[s.tallyNum, { color: C.sub, fontSize: 18 }]}>
                  {totalVoted}/5
                </Text>
              </View>
              <Text style={[s.tallyLbl, { color: C.sub }]}>VOTED</Text>
            </View>
          </View>
        )}

        {/* ── VOTE BUTTONS ── */}
        <View style={[s.voteSection, !canVote && s.voteSectionDim]}>
          {!canVote && (
            <Text style={s.waitingTxt}>
              {mode === 'idle'   ? 'Waiting for secretary to start a motion or vote…'
               : mode === 'timer' ? 'Public comment in progress'
               : 'System not in voting mode'}
            </Text>
          )}

          {/* FOR */}
          <TouchableOpacity
            style={[
              s.voteBtn,
              { borderColor: C.for, backgroundColor: myVote === 'for' ? C.for : C.panel },
              !canVote && s.voteBtnDim,
            ]}
            onPress={() => handleVote('for')}
            disabled={!canVote}
            activeOpacity={0.75}
          >
            <Text style={[s.voteBtnIcon, { color: myVote === 'for' ? '#fff' : C.for }]}>✓</Text>
            <Text style={[s.voteBtnTxt, { color: myVote === 'for' ? '#fff' : C.for }]}>FOR</Text>
            {mode === 'motion' && !motion.mover && (
              <Text style={s.voteBtnSub}>Make motion</Text>
            )}
            {mode === 'motion' && motion.mover && !motion.seconder && seat !== motion.mover.district && (
              <Text style={s.voteBtnSub}>Second motion</Text>
            )}
          </TouchableOpacity>

          {/* AGAINST */}
          <TouchableOpacity
            style={[
              s.voteBtn,
              { borderColor: C.against, backgroundColor: myVote === 'against' ? C.against : C.panel },
              !canVote && s.voteBtnDim,
              { marginTop: 12 },
            ]}
            onPress={() => handleVote('against')}
            disabled={!canVote}
            activeOpacity={0.75}
          >
            <Text style={[s.voteBtnIcon, { color: myVote === 'against' ? '#fff' : C.against }]}>✗</Text>
            <Text style={[s.voteBtnTxt, { color: myVote === 'against' ? '#fff' : C.against }]}>AGAINST</Text>
          </TouchableOpacity>

          {/* ABSTAIN */}
          <TouchableOpacity
            style={[
              s.voteBtn,
              { borderColor: C.abstain, backgroundColor: myVote === 'abstain' ? C.abstain : C.panel },
              !canVote && s.voteBtnDim,
              { marginTop: 12 },
            ]}
            onPress={() => handleVote('abstain')}
            disabled={!canVote}
            activeOpacity={0.75}
          >
            <Text style={[s.voteBtnIcon, { color: myVote === 'abstain' ? '#fff' : C.sub }]}>—</Text>
            <Text style={[s.voteBtnTxt, { color: myVote === 'abstain' ? '#fff' : C.sub }]}>ABSTAIN</Text>
          </TouchableOpacity>

          {/* My current vote indicator */}
          {myVote && (
            <View style={[s.myVoteRow, { borderColor: VOTE_COLOR[myVote] }]}>
              <Text style={[s.myVoteTxt, { color: VOTE_COLOR[myVote] }]}>
                Your vote: {myVote.toUpperCase()}
              </Text>
              <Text style={s.myVoteHint}>Tap another button to change</Text>
            </View>
          )}
        </View>

        {/* ── PRESIDENT CONTROLS ── */}
        {isPresident && (
          <View style={s.presSection}>
            <Text style={s.presSectionTitle}>★ PRESIDENT CONTROLS</Text>
            <View style={s.presGrid}>
              <TouchableOpacity style={[s.presBtn, { borderColor: C.motion }]}
                                onPress={onMotion} activeOpacity={0.8}>
                <Text style={[s.presBtnTxt, { color: C.motion }]}>⚑ MOTION</Text>
              </TouchableOpacity>
              <TouchableOpacity style={[s.presBtn, { borderColor: C.vote }]}
                                onPress={onStartVote} activeOpacity={0.8}>
                <Text style={[s.presBtnTxt, { color: C.vote }]}>✓ START VOTE</Text>
              </TouchableOpacity>
              <TouchableOpacity style={[s.presBtn, { borderColor: C.against }]}
                                onPress={onClear} activeOpacity={0.8}>
                <Text style={[s.presBtnTxt, { color: C.against }]}>✕ CLEAR ALL</Text>
              </TouchableOpacity>
            </View>
          </View>
        )}

      </ScrollView>

      {/* Feedback toast */}
      <Animated.View style={[s.toast, { opacity: fadeAnim }]}>
        <Text style={s.toastTxt}>{feedback}</Text>
      </Animated.View>

    </View>
  );
}

const s = StyleSheet.create({
  root:       { flex: 1, backgroundColor: C.bg },
  header:     { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between',
                paddingHorizontal: 16, paddingTop: 52, paddingBottom: 10,
                borderBottomWidth: 1, borderColor: C.border },
  backBtn:    { paddingVertical: 4 },
  backTxt:    { color: C.sub, fontSize: 11, letterSpacing: 0.5 },
  modeBadge:  { flexDirection: 'row', alignItems: 'center', gap: 8,
                borderWidth: 1, borderRadius: 6, paddingHorizontal: 12, paddingVertical: 4 },
  modeDot:    { width: 8, height: 8, borderRadius: 4 },
  modeTxt:    { fontWeight: '700', fontSize: 12, letterSpacing: 1 },
  connDot:    { width: 10, height: 10, borderRadius: 5 },
  nameRow:    { alignItems: 'center', paddingVertical: 14,
                borderBottomWidth: 1, borderColor: C.border },
  seatName:   { fontSize: 24, fontWeight: '800', color: C.text, letterSpacing: 1 },
  seatSub:    { fontSize: 12, color: C.sub, marginTop: 2 },
  presLabel:  { fontSize: 11, color: C.accent, fontWeight: '700', letterSpacing: 1 },
  scroll:     { padding: 16, paddingBottom: 40 },

  // Timer
  timerCard:  { backgroundColor: C.panel, borderRadius: 12, borderWidth: 1,
                borderColor: C.timer, padding: 20, alignItems: 'center', marginBottom: 16 },
  timerLabel: { fontSize: 11, color: C.sub, letterSpacing: 1.5,
                textTransform: 'uppercase', marginBottom: 4 },
  timerSpeaker: { fontSize: 18, fontWeight: '700', color: C.timer, marginBottom: 8 },
  timerClock: { fontSize: 64, fontWeight: '800', letterSpacing: 2, marginVertical: 4 },
  pbTrack:    { width: '90%', height: 8, backgroundColor: C.border,
                borderRadius: 4, overflow: 'hidden', marginTop: 8 },
  pbBar:      { height: '100%', borderRadius: 4 },
  timerDon:   { color: C.sub, fontSize: 12, marginTop: 8 },

  // Motion
  motionCard: { backgroundColor: C.panel, borderRadius: 12, borderWidth: 1,
                borderColor: C.border, marginBottom: 16, overflow: 'hidden' },
  motionSlot: { flexDirection: 'row', alignItems: 'center', padding: 14,
                borderBottomWidth: 1, borderColor: C.border },
  motionSlotFilled: { backgroundColor: '#1a1200' },
  motionFlag: { paddingHorizontal: 10, paddingVertical: 6,
                borderRadius: 5, marginRight: 14 },
  motionFlagTxt: { fontWeight: '800', fontSize: 12, letterSpacing: 1 },
  motionMember:  { flex: 1, color: C.text, fontSize: 15, fontWeight: '600' },
  motionHint:    { color: C.sub, fontSize: 12, textAlign: 'center',
                   paddingVertical: 10 },

  // Tally
  tallyRow:   { flexDirection: 'row', justifyContent: 'center', gap: 12,
                marginBottom: 16 },
  tallyBlock: { alignItems: 'center', gap: 6 },
  tallyCircle:{ width: 56, height: 56, borderRadius: 28, borderWidth: 2,
                justifyContent: 'center', alignItems: 'center' },
  tallyNum:   { fontSize: 22, fontWeight: '800' },
  tallyLbl:   { fontSize: 10, fontWeight: '700', letterSpacing: 1 },

  // Vote buttons
  voteSection:    { gap: 0, marginBottom: 20 },
  voteSectionDim: { opacity: 0.5 },
  waitingTxt:     { color: C.sub, fontSize: 13, textAlign: 'center',
                    marginBottom: 16, lineHeight: 20 },
  voteBtn:        { borderWidth: 2, borderRadius: 12, paddingVertical: 22,
                    alignItems: 'center', flexDirection: 'row',
                    justifyContent: 'center', gap: 12 },
  voteBtnDim:     { opacity: 0.4 },
  voteBtnIcon:    { fontSize: 28, fontWeight: '800' },
  voteBtnTxt:     { fontSize: 22, fontWeight: '800', letterSpacing: 2 },
  voteBtnSub:     { fontSize: 11, color: C.sub, position: 'absolute', bottom: 6 },
  myVoteRow:      { marginTop: 14, borderWidth: 1, borderRadius: 8, padding: 12,
                    alignItems: 'center' },
  myVoteTxt:      { fontWeight: '700', fontSize: 15, letterSpacing: 1 },
  myVoteHint:     { color: C.sub, fontSize: 11, marginTop: 4 },

  // President controls
  presSection:    { marginTop: 8, borderTopWidth: 1, borderColor: C.border, paddingTop: 16 },
  presSectionTitle: { color: C.accent, fontSize: 11, fontWeight: '700',
                      letterSpacing: 2, marginBottom: 12, textAlign: 'center' },
  presGrid:       { flexDirection: 'row', gap: 8 },
  presBtn:        { flex: 1, borderWidth: 1, borderRadius: 8, paddingVertical: 12,
                    alignItems: 'center', backgroundColor: C.panel },
  presBtnTxt:     { fontWeight: '700', fontSize: 12, letterSpacing: 0.5 },

  // Toast
  toast:  { position: 'absolute', bottom: 40, left: 40, right: 40,
             backgroundColor: C.panel2, borderRadius: 10, paddingVertical: 14,
             paddingHorizontal: 20, alignItems: 'center', elevation: 8,
             shadowColor: '#000', shadowOffset: { width: 0, height: 4 },
             shadowOpacity: 0.4, shadowRadius: 8 },
  toastTxt: { color: C.text, fontWeight: '700', fontSize: 15 },
});
