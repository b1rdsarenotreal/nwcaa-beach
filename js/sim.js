// Beach volleyball dual simulator. A dual is five pairs' matches ("flights"),
// pair 1 a team's best pair down to pair 5. Every flight is played out, best
// of three sets (to 21, 21 and 15, each won by two, rally scoring); the team
// that wins three or more flights wins the dual (3-2, 4-1 or 5-0). Each pair's
// strength comes from the team's ratings: ATK (attack and siding out, stored
// as `off`), SRV (serving and ball control, `pit`) and DEF (blocking and
// defense, `def`), with the lower pairs a few points below the top one.
//
// The result keeps the field names the rest of the app uses for every game:
// homeLine / awayLine are the SETS each team won in each flight (flight i is
// line[i]: 2-0, 2-1, 1-2 or 0-2), R is flights won, H is sets won and E is
// points scored, `innings` the number of flights (always 5) and `score`
// each pair's set scores ({ s: [[home, away], …] }, js/scoreline.js).
// A simulation is only a suggestion — the commissioner reviews and saves it.

import { rng as makeRng } from './util.js?v=20261214174539';

export const OVR_WEIGHTS = { off: 0.4, pit: 0.3, def: 0.3 };
const ovrExact = t => t.off * OVR_WEIGHTS.off + t.pit * OVR_WEIGHTS.pit + t.def * OVR_WEIGHTS.def;
export function ovr(t) { return Math.round(ovrExact(t)); }

export const FLIGHTS = 5, SET_TO = 21, THIRD_TO = 15;
// The engine's set columns are flights here; SETS stays for code that reads it.
export const SETS = FLIGHTS;
export const FLIGHTS_TO_WIN = Math.floor(FLIGHTS / 2) + 1;
const SIDEOUT = 0.6;  // side-out rate between equal pairs
const TALENT = 110;   // rating points per unit of log-odds (lower = fewer upsets)
const DEPTH = [0, -2, -4, -6, -8]; // each pair against the team's top pair

function sideoutProb(recv, serve, recvHome, vol) {
  const x = Math.log(SIDEOUT / (1 - SIDEOUT))
    + ((recv.off - serve.def) * 0.55 + (recv.pit - serve.pit) * 0.45) / TALENT / vol
    + (recvHome ? 0.015 : 0);
  return 1 / (1 + Math.exp(-x));
}

function playSet(pairs, to, server, neutral, vol, r) {
  const pts = { home: 0, away: 0 };
  let srv = server;
  while (!((pts.home >= to || pts.away >= to) && Math.abs(pts.home - pts.away) >= 2)) {
    const recv = srv === 'home' ? 'away' : 'home';
    const winner = r() < sideoutProb(pairs[recv], pairs[srv], recv === 'home' && !neutral, vol) ? recv : srv;
    pts[winner]++;
    srv = winner; // the pair that wins the rally serves next
    if (pts.home + pts.away > 200) break; // never happens; a guard
  }
  return pts;
}

// A pair: the team's ratings, moved by its place in the lineup and a little
// form on the day.
const pairOf = (t, i, r) => { const d = DEPTH[i] + (r() - 0.5) * 4; return { off: t.off + d, pit: t.pit + d, def: t.def + d }; };

export function simulateGame(homeTeam, awayTeam, game = {}, { seed, volatility = 1 } = {}) {
  const r = makeRng(seed);
  const neutral = !!game.neutral;
  const homeLine = [], awayLine = [];
  const won = { home: 0, away: 0 }, pts = { home: 0, away: 0 }, sets = { home: 0, away: 0 };
  const score = []; // each pair's set scores (js/scoreline.js)
  for (let f = 0; f < FLIGHTS; f++) {
    const pairs = { home: pairOf(homeTeam, f, r), away: pairOf(awayTeam, f, r) };
    const w = { home: 0, away: 0 }, line = [];
    for (let set = 1; set <= 3 && w.home < 2 && w.away < 2; set++) {
      const p = playSet(pairs, set === 3 ? THIRD_TO : SET_TO, r() < 0.5 ? 'home' : 'away', neutral, volatility, r);
      pts.home += p.home; pts.away += p.away;
      line.push([p.home, p.away]);
      w[p.home > p.away ? 'home' : 'away']++;
    }
    homeLine.push(w.home); awayLine.push(w.away);
    score.push({ s: line });
    sets.home += w.home; sets.away += w.away;
    won[w.home > w.away ? 'home' : 'away']++;
  }
  return {
    homeLine, awayLine,
    home: { R: won.home, H: sets.home, E: pts.home },
    away: { R: won.away, H: sets.away, E: pts.away },
    innings: FLIGHTS, runRule: false, score,
  };
}

// Sets and points for a score entered by hand: the sets come from the flights
// entered; points are about 20 a set won and 15 a set lost, a little either way.
export function estimateHitsErrors(homeTeam, awayTeam, game, homeLine, awayLine, { seed } = {}) {
  const r = makeRng(seed ?? 1);
  const sum = l => l.reduce((a, b) => a + (Number(b) || 0), 0);
  const hs = sum(homeLine), as = sum(awayLine);
  const pts = (w, l) => Math.round(w * (19.5 + r() * 2) + l * (14 + r() * 3));
  return { home: { H: hs, E: pts(hs, as) }, away: { H: as, E: pts(as, hs) } };
}

// Home team's chance to win the dual: a logistic fit to simulated duals (see
// tests): a team 10 points better wins about 79%, 20 points better about 94%.
export const WP_SLOPE = 0.135, WP_HOME = 0.065;
export function winProbability(homeTeam, awayTeam, game = {}, { volatility = 1 } = {}) {
  const d = ovrExact(homeTeam) - ovrExact(awayTeam);
  const x = (WP_SLOPE * d) / volatility + (game.neutral ? 0 : WP_HOME);
  return 1 / (1 + Math.exp(-x));
}

// Slower check of the formula above by simulating the matchup.
export function simulatedWinRate(homeTeam, awayTeam, game = {}, opts = {}, n = 2000) {
  let wins = 0;
  for (let i = 0; i < n; i++) { const res = simulateGame(homeTeam, awayTeam, game, { ...opts, seed: i * 7919 + 1 }); if (res.home.R > res.away.R) wins++; }
  return wins / n;
}
