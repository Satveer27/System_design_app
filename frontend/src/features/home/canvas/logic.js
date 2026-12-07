import { createElement, Fragment } from 'react'

import { ClubCrest } from '@/components/club-crest'
import { difficultySurface } from '@/components/fixture-chip'
import { PlayerPhoto } from '@/components/player-portrait'

import { countdownTo, twoDigits } from '../countdown'
import { DCLogic } from '../dc-logic'

const HERO_ROWS = {
  FWD: { y: 168, xs: [450, 620, 790] },
  MID: { y: 288, xs: [385, 540, 700, 855] },
  DEF: { y: 400, xs: [450, 620, 790] },
  GK: { y: 510, xs: [620] }
};
const HERO_BENCH = { y: 620, xs: [470, 590, 710, 830] };
const CHEAP_BELOW = 6;
const IN_FORM_FROM = 5;
const OK = '#30D158';
const BAD = '#FF453A';

export default class Component extends DCLogic {
  constructor(props) {
    super(props);
    this.state = this.initState();
    this.dragInfo = null;
    this.railInfo = null;
  }


  initState() {
    const now = Date.now();
    return Object.assign(this.freshSquad(), {
      now, t0: now, teamMsg: '',
      dragId: null, dropId: null, touched: false, popIds: [], popKey: 0,
      anFilter: 'all', anSort: 'expected', favs: [],
      haIdx: 0, haOpen: false, haAuto: true, hMode: 'flat', hzOn: false, hxLive: false, hxSel: null, hIdx: 0, hfOpen: false
    });
  }

  // ---------- data
  pl(id) { return this.props.story.players[id]; }
  hasStory() { return !!(this.props.story && this.state.squad); }
  tone(pos) { return { GK: '#636366', DEF: '#8E8E93', MID: '#C7C7CC', FWD: '#F5F5F7' }[pos] || '#C7C7CC'; }
  photo(p, closeUp = true) { return createElement(PlayerPhoto, { code: p.code, name: p.name, position: p.position, closeUp }); }
  diffBg(d) { return ['#E5E5EA', '#E5E5EA', '#E5E5EA', '#8E8E93', '#3A3A3F', '#232327'][d] || '#8E8E93'; }
  diffFg(d) { return d >= 4 ? '#F5F5F7' : '#111113'; }
  price(p) { return '£' + p.price.toFixed(1) + 'm'; }
  crest(club, surface, crestClassName = 'size-[1.2em]') { return createElement(ClubCrest, { club, surface, className: 'gap-[0.4em]', crestClassName }); }
  meta(p, ...details) { return createElement(Fragment, null, this.crest(p.club), ' · ' + details.join(' · ')); }
  fixShort(p) {
    if (!p.fixtures.length) return 'None left';
    const fixtures = p.fixtures.map((f) => createElement('span', null, this.crest(f.opponent, 'dark', 'size-[1em]'), ' ' + f.venue));
    return createElement('span', { className: 'flex gap-[0.6em]' }, ...fixtures);
  }
  fixtureVals(p) {
    return p.fixtures.map((f) => {
      const chip = this.crest(f.opponent, difficultySurface(f.difficulty));
      return {
        opponent: this.crest(f.opponent), chip, venue: f.venue === 'H' ? 'Home' : 'Away', code: createElement(Fragment, null, chip, ' ' + f.venue),
        difficulty: String(f.difficulty), bg: this.diffBg(f.difficulty), fg: this.diffFg(f.difficulty)
      };
    });
  }
  seasonStats(p) {
    return [['Season points', p.points], ['Goals', p.goals], ['Assists', p.assists], ['Clean sheets', p.cleanSheets], ['Bonus', p.bonus]]
      .map((s) => ({ label: s[0], value: String(s[1]) }));
  }
  playerLabel(p) {
    const fitness = p.availability === 'out' ? ', out' : (p.availability === 'doubt' ? ', a doubt' : '');
    return p.name + ', ' + p.club.short_name + ' ' + p.position + ', ' + this.price(p) + ', FPL expects ' + p.expected.toFixed(1) + ' points' + fitness;
  }
  expectedTotal(starters, captainId) {
    return starters.reduce((t, p) => t + p.expected * (p.id === captainId ? 2 : 1), 0);
  }
  odo(v) {
    const t = Math.round(Math.max(0, Math.min(99.9, v)) * 10);
    return { hasTens: t >= 100, ot: -Math.floor(t / 100) + 'em', oi: -(Math.floor(t / 10) % 10) + 'em', od: -(t % 10) + 'em' };
  }

  freshSquad() {
    const story = this.props.story;
    return {
      squad: story ? story.squad : null,
      market: story ? story.market : [],
      starters: story ? story.starters : [],
      captain: story ? story.captain : null,
      selected: null,
      msg: ''
    };
  }

  squadIsCurrent() {
    const story = this.props.story;
    const st = this.state;
    return !!story && !!st.squad && st.squad.concat(st.market, st.favs).every((id) => story.players[id]);
  }

  // ---------- lifecycle
  componentDidMount() {
    this.onScroll = () => {
      if (this.raf) return;
      this.raf = requestAnimationFrame(() => { this.raf = 0; this.updateScroll(); });
    };
    document.addEventListener('scroll', this.onScroll, { passive: true, capture: true });
    window.addEventListener('resize', this.onScroll);
    this.timer = setInterval(() => this.setState({ now: Date.now() }), 1000);
    this.updateScroll();
    this.later = setTimeout(() => this.updateScroll(), 500);
    this.startDots();
    this.startHeroLoop();
  }

  componentDidUpdate(prevProps) {
    if (prevProps.story !== this.props.story && !this.squadIsCurrent()) {
      this.hxLast = null;
      this.setState(Object.assign(this.freshSquad(), { hxSel: null, popIds: [], dragId: null, dropId: null, favs: [] }));
    }
    this.updateScroll();
  }

  componentWillUnmount() {
    document.removeEventListener('scroll', this.onScroll, { capture: true });
    window.removeEventListener('resize', this.onScroll);
    clearInterval(this.timer);
    clearTimeout(this.later);
    if (this.raf) cancelAnimationFrame(this.raf);
    if (this.smRaf) cancelAnimationFrame(this.smRaf);
    if (this.dotsRaf) cancelAnimationFrame(this.dotsRaf);
    if (this.heroRaf) cancelAnimationFrame(this.heroRaf);
    if (this.dotsFit) window.removeEventListener('resize', this.dotsFit);
    if (this.dragCleanup) this.dragCleanup();
  }

  reduced() {
    try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { return false; }
  }

  clamp(v) { return Math.min(1, Math.max(0, v)); }

  setVar(el, name, val, smooth) {
    if (!this.sm) this.sm = new Map();
    let rec = this.sm.get(el);
    if (!rec) { rec = {}; this.sm.set(el, rec); }
    const unit = name === '--hx' ? 'px' : '';
    const r = rec[name];
    if (!r || !smooth) {
      rec[name] = { c: val, t: val, u: unit };
      el.style.setProperty(name, val.toFixed(4) + unit);
      return;
    }
    if (Math.abs(r.t - val) < 1e-5 && Math.abs(r.c - val) < 1e-5) return;
    r.t = val;
    if (!this.smRaf) this.smRaf = requestAnimationFrame(() => this.smoothStep());
  }

  smoothStep() {
    this.smRaf = 0;
    let active = false;
    this.sm.forEach((rec, el) => {
      Object.keys(rec).forEach((name) => {
        const r = rec[name];
        const d = r.t - r.c;
        const eps = r.u === 'px' ? 0.3 : 0.0006;
        if (Math.abs(d) <= eps) {
          if (r.c !== r.t) { r.c = r.t; el.style.setProperty(name, r.c.toFixed(4) + r.u); }
          return;
        }
        r.c += d * 0.13;
        el.style.setProperty(name, r.c.toFixed(4) + r.u);
        active = true;
      });
    });
    if (active) this.smRaf = requestAnimationFrame(() => this.smoothStep());
  }

  pinProgress(wrap, sticky) {
    const r = wrap.getBoundingClientRect();
    const total = Math.max(1, r.height - (sticky ? sticky.offsetHeight : 0));
    return this.clamp((56 - r.top) / total);
  }

  updateScroll() {
    const root = document.querySelector('[data-m-root]');
    if (!root) return;
    const vh = window.innerHeight || document.documentElement.clientHeight || 800;
    const vw = window.innerWidth || document.documentElement.clientWidth || 1440;
    const reduce = this.reduced();

    root.querySelectorAll('[data-fit]').forEach((el) => {
      const w = parseFloat(el.getAttribute('data-fit')) || 1;
      const sc = el.clientWidth / w;
      if (sc > 0) el.style.setProperty('--ws', sc.toFixed(4));
    });

    const mode = root.getAttribute('data-mode') || 'flat';
    const tall = root.getBoundingClientRect().height > vh + 80;
    const canPin = !reduce && vw >= 900 && vh >= 560 && vh <= 1600;
    const nextMode = canPin && (mode === 'pin' || tall) ? 'pin' : 'flat';
    if (nextMode !== mode) {
      root.setAttribute('data-mode', nextMode);
      if (this.sm) this.sm.clear();
      requestAnimationFrame(() => this.updateScroll());
      return;
    }
    const still = !tall || reduce;
    const pin = nextMode === 'pin';
    const sm = !still;

    if (this.state.hMode !== nextMode) this.setState({ hMode: nextMode });
    const hxw = root.querySelector('.hx-wrap');
    if (hxw) {
      if (reduce) {
        this.setVar(hxw, '--hz', 1, false);
        this.heroFlags(1, true);
      } else if (pin) {
        const z = this.pinProgress(hxw, hxw.querySelector('.hx-sticky'));
        this.setVar(hxw, '--hz', z, sm);
        this.heroFlags(z, false);
      }
    }

    const hero = root.querySelector('[data-hero]');
    if (hero) {
      const r = hero.getBoundingClientRect();
      this.setVar(root, '--rv', still ? 1 : this.clamp((56 - r.top) / 420), sm);
    }

    const travel = Math.min(vh, 1000) * 0.8;
    root.querySelectorAll('[data-scrub]').forEach((el) => {
      const r = el.getBoundingClientRect();
      const k = parseFloat(el.getAttribute('data-scrub')) || 1;
      this.setVar(el, '--p', still ? 1 : this.clamp((vh - r.top) / (travel * k)), sm);
    });

    const hd = root.querySelector('.hd-wrap');
    if (hd) this.setVar(hd, '--hs', pin ? Math.min(4, this.pinProgress(hd, hd.querySelector('.hd-sticky')) * 4.35) : 4, sm && pin);

    const mw = root.querySelector('.mw-wrap');
    if (mw) this.setVar(mw, '--mp', pin ? Math.min(1, this.pinProgress(mw, mw.querySelector('.mw-sticky')) * 1.06) : 1, sm && pin);

    const wrap = root.querySelector('.ch-wrap');
    if (wrap) {
      if (pin) {
        const cp = this.pinProgress(wrap, wrap.querySelector('.ch-sticky'));
        const ch = String(Math.min(3, Math.floor(cp * 4)));
        this.setVar(wrap, '--cp', cp, sm);
        if (wrap.getAttribute('data-ch') !== ch) wrap.setAttribute('data-ch', ch);
      } else {
        this.setVar(wrap, '--cp', 1, false);
        if (wrap.getAttribute('data-ch') !== 'all') wrap.setAttribute('data-ch', 'all');
      }
    }

    const hz = root.querySelector('.hz-wrap');
    if (hz) {
      const track = hz.querySelector('.hz-track');
      const sticky = hz.querySelector('.hz-sticky');
      if (pin && track && sticky) {
        const prog = this.pinProgress(hz, sticky);
        const dist = Math.max(0, track.scrollWidth - track.clientWidth);
        this.setVar(hz, '--hx', -prog * dist, sm);
      } else {
        this.setVar(hz, '--hx', 0, false);
      }
    }
  }

  startDots() {
    const cvs = Array.from(document.querySelectorAll('canvas[data-dots]'));
    if (!cvs.length) return;
    const reduce = this.reduced();
    const S = cvs.map((c) => ({ c, ctx: c.getContext ? c.getContext('2d') : null, mode: c.getAttribute('data-dots'), w: 0, h: 0, drawn: false }));
    const fit = () => S.forEach((st) => {
      const r = st.c.getBoundingClientRect();
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      st.w = r.width; st.h = r.height;
      st.c.width = Math.max(1, Math.round(r.width * dpr));
      st.c.height = Math.max(1, Math.round(r.height * dpr));
      if (st.ctx) st.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      st.drawn = false;
    });
    fit();
    this.dotsFit = fit;
    window.addEventListener('resize', fit);
    const sphere = [];
    for (let i = 0; i < 760; i++) {
      const y = 1 - (i / 759) * 2;
      const rr = Math.sqrt(Math.max(0, 1 - y * y));
      const th = i * 2.399963;
      sphere.push([Math.cos(th) * rr, y, Math.sin(th) * rr]);
    }
    const frame = (t) => {
      const vh = window.innerHeight || 800;
      const sc = document.scrollingElement || document.documentElement;
      const sy = sc ? sc.scrollTop : 0;
      if (!document.hidden) {
        S.forEach((st) => {
          if (!st.ctx || st.w < 2) return;
          const r = st.c.getBoundingClientRect();
          if ((r.bottom < -40 || r.top > vh + 40) && st.drawn) return;
          if (Math.abs(r.width - st.w) > 1 || Math.abs(r.height - st.h) > 1) fit();
          st.drawn = true;
          st.ctx.clearRect(0, 0, st.w, st.h);
          if (st.mode === 'field') this.drawField(st.ctx, st.w, st.h, t || 0, sy);
          else this.drawSphere(st.ctx, st.w, st.h, t || 0, sy, sphere);
        });
      }
      if (!reduce) this.dotsRaf = requestAnimationFrame(frame);
    };
    this.dotsRaf = requestAnimationFrame(frame);
  }

  drawField(g, w, h, t, sy) {
    const cols = 74, rows = 28, cam = 0.85, hor = h * 0.47;
    const ph = t * 0.00042 + sy * 0.0011;
    for (let j = 0; j < rows; j++) {
      const z = 0.7 + j * 0.16;
      const depth = 1 - j / rows;
      for (let i = 0; i < cols; i++) {
        const x = (i / (cols - 1) - 0.5) * 4.4;
        const y = 0.17 * Math.sin(x * 2.1 + ph * 2.2 + z * 1.4) * Math.cos(z * 0.8 - ph);
        const px = w / 2 + (x / z) * w * 0.38;
        if (px < -4 || px > w + 4) continue;
        const py = hor + ((cam - y) / z) * h * 0.42;
        if (py > h + 4) continue;
        const a = depth * 0.5 * Math.min(1, Math.max(0, (py - hor) / (h * 0.1)));
        if (a <= 0.01) continue;
        const sz = Math.max(0.8, 2.1 / z);
        g.fillStyle = 'rgba(245,245,247,' + a.toFixed(3) + ')';
        g.fillRect(px - sz / 2, py - sz / 2, sz, sz);
      }
    }
  }

  drawSphere(g, w, h, t, sy, pts) {
    const a = t * 0.00011 + sy * 0.00035;
    const tilt = 0.4;
    const ca = Math.cos(a), sa = Math.sin(a), ct = Math.cos(tilt), stl = Math.sin(tilt);
    const R = Math.min(w * 0.42, h * 0.62), cx = w / 2, cy = h / 2;
    for (let k = 0; k < pts.length; k++) {
      const p = pts[k];
      const x1 = p[0] * ca + p[2] * sa, z1 = -p[0] * sa + p[2] * ca;
      const y2 = p[1] * ct - z1 * stl, z2 = p[1] * stl + z1 * ct;
      const al = z2 > 0 ? 0.06 + 0.24 * z2 : 0.03 + 0.04 * (1 + z2);
      const sz = z2 > 0 ? 1.8 : 1.1;
      g.fillStyle = 'rgba(245,245,247,' + al.toFixed(3) + ')';
      g.fillRect(cx + x1 * R - sz / 2, cy + y2 * R - sz / 2, sz, sz);
    }
  }

  jump(i) {
    const root = document.querySelector('[data-m-root]');
    const wrap = root && root.querySelector('.ch-wrap');
    if (!wrap) return;
    const smooth = this.reduced() ? 'auto' : 'smooth';
    if (root.getAttribute('data-mode') === 'pin') {
      const r = wrap.getBoundingClientRect();
      const sticky = wrap.querySelector('.ch-sticky');
      const total = Math.max(1, r.height - (sticky ? sticky.offsetHeight : 0));
      const scroller = document.scrollingElement || document.documentElement;
      window.scrollTo({ top: scroller.scrollTop + r.top - 56 + ((i + 0.5) / 4) * total, behavior: smooth });
    } else {
      const panel = wrap.querySelector('.ch-panel[data-i="' + i + '"]');
      if (panel && panel.scrollIntoView) panel.scrollIntoView({ behavior: smooth, block: 'center' });
    }
  }

  // ---------- planner
  tapPlayer(id) {
    const s = this.state.selected;
    if (!s) { this.setState({ selected: id, msg: '', touched: true }); return; }
    if (s === id) { this.setState({ selected: null }); return; }
    this.swap(s, id);
  }

  swap(a, b) {
    if (!a || !b || a === b) return;
    const st = this.state.starters;
    const aIn = st.includes(a);
    const bIn = st.includes(b);
    if (aIn === bIn) { this.setState({ selected: b, msg: '' }); return; }
    const outId = aIn ? a : b;
    const inId = aIn ? b : a;
    const starters = st.map((id) => (id === outId ? inId : id));
    const captain = this.state.captain === outId ? inId : this.state.captain;
    const note = this.state.captain === outId ? ' The armband goes with the swap.' : '';
    this.setState({ starters, captain, selected: null, touched: true, popIds: [inId, outId], popKey: this.state.popKey + 1, msg: this.pl(inId).name + ' comes in for ' + this.pl(outId).name + '.' + note });
  }

  bringIn(candId) {
    const sel = this.state.selected;
    if (!sel) return;
    const squad = this.state.squad.map((id) => (id === sel ? candId : id));
    const market = this.state.market.map((id) => (id === candId ? sel : id));
    const starters = this.state.starters.map((id) => (id === sel ? candId : id));
    const captain = this.state.captain === sel ? candId : this.state.captain;
    this.setState({ squad, market, starters, captain, selected: candId, touched: true, popIds: [candId], popKey: this.state.popKey + 1, msg: this.pl(candId).name + ' in, ' + this.pl(sel).name + ' out.' });
  }

  onTokDown(e, id) {
    if (this.dragCleanup || (e.button !== undefined && e.button !== 0)) return;
    const el = e.currentTarget;
    const planner = el.closest('[data-planner]');
    if (!planner) return;
    const tr = el.getBoundingClientRect();
    this.dragInfo = { id, sx: e.clientX, sy: e.clientY, ox: e.clientX - tr.left, oy: e.clientY - tr.top, planner, started: false };
    const pointer = e.pointerId;
    const move = (ev) => { if (ev.pointerId === pointer) this.onDragMove(ev); };
    const up = (ev) => { if (ev.pointerId === pointer) { cleanup(); this.onDragEnd(); } };
    const cancel = (ev) => { if (ev.pointerId === pointer) { cleanup(); this.onDragCancel(); } };
    const cleanup = () => {
      document.removeEventListener('pointermove', move);
      document.removeEventListener('pointerup', up);
      document.removeEventListener('pointercancel', cancel);
      this.dragCleanup = null;
    };
    this.dragCleanup = cleanup;
    document.addEventListener('pointermove', move);
    document.addEventListener('pointerup', up);
    document.addEventListener('pointercancel', cancel);
  }

  onDragCancel() {
    this.dragInfo = null;
    this.setState({ dragId: null, dropId: null });
  }

  onDragMove(ev) {
    const d = this.dragInfo;
    if (!d) return;
    const dx = ev.clientX - d.sx;
    const dy = ev.clientY - d.sy;
    const pr = d.planner.getBoundingClientRect();
    d.planner.style.setProperty('--gx', (ev.clientX - pr.left - d.ox).toFixed(1) + 'px');
    d.planner.style.setProperty('--gy', (ev.clientY - pr.top - d.oy).toFixed(1) + 'px');
    if (!d.started) {
      if (Math.hypot(dx, dy) < 6) return;
      d.started = true;
      this.setState({ dragId: d.id, dropId: null, selected: null, touched: true });
    }
    const hit = document.elementFromPoint(ev.clientX, ev.clientY);
    const tok = hit && hit.closest ? hit.closest('[data-tok]') : null;
    let over = tok ? tok.getAttribute('data-tok') : null;
    if (over === d.id) over = null;
    if (over !== this.state.dropId) this.setState({ dropId: over });
  }

  onDragEnd() {
    const d = this.dragInfo;
    this.dragInfo = null;
    if (!d) return;
    if (!d.started) { this.tapPlayer(d.id); return; }
    const target = this.state.dropId;
    this.setState({ dragId: null, dropId: null });
    if (!target) return;
    const st = this.state.starters;
    if (st.includes(d.id) === st.includes(target)) {
      this.setState({ msg: 'Drag between the pitch and the bench to make a change.' });
      return;
    }
    this.swap(d.id, target);
  }

  runChecks(starters, squad) {
    const flags = new Set();
    const total = squad.reduce((t, p) => t + p.price, 0);
    const over = total - 100;
    const budgetOk = over <= 0.0001;
    const clubs = {};
    squad.forEach((p) => { clubs[p.club.short_name] = (clubs[p.club.short_name] || 0) + 1; });
    const busted = Object.keys(clubs).filter((c) => clubs[c] > 3);
    squad.forEach((p) => { if (busted.includes(p.club.short_name)) flags.add(p.id); });
    const need = { GK: 2, DEF: 5, MID: 5, FWD: 3 };
    const have = { GK: 0, DEF: 0, MID: 0, FWD: 0 };
    squad.forEach((p) => { have[p.position] += 1; });
    const shape = Object.keys(need).filter((k) => have[k] !== need[k]);
    squad.forEach((p) => { if (have[p.position] > need[p.position]) flags.add(p.id); });
    const xi = { GK: 0, DEF: 0, MID: 0, FWD: 0 };
    starters.forEach((p) => { xi[p.position] += 1; });
    const f = [];
    if (xi.GK !== 1) f.push('exactly 1 goalkeeper, has ' + xi.GK);
    if (xi.DEF < 3) f.push('at least 3 defenders');
    if (xi.FWD < 1) f.push('at least 1 forward');
    if (xi.DEF > 5) f.push('at most 5 defenders');
    if (xi.MID > 5) f.push('at most 5 midfielders');
    if (xi.FWD > 3) f.push('at most 3 forwards');
    const formation = xi.DEF + '-' + xi.MID + '-' + xi.FWD;
    const row = (label, ok, okText, badText, short) => ({ label, ok, bad: !ok, verdict: ok ? 'OK' : 'Problem', color: ok ? OK : BAD, detail: ok ? okText : badText, short });
    return {
      flags,
      formation,
      list: [
        row('Budget', budgetOk, '£' + total.toFixed(1) + 'm of £100.0m, £' + Math.max(0, 100 - total).toFixed(1) + 'm in the bank', '£' + over.toFixed(1) + 'm over the £100.0m budget', { label: 'Budget', value: '£' + total.toFixed(1) + 'm' }),
        row('Three per club', busted.length === 0, 'No club has more than three players', busted.map((c) => clubs[c] + ' players from ' + c).join(', ') + '. The limit is three.', { label: 'Three per club', value: 'OK' }),
        row('Squad shape', shape.length === 0, '2 GK, 5 DEF, 5 MID, 3 FWD', shape.map((k) => have[k] + ' ' + k + ' (needs ' + need[k] + ')').join(', '), { label: 'Squad', value: squad.length + ' of 15' }),
        row('Starting XI', f.length === 0, 'Formation ' + formation + ' is allowed', 'Needs ' + f.join(', ') + '.', { label: 'Formation', value: formation })
      ]
    };
  }

  benchOf(squad, starterIds) {
    return squad.filter((p) => !starterIds.includes(p.id)).sort((a, b) => (b.position === 'GK') - (a.position === 'GK'));
  }

  token(p, isStarter, flags, hintId) {
    const st = this.state;
    const sel = st.selected === p.id;
    const cap = isStarter && st.captain === p.id;
    const dragging = st.dragId === p.id;
    const target = st.dropId === p.id;
    const popped = st.popIds.includes(p.id);
    return {
      id: p.id, name: p.name, photo: this.photo(p),
      expected: p.expected.toFixed(1),
      isCaptain: cap, flagged: flags.has(p.id),
      doubt: p.availability !== 'fit', doubtText: p.availabilityLabel,
      doubtBg: p.availability === 'out' ? BAD : '#FFD60A',
      hint: !st.touched && p.id === hintId,
      ring: target ? '#F5F5F7' : (sel ? 'rgba(245,245,247,0.85)' : 'transparent'),
      sc: target ? '1.1' : '1', op: dragging ? '0.25' : '1',
      pop: popped ? (st.popKey % 2 ? 'pl-popA' : 'pl-popB') : '',
      pressed: sel ? 'true' : 'false',
      aria: this.playerLabel(p) + (cap ? ', captain' : '') + (isStarter ? '' : ', on the bench') + (flags.has(p.id) ? ', breaks a rule' : ''),
      onDown: (e) => this.onTokDown(e, p.id),
      onKey: (e) => { if (e && e.detail === 0) this.tapPlayer(p.id); }
    };
  }

  plannerVals() {
    const st = this.state;
    const squad = st.squad.map((id) => this.pl(id));
    const starters = st.starters.map((id) => this.pl(id));
    const bench = this.benchOf(squad, st.starters);
    const checks = this.runChecks(starters, squad);
    const byPos = (pos) => starters.filter((p) => p.position === pos);
    const hint = bench.find((p) => p.position !== 'GK');
    const mk = (list, isStarter) => list.map((p) => this.token(p, isStarter, checks.flags, isStarter || !hint ? null : hint.id));
    const selP = st.selected ? this.pl(st.selected) : null;
    const selIn = selP ? st.starters.includes(selP.id) : false;
    const canCap = !!(selP && selIn && st.captain !== selP.id);
    const dragP = st.dragId ? this.pl(st.dragId) : null;
    return {
      rowFwd: mk(byPos('FWD'), true), rowMid: mk(byPos('MID'), true), rowDef: mk(byPos('DEF'), true), rowGk: mk(byPos('GK'), true),
      bench: mk(bench, false),
      checks: checks.list, formation: checks.formation,
      expected: this.expectedTotal(starters, st.captain).toFixed(1),
      hasSel: !!selP, noSel: !selP,
      sel: selP ? Object.assign({
        name: selP.name, photo: this.photo(selP),
        meta: this.meta(selP, selP.position, this.price(selP)),
        status: selIn ? (st.captain === selP.id ? 'Starting · captain' : 'Starting') : 'On the bench',
        stats: this.seasonStats(selP), fix: this.fixtureVals(selP)
      }, this.odo(selP.expected)) : {},
      canCap: canCap, captainDisabled: !canCap, captainOpacity: canCap ? '1' : '0.45',
      makeCaptain: () => { if (canCap) this.setState({ captain: selP.id, msg: selP.name + ' has the armband. Their points count double.' }); },
      deselect: () => this.setState({ selected: null }),
      market: st.market.map((id) => {
        const m = this.pl(id);
        return {
          name: m.name, photo: this.photo(m), meta: this.meta(m, m.position), expected: m.expected.toFixed(1), price: this.price(m),
          disabled: !selP, opacity: selP ? '1' : '0.45',
          aria: selP ? 'Bring in ' + m.name + ' for ' + selP.name : 'Bring in ' + m.name + '. Select a player to replace first.',
          bring: () => this.bringIn(m.id)
        };
      }),
      msg: st.msg,
      reset: () => this.setState(Object.assign(this.freshSquad(), { msg: 'Squad reset.', popIds: [], dragId: null, dropId: null })),
      dragging: !!dragP,
      ghost: dragP ? { name: dragP.name, photo: this.photo(dragP) } : { name: '', photo: null }
    };
  }

  // ---------- analytics table
  analyticsVals() {
    const st = this.state;
    const story = this.props.story;
    const all = story.heroes.concat(story.market).map((id) => this.pl(id));
    const keep = (p) => {
      if (st.anFilter === 'cheap') return p.price < CHEAP_BELOW;
      if (st.anFilter === 'form') return p.form >= IN_FORM_FROM;
      if (st.anFilter === 'favs') return st.favs.includes(p.id);
      return true;
    };
    const key = st.anSort === 'price' ? 'price' : 'expected';
    const shown = all.filter(keep).sort((a, b) => b[key] - a[key]);
    const pos = {};
    shown.forEach((p, i) => { pos[p.id] = i; });
    const best = Math.max(1, ...all.map((p) => p.expected));
    const chip = (id, label) => ({
      label, pressed: st.anFilter === id ? 'true' : 'false',
      bg: st.anFilter === id ? '#F5F5F7' : 'transparent', fg: st.anFilter === id ? '#111113' : '#A1A1A6', bd: st.anFilter === id ? '#F5F5F7' : '#2C2C31',
      pick: () => this.setState({ anFilter: id })
    });
    return {
      chips: [chip('all', 'All'), chip('cheap', 'Under £6.0m'), chip('form', 'In form'), chip('favs', 'Favourites')],
      count: shown.length + (shown.length === 1 ? ' player' : ' players'),
      empty: shown.length === 0,
      emptyText: st.anFilter === 'favs' ? 'No favourites yet. Pick All and tap a star.' : 'No player here matches this filter.',
      sortPrice: () => this.setState({ anSort: 'price' }), sortXp: () => this.setState({ anSort: 'expected' }),
      priceCol: key === 'price' ? '#F5F5F7' : '#6E6E73', xpCol: key === 'expected' ? '#F5F5F7' : '#6E6E73',
      rows: all.map((p, i) => {
        const vis = pos[p.id] !== undefined;
        const y = (vis ? pos[p.id] : i) * 46;
        const fav = st.favs.includes(p.id);
        return {
          id: p.id, name: p.name, meta: this.meta(p, p.position), photo: this.photo(p),
          price: '£' + p.price.toFixed(1), form: p.form.toFixed(1), expected: p.expected.toFixed(1),
          bar: ((p.expected / best) * 100).toFixed(1) + '%',
          y: y + 'px', o: vis ? '1' : '0', sc: vis ? '1' : '0.97', pe: vis ? 'auto' : 'none', hidden: vis ? 'false' : 'true', inert: !vis,
          doubt: p.availability !== 'fit', doubtText: p.availabilityLabel,
          fix: this.fixtureVals(p),
          star: fav ? '1' : '0', starLabel: (fav ? 'Remove ' : 'Add ') + p.name + (fav ? ' from favourites' : ' to favourites'), starPressed: fav ? 'true' : 'false',
          toggle: () => {
            const favs = this.state.favs.includes(p.id) ? this.state.favs.filter((x) => x !== p.id) : this.state.favs.concat([p.id]);
            this.setState({ favs });
          }
        };
      })
    };
  }

  // ---------- hero: player story
  heroAVals() {
    const st = this.state;
    const story = this.props.story;
    const order = story.heroes;
    const flat = st.hMode !== 'pin';
    let idx = st.haIdx;
    let open = st.haOpen;
    if (flat) { idx = (st.hIdx || 0) % order.length; open = !!st.hfOpen; }
    else if (st.hzOn) { open = false; }
    else if (st.haAuto && !this.reduced()) {
      const t = Math.max(0, (st.now - st.t0) / 1000);
      idx = Math.floor(t / 10) % order.length;
      open = (t % 10) >= 4;
    }
    const p = this.pl(order[idx]);
    const manual = (changes) => this.setState(Object.assign({ haAuto: false, haIdx: idx, haOpen: open }, changes));
    const setOpen = (v) => (flat ? this.setState({ hfOpen: v }) : manual({ haOpen: v }));
    const pickK = (k) => {
      if (flat) { this.hu = 0; this.hAdv = false; this.setState({ hIdx: k, hfOpen: false }); }
      else manual({ haIdx: k, haOpen: true });
    };
    const calls = [
      ['Form', p.form.toFixed(1) + ' pts a game'],
      ['Price', this.price(p)],
      ['Owned by', p.ownership.toFixed(1) + '% of managers'],
      ['FPL expected points', p.expected.toFixed(1) + ' this gameweek'],
      ['Next three', this.fixShort(p)],
      ['Our Prediction', 'Arriving January']
    ];
    const fromClub = story.squad.filter((id) => this.pl(id).club.id === p.club.id).length;
    return Object.assign(this.hxVals(order[idx], flat), this.odo(p.expected), {
      open, closed: !open,
      px: open ? '-300px' : '0px',
      callO: open ? '0' : '1', callY: open ? '12px' : '0px',
      boxO: open ? '1' : '0', boxX: open ? '0px' : '60px', boxPE: open ? 'auto' : 'none',
      hintO: open ? '0' : '1',
      aria: open ? 'Close ' + p.name + "'s story" : 'Open ' + p.name + "'s story",
      toggle: () => setOpen(!open),
      close: () => setOpen(false),
      name: p.name, meta: this.meta(p, p.position, this.price(p)), photo: this.photo(p, false),
      c1: { label: calls[0][0], value: calls[0][1] }, c2: { label: calls[1][0], value: calls[1][1] }, c3: { label: calls[2][0], value: calls[2][1] },
      c4: { label: calls[3][0], value: calls[3][1] }, c5: { label: calls[4][0], value: calls[4][1] }, c6: { label: calls[5][0], value: calls[5][1] },
      lineOff: open ? '1' : '0', expanded: open ? 'true' : 'false',
      stats: this.seasonStats(p), fix: this.fixtureVals(p),
      form: p.form.toFixed(1), season: p.points + ' points this season',
      checks: [
        { t: 'Fits the budget', v: this.price(p) },
        { t: 'Club limit', v: createElement(Fragment, null, fromClub + ' of 3 ', this.crest(p.club)) },
        { t: 'Position', v: p.position }
      ],
      players: order.map((id, k) => {
        const q = this.pl(id);
        const on = k === idx;
        return { name: q.name, photo: this.photo(q), pressed: on ? 'true' : 'false', bg: on ? '#F5F5F7' : 'transparent', fg: on ? '#000000' : '#A1A1A6', bd: on ? '#F5F5F7' : '#2C2C31', pick: () => pickK(k) };
      })
    });
  }

  heroSquad() {
    const story = this.props.story;
    const squad = story.squad.map((id) => this.pl(id));
    const starters = story.starters.map((id) => this.pl(id));
    return { squad, starters, bench: this.benchOf(squad, story.starters) };
  }

  hxPos() {
    const { starters, bench } = this.heroSquad();
    const pos = {};
    const signing = this.signingId();
    const side = (p) => (p.id === signing ? -1 : (p.id === this.props.story.captain ? 1 : 0));
    Object.keys(HERO_ROWS).forEach((position) => {
      const row = HERO_ROWS[position];
      const inRow = starters.filter((p) => p.position === position).sort((a, b) => side(a) - side(b));
      inRow.forEach((p, k) => { pos[p.id] = [row.xs[k], row.y]; });
    });
    bench.forEach((p, k) => { pos[p.id] = [HERO_BENCH.xs[k], HERO_BENCH.y]; });
    return pos;
  }

  heroToken(p, at, onBench, sel, flat) {
    const story = this.props.story;
    const cap = story.captain === p.id;
    const out = p.availability === 'out';
    return {
      left: (at[0] - (onBench ? 55 : 50)).toFixed(2) + 'px', top: (at[1] - (onBench ? 20.46 : 27.28)).toFixed(2) + 'px',
      name: p.name, photo: this.photo(p),
      expected: onBench && out ? 'Out' : p.expected.toFixed(1),
      isCaptain: cap, isSigning: p.id === this.signingId(), out,
      doubt: p.availability === 'doubt', doubtText: p.availabilityLabel,
      pressed: sel === p.id ? 'true' : 'false',
      ring: sel === p.id ? '0 0 0 2px #F5F5F7' : '0 0 0 0 rgba(0, 0, 0, 0)',
      aria: this.playerLabel(p) + (cap ? ', captain' : '') + (onBench ? ', on the bench' : ''),
      pick: () => {
        const next = this.state.hxSel === p.id ? null : p.id;
        if (flat && next && (this.hu < 8 || this.hu > 13.5)) { this.hu = 8; this.hAdv = false; }
        this.setState({ hxSel: next });
      }
    };
  }

  hxVals(id, flat) {
    const st = this.state;
    const story = this.props.story;
    const pos = this.hxPos();
    const { starters, bench } = this.heroSquad();
    const at = pos[id] || pos[story.captain];
    const sel = st.hxSel && pos[st.hxSel] ? st.hxSel : null;
    if (sel) this.hxLast = sel;
    const show = pos[this.hxLast] ? this.hxLast : story.captain;
    const q = this.pl(show);
    const sp = pos[show];
    const onBench = sp[1] >= 600;
    const left = sp[0] <= 620 ? sp[0] + 34 : sp[0] - 34 - 232;
    const top = onBench ? sp[1] - 214 : Math.max(56, Math.min(470, sp[1] - 70));
    let status = show === story.captain ? 'Your captain' : (onBench ? 'On your bench' : 'In your starting XI');
    if (q.availability === 'out') status = 'Out this week';
    else if (q.availability === 'doubt') status = q.availabilityLabel === 'Doubt' ? 'A doubt this week' : q.availabilityLabel + ' chance of playing';
    return {
      tx: String(at[0]), ty: String(at[1]),
      camPE: st.hxLive ? 'auto' : 'none', closePE: st.hxLive ? 'none' : 'auto', pickPE: (st.hzOn || st.hxLive) ? 'none' : 'auto',
      camOff: !st.hxLive, closeOff: !!st.hxLive, pickOff: !!(st.hzOn || st.hxLive),
      starters: starters.map((p) => this.heroToken(p, pos[p.id], false, sel, flat)),
      bench: bench.map((p) => this.heroToken(p, pos[p.id], true, sel, flat)),
      side: this.heroSideVals(pos),
      sceneLabel: "The landing scene. It opens on one player's card with his form, price, ownership, FPL's expected points and next three fixtures. Scrolling pulls the camera back until he is one token on a pitch of 15 real players, with the bench below, FPL's expected score for the eleven, rule checks, a list of cheap players, a sample tier list and a sample scorecard around it.",
      pop: {
        l: left + 'px', t: top + 'px', o: sel ? '1' : '0', y: sel ? '0px' : '10px', sc: sel ? '1' : '0.96', pe: sel ? 'auto' : 'none', hidden: sel ? 'false' : 'true', inert: !sel,
        name: q.name, meta: this.meta(q, q.position, this.price(q)), status,
        form: q.form.toFixed(1), expected: q.expected.toFixed(1), owned: q.ownership.toFixed(1) + '%',
        fix: this.fixtureVals(q),
        close: () => this.setState({ hxSel: null })
      }
    };
  }

  // ---------- hero: cards around the pitch
  cheapPlayers() {
    const story = this.props.story;
    return story.squad.concat(story.market).map((id) => this.pl(id))
      .filter((p) => p.price < CHEAP_BELOW)
      .sort((a, b) => b.expected - a.expected);
  }

  signingId() {
    const story = this.props.story;
    const starters = this.cheapPlayers().filter((p) => story.starters.includes(p.id) && p.id !== story.captain);
    const signing = ['MID', 'FWD', 'DEF'].map((position) => starters.find((p) => p.position === position)).find(Boolean);
    return signing ? signing.id : null;
  }

  heroTiers(starters) {
    const taken = [];
    const take = (order) => {
      const picked = starters.filter((p) => !taken.includes(p)).sort(order).slice(0, 2);
      taken.push(...picked);
      return picked;
    };
    const tiers = [take((a, b) => b.expected - a.expected), take((a, b) => b.points - a.points), take((a, b) => a.ownership - b.ownership)];
    return tiers.flat().map((p) => ({ name: p.name, photo: this.photo(p) }));
  }

  heroSideVals(pos) {
    const story = this.props.story;
    const { squad, starters } = this.heroSquad();
    const signing = this.signingId();
    const cheap = this.cheapPlayers();
    const listed = cheap.filter((p) => p.id === signing).concat(cheap.filter((p) => p.id !== signing)).slice(0, 4);
    const checks = this.runChecks(starters, squad);
    const problems = checks.list.filter((c) => c.bad).length;
    const total = this.expectedTotal(starters, story.captain);
    const digits = Math.round(total * 10);
    const share = (p) => (p.expected * (p.id === story.captain ? 2 : 1)) / Math.max(total, 0.1);
    const sAt = signing ? pos[signing] : null;
    const cAt = pos[story.captain];
    return {
      count: listed.length + ' of ' + (story.squad.length + story.market.length),
      rows: listed.map((p, k) => ({
        at: (0.62 + k * 0.04).toFixed(2), bg: p.id === signing ? '#1C1C1F' : 'transparent',
        name: p.name, meta: this.meta(p, p.position), photo: this.photo(p), price: this.price(p), expected: p.expected.toFixed(1)
      })),
      tier: this.heroTiers(starters),
      formation: checks.formation,
      total: { tens: -Math.floor(digits / 100) + 'em', units: -((Math.floor(digits / 10) % 10) || 10) + 'em', tenths: -(digits % 10) + 'em' },
      shares: starters.slice().sort((a, b) => share(b) - share(a)).map((p) => ({
        width: (share(p) * 100).toFixed(2) + '%', tone: this.tone(p.position), opacity: p.id === story.captain ? '1' : '0.7'
      })),
      verdict: problems === 0 ? 'All clear' : problems + (problems === 1 ? ' problem' : ' problems'),
      verdictTone: problems === 0 ? OK : BAD,
      checks: checks.list.map((c, k) => ({
        at: (0.66 + k * 0.04).toFixed(2), line: k === checks.list.length - 1 ? '0' : '1px solid #2A2A2F',
        ok: c.ok, bad: c.bad, label: c.short.label, value: c.ok ? c.short.value : 'Problem'
      })),
      signingLine: sAt ? 'M274 148 C 320 148, ' + (sAt[0] - 63) + ' ' + sAt[1] + ', ' + (sAt[0] - 25) + ' ' + sAt[1] : '',
      signingDot: sAt ? { left: (sAt[0] - 30) + 'px', top: (sAt[1] - 5) + 'px' } : { left: '-100px', top: '-100px' },
      captainLine: 'M966 112 C 860 112, ' + (cAt[0] + 120) + ' ' + (cAt[1] - 40) + ', ' + (cAt[0] + 26) + ' ' + (cAt[1] - 10),
      captainDot: { left: (cAt[0] + 21) + 'px', top: (cAt[1] - 15) + 'px' }
    };
  }

  heroFlags(z, flat) {
    const st = this.state;
    const ch = {};
    const live = z > 0.8;
    if (live !== !!st.hxLive) ch.hxLive = live;
    if (!live && st.hxSel && !flat) ch.hxSel = null;
    const on = !flat && z > 0.015;
    if (on && !st.hzOn) {
      let idx = st.haIdx;
      if (st.haAuto && !this.reduced()) idx = Math.floor(Math.max(0, (st.now - st.t0) / 1000) / 10) % 5;
      this.hzAuto = st.haAuto;
      Object.assign(ch, { hzOn: true, haIdx: idx, haAuto: false, haOpen: false });
    } else if (!on && st.hzOn) {
      ch.hzOn = false;
      if (this.hzAuto) { ch.haAuto = true; ch.t0 = Date.now() - (st.haIdx || 0) * 10000; }
    }
    if (Object.keys(ch).length) this.setState(ch);
  }

  startHeroLoop() {
    if (this.reduced()) return;
    this.hu = 0;
    this.hAdv = false;
    const loop = (t) => {
      const last = this.hT == null ? t : this.hT;
      this.hT = t;
      const dt = Math.min(0.1, Math.max(0, (t - last) / 1000));
      const root = document.querySelector('[data-m-root]');
      const w = root ? root.querySelector('.hx-wrap') : null;
      if (w && root.getAttribute('data-mode') !== 'pin' && !document.hidden) {
        const r = w.getBoundingClientRect();
        const vh = window.innerHeight || 800;
        if (r.bottom > 0 && r.top < vh) this.heroFlatStep(dt, w);
      } else {
        this.hzLast = undefined;
      }
      this.heroRaf = requestAnimationFrame(loop);
    };
    this.heroRaf = requestAnimationFrame(loop);
  }

  heroFlatStep(dt, w) {
    const st = this.state;
    if (!(st.hxSel || st.hfOpen)) {
      let u = (this.hu || 0) + dt;
      if (u >= 13.5 && !this.hAdv) { this.hAdv = true; this.setState({ hIdx: ((st.hIdx || 0) + 1) % 5 }); }
      if (u >= 16) { u -= 16; this.hAdv = false; }
      this.hu = u;
    }
    const u = this.hu || 0;
    const ss = (x) => x * x * (3 - 2 * x);
    const z = u < 4.5 ? 0 : u < 8 ? ss((u - 4.5) / 3.5) : u < 13.5 ? 1 : 1 - ss((u - 13.5) / 2.5);
    if (this.hzLast === undefined || Math.abs(z - this.hzLast) > 1e-4) {
      w.style.setProperty('--hz', z.toFixed(4));
      this.hzLast = z;
    }
    this.heroFlags(z, true);
  }

  // ---------- render
  deadlineVals() {
    const upcoming = this.props.gameweek;
    const names = upcoming
      ? { gwLong: 'Gameweek ' + upcoming.gameweek, gwShort: 'GW' + upcoming.gameweek, gwSlug: 'gw' + upcoming.gameweek }
      : { gwLong: 'Next gameweek', gwShort: 'Next GW', gwSlug: 'next' };
    const left = upcoming ? countdownTo(upcoming.deadline_time, this.state.now) : null;
    if (!left) {
      const cdLabel = upcoming ? names.gwLong + ' deadline has passed' : this.props.deadlineNote;
      return Object.assign(names, { cdLabel, cdShort: '', cdD: '--', cdH: '--', cdM: '--', cdS: '--' });
    }
    return Object.assign(names, {
      cdLabel: names.gwLong + ' deadline in',
      cdShort: left.days + 'd ' + twoDigits(left.hours) + 'h ' + twoDigits(left.minutes) + 'm',
      cdD: twoDigits(left.days), cdH: twoDigits(left.hours), cdM: twoDigits(left.minutes), cdS: twoDigits(left.seconds)
    });
  }

  followVals() {
    if (!this.hasStory()) return [0, 1, 2].map(() => ({ name: 'A player you follow', meta: '' }));
    return this.props.story.heroes.slice(0, 3).map((id) => {
      const p = this.pl(id);
      return { name: p.name, meta: this.meta(p, p.position) };
    });
  }

  renderVals() {
    const st = this.state;
    const words = ['explained.', 'compared.', 'planned.', 'predicted.'];
    const still = this.reduced();
    const idx = still ? 0 : Math.floor(st.now / 3000) % words.length;
    const rot = words.map((t, i) => {
      const on = i === idx;
      const prev = i === (idx + words.length - 1) % words.length;
      return { t, hidden: on ? 'false' : 'true', o: on ? '1' : '0', y: on ? '0' : (prev ? '-45%' : '45%'), b: on ? '0px' : '10px' };
    });
    const ready = this.hasStory();
    return Object.assign(this.deadlineVals(), {
      rot,
      gameweekSection: this.props.gameweekSection,
      accountEntry: this.props.accountEntry,
      navMenu: this.props.navMenu,
      storyFallback: this.props.storyFallback,
      hasStory: ready, noStory: !ready,
      follow: this.followVals(),
      teamMsg: st.teamMsg, hasTeamMsg: !!st.teamMsg,
      submitTeam: (e) => {
        e.preventDefault();
        let v = '';
        try { v = String(e.target.elements.teamId.value || '').trim(); } catch (err) { v = ''; }
        if (!/^\d{1,10}$/.test(v)) { this.setState({ teamMsg: 'Team IDs are numbers only, like 4120337.' }); return; }
        this.setState({ teamMsg: 'Demo: team ' + v + ' would load here. Try the squad above.' });
        const target = document.getElementById('try');
        if (target && target.scrollIntoView) target.scrollIntoView({ behavior: this.reduced() ? 'auto' : 'smooth', block: 'start' });
      },
      jump0: () => this.jump(0), jump1: () => this.jump(1), jump2: () => this.jump(2), jump3: () => this.jump(3),
      an: ready ? this.analyticsVals() : { chips: [], rows: [], count: '', empty: true, emptyText: 'Players appear here once they load.' },
      pl: ready ? this.plannerVals() : {},
      ha: ready ? this.heroAVals() : {}
    });
  }
}
