// Scorelines as a box score prints them (the owner's ask, Dec. 2026): each
// match's sets from the winner's side, "6-4, 3-6, 7-6(5)" (a tiebreak's
// loser's points in brackets), and a match stopped unfinished from the side
// that was ahead.
//
// A game keeps them in `g.score`, one entry per court: `{ s: [[home, away],
// …], u }` (a set is [home games, away games] or, after a tiebreak, [home,
// away, loser's tiebreak points]; `u` a match stopped unfinished). Tennis's
// doubles point is `{ d: [three such entries] }`.

// One set from one side: "6-4" or "7-6(5)".
export const setText = (set, home) => {
  const [h, a, tb] = set;
  return `${home ? h : a}-${home ? a : h}${tb != null ? `(${tb})` : ''}`;
};
// Sets won by each side.
export function setsWon(sets) {
  let h = 0, a = 0;
  for (const [x, y] of sets) if (x !== y) x > y ? h++ : a++;
  return { h, a };
}
// Who is ahead in a match (sets, then games in the set being played): true
// for home, false for away, null when level.
export function leader(sets) {
  const w = setsWon(sets.slice(0, -1).concat(sets.length && isDone(sets[sets.length - 1]) ? [sets[sets.length - 1]] : []));
  if (w.h !== w.a) return w.h > w.a;
  const last = sets[sets.length - 1];
  if (!last || last[0] === last[1]) return null;
  return last[0] > last[1];
}
const isDone = ([h, a]) => Math.max(h, a) >= 6 && (Math.abs(h - a) >= 2 || Math.max(h, a) === 7);
// A court's line from the winner's side (or the leader's, unfinished):
// "6-4, 7-6(5)".
export function lineText(entry, homeWon) {
  if (!entry?.s?.length) return '';
  const side = homeWon ?? leader(entry.s) ?? true;
  return entry.s.map(x => setText(x, side)).join(', ');
}

// What the commissioner types for a court, from the winner's side (or the
// home side for a match stopped unfinished, marked "unf"): "6-4, 3-6, 7-6(5)".
// Returns { sets: [[w, l, tb?]…], u } or { error }.
export function parseLine(text) {
  let t = String(text || '').trim().toLowerCase();
  if (!t) return null;
  let u = false;
  if (/\b(unf|unfinished|dnf)\b\.?$/.test(t)) { u = true; t = t.replace(/\b(unf|unfinished|dnf)\b\.?$/, '').trim(); }
  const sets = [];
  for (const tok of t.split(/[,;\s]+/).filter(Boolean)) {
    const m = /^(\d{1,2})[-–](\d{1,2})(?:\((\d{1,2})\))?$/.exec(tok);
    if (!m) return { error: `"${tok}" isn't a set score (like 6-4 or 7-6(5)).` };
    sets.push(m[3] != null ? [+m[1], +m[2], +m[3]] : [+m[1], +m[2]]);
  }
  if (!sets.length) return null;
  return { sets, u };
}
// Parsed sets from one side (winner's, or home's) to [home, away] order.
export const toHomeAway = (sets, homeSide) => sets.map(([w, l, tb]) => (homeSide ? [w, l] : [l, w]).concat(tb != null ? [tb] : []));

// ---------- beach ----------

// The scoreline boxes of a dual: pairs 1 to 5. `court` is the line-score column.
export const SLOTS = [0, 1, 2, 3, 4].map(c => ({ key: `P${c + 1}`, name: `Pair ${c + 1}`, court: c }));
export const slotEntry = (score, sl) => score?.[sl.court] || null;
export function toScore(entries) {
  return entries.some(Boolean) ? entries.slice() : null;
}
// A finished set: to 21 (the third to 15), won by two.
const doneSet = ([h, a], i) => { const to = i === 2 ? 15 : 21, w = Math.max(h, a), l = Math.min(h, a); return w >= to && (w === to ? w - l >= 2 : w - l === 2); };
export function checkEntry(sl, sets, u) {
  if (u) return { error: 'every flight is played to the end' };
  for (const [i, x] of sets.entries()) if (x[2] != null || !doneSet(x, i)) return { error: `${x[1]}-${x[0]} isn't a finished set (to 21, the third to 15, won by two)` };
  const w = setsWon(sets);
  if (Math.max(w.h, w.a) !== 2 || Math.min(w.h, w.a) > 1 || w.h + w.a !== sets.length) return { error: 'a flight is best of three sets' };
  return { winner: w.h > w.a ? 'home' : 'away' };
}
// Sets and points for a dual, from complete scorelines.
export function totalsFrom(entries) {
  const t = { homeH: 0, awayH: 0, homeE: 0, awayE: 0 };
  for (const e of entries) if (e) for (const [h, a] of e.s) { t.homeE += h; t.awayE += a; h > a ? t.homeH++ : t.awayH++; }
  return t;
}
export const SETS_IN_LINE = true; // the line score holds each pair's sets won
