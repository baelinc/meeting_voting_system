// City of Sulphur Meeting Voting System v1.0
// Design tokens — matches the native display exactly

export const C = {
  bg:       '#08090d',
  panel:    '#0f1117',
  panel2:   '#13161e',
  border:   '#1c2130',
  border2:  '#252d40',
  text:     '#f0f2f7',
  sub:      '#6b7589',
  dim:      '#2a3040',
  accent:   '#d4a843',
  for:      '#1fbe5a',
  against:  '#e63b3b',
  abstain:  '#4a5568',
  motion:   '#f0a000',
  vote:     '#3a7ef5',
  timer:    '#22d3ee',
};

export const VOTE_COLOR: Record<string, string> = {
  for:     C.for,
  against: C.against,
  abstain: C.abstain,
};

export const VOTE_LABEL: Record<string, string> = {
  for:     'FOR',
  against: 'AGAINST',
  abstain: 'ABSTAIN',
};

export const MODE_COLOR: Record<string, string> = {
  idle:   C.sub,
  motion: C.motion,
  vote:   C.vote,
  timer:  C.timer,
};

export const MODE_LABEL: Record<string, string> = {
  idle:   'STANDBY',
  motion: 'MOTION MODE',
  vote:   'VOTE IN PROGRESS',
  timer:  'PUBLIC COMMENT',
};
