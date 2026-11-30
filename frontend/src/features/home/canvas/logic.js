import { DCLogic } from '../dc-logic'

export default class Component extends DCLogic {
  constructor(props) {
    super(props);
    this.state = this.initState();
    this.dragInfo = null;
    this.railInfo = null;
  }

  variant() { return 'A'; }

  initState() {
    const now = Date.now();
    return Object.assign(this.freshSquad(), {
      now, t0: now, teamMsg: '',
      dragId: null, dropId: null, touched: false, popIds: [], popKey: 0,
      anFilter: 'all', anSort: 'xp', favs: ['moreau', 'haddad'],
      haIdx: 0, haOpen: false, haAuto: true, hMode: 'flat', hzOn: false, hxLive: false, hxSel: null, hIdx: 0, hfOpen: false,
      hbFilter: 'all', hbSel: null, hbFavs: []
    });
  }

  // ---------- data
  db() {
    if (this._db) return this._db;
    const P = (id, name, club, pos, price, xp, pred, own, num, extra) => Object.assign(
      { id, name, club, pos, price, xp, pred, own, num, status: 'fit', chance: 100, rising: false, hist: [], br: [] }, extra || {});
    const list = [
      P('moreau', 'Moreau', 'MCI', 'FWD', 13.5, 6.9, 7.4, 48.2, 9, { hist: [6, 9, 2, 13, 8, 5], br: [['Plays 60+', 1.9], ['Goals', 3.4], ['Assists', 0.8], ['Bonus', 1.3]] }),
      P('varela', 'Varela', 'LIV', 'MID', 12.5, 6.4, 6.1, 39.5, 11, { hist: [8, 3, 10, 2, 6, 8], br: [['Plays 60+', 1.9], ['Goals', 2.3], ['Assists', 1.1], ['Clean sheet', 0.2], ['Bonus', 0.6]] }),
      P('haddad', 'Haddad', 'ARS', 'MID', 8.5, 5.8, 6.3, 31.0, 8, { rising: true, hist: [2, 8, 12, 3, 9, 13], br: [['Plays 60+', 1.9], ['Goals', 2.1], ['Assists', 1.2], ['Clean sheet', 0.4], ['Bonus', 0.7]] }),
      P('ferreira', 'Ferreira', 'ARS', 'DEF', 6.0, 4.7, 5.1, 22.4, 4, { hist: [6, 1, 8, 2, 6, 7], br: [['Plays 60+', 1.8], ['Clean sheet', 1.8], ['Goals', 0.6], ['Assists', 0.4], ['Bonus', 0.5]] }),
      P('akande', 'Akande', 'LIV', 'FWD', 7.0, 4.8, 4.4, 9.8, 19, { hist: [2, 5, 2, 7, 2, 7], br: [['Plays 60+', 1.7], ['Goals', 1.9], ['Assists', 0.5], ['Bonus', 0.3]] }),
      P('lindgren', 'Lindgren', 'LIV', 'DEF', 5.5, 3.9, 3.4, 12.1, 26, { status: 'doubt', chance: 75, hist: [6, 2, 1, 6, 2, 2], br: [['Plays 60+', 1.4], ['Clean sheet', 1.0], ['Goals', 0.3], ['Assists', 0.3], ['Bonus', 0.4]] }),
      P('mensah', 'Mensah', 'NEW', 'DEF', 5.0, 3.7, 3.6, 7.3, 5, { hist: [2, 6, 1, 6, 2, 6], br: [['Plays 60+', 1.8], ['Clean sheet', 1.2], ['Goals', 0.2], ['Assists', 0.2], ['Bonus', 0.2]] }),
      P('achterberg', 'Achterberg', 'BOU', 'DEF', 4.5, 3.1, 0.0, 4.4, 15, { status: 'out', chance: 0, hist: [2, 6, 2, 1, 6, 0], br: [['Suspended', 0]] }),
      P('doyle', 'Doyle', 'CRY', 'DEF', 4.0, 2.8, 3.0, 6.0, 3, { hist: [2, 6, 1, 2, 6, 3], br: [['Plays 60+', 1.8], ['Clean sheet', 0.8], ['Goals', 0.1], ['Assists', 0.1], ['Bonus', 0.2]] }),
      P('brandt', 'Brandt', 'AVL', 'MID', 7.5, 4.6, 4.3, 11.6, 10, { hist: [5, 2, 3, 8, 2, 6], br: [['Plays 60+', 1.8], ['Goals', 1.5], ['Assists', 0.6], ['Clean sheet', 0.1], ['Bonus', 0.3]] }),
      P('sorensen', 'Sørensen', 'BHA', 'MID', 6.5, 4.1, 4.5, 6.8, 7, { hist: [3, 7, 2, 5, 6, 6], br: [['Plays 60+', 1.9], ['Goals', 1.5], ['Assists', 0.6], ['Clean sheet', 0.2], ['Bonus', 0.3]] }),
      P('kerr', 'Kerr', 'EVE', 'MID', 5.1, 3.8, 4.2, 8.4, 17, { rising: true, hist: [2, 3, 7, 5, 6, 8], br: [['Plays 60+', 1.9], ['Goals', 1.3], ['Assists', 0.6], ['Clean sheet', 0.3], ['Bonus', 0.1]] }),
      P('quaye', 'Quaye', 'BRE', 'FWD', 5.6, 3.9, 4.0, 5.2, 14, { rising: true, hist: [2, 6, 2, 5, 7, 5], br: [['Plays 60+', 1.8], ['Goals', 1.6], ['Assists', 0.4], ['Bonus', 0.2]] }),
      P('calloway', 'Calloway', 'BRE', 'GK', 4.5, 3.6, 3.7, 14.0, 1, { hist: [3, 6, 2, 3, 7, 3], br: [['Plays 60+', 2.0], ['Clean sheet', 1.2], ['Saves', 0.4], ['Bonus', 0.1]] }),
      P('oduya', 'Oduya', 'FUL', 'GK', 4.0, 2.9, 2.8, 3.9, 13, { hist: [2, 3, 6, 2, 1, 5], br: [['Plays 60+', 2.0], ['Clean sheet', 0.4], ['Saves', 0.3], ['Bonus', 0.1]] }),
      P('nwosu', 'Nwosu', 'LIV', 'MID', 6.0, 4.9, 5.2, 4.7, 24, { rising: true, hist: [5, 6, 3, 8, 6, 7], br: [['Plays 60+', 1.8], ['Goals', 1.8], ['Assists', 0.9], ['Clean sheet', 0.3], ['Bonus', 0.4]] }),
      P('rocha', 'Rocha', 'MCI', 'FWD', 9.5, 5.6, 5.9, 17.2, 18, { hist: [9, 2, 7, 6, 8, 6], br: [['Plays 60+', 1.7], ['Goals', 2.8], ['Assists', 0.7], ['Bonus', 0.7]] }),
      P('teale', 'Teale', 'CRY', 'MID', 5.5, 4.2, 4.0, 2.1, 20, { hist: [3, 5, 2, 6, 4, 5], br: [['Plays 60+', 1.8], ['Goals', 1.2], ['Assists', 0.6], ['Clean sheet', 0.2], ['Bonus', 0.2]] }),
      P('ivers', 'Ivers', 'BHA', 'DEF', 4.5, 3.9, 3.8, 3.3, 2, { hist: [6, 1, 2, 7, 2, 6], br: [['Plays 60+', 1.8], ['Clean sheet', 1.2], ['Goals', 0.3], ['Assists', 0.3], ['Bonus', 0.2]] })
    ];
    const fx = {
      MCI: [['FUL', 'H', 2], ['NEW', 'A', 3], ['BOU', 'H', 2]], LIV: [['MCI', 'A', 5], ['BHA', 'H', 3], ['AVL', 'A', 4]],
      ARS: [['CHE', 'H', 4], ['BOU', 'A', 2], ['FUL', 'H', 2]], EVE: [['CRY', 'A', 3], ['BOU', 'H', 2], ['NFO', 'H', 2]],
      BRE: [['BOU', 'A', 2], ['MUN', 'H', 3], ['CRY', 'A', 3]], CRY: [['EVE', 'H', 2], ['NEW', 'A', 4], ['BRE', 'H', 3]],
      BHA: [['TOT', 'H', 3], ['LIV', 'A', 4], ['FUL', 'H', 2]], NEW: [['TOT', 'A', 3], ['CRY', 'H', 2], ['LIV', 'H', 4]],
      AVL: [['BHA', 'H', 3], ['MCI', 'A', 5], ['CHE', 'H', 4]], BOU: [['FUL', 'H', 2], ['EVE', 'A', 2], ['BRE', 'H', 2]],
      FUL: [['MCI', 'A', 5], ['ARS', 'A', 4], ['BHA', 'H', 3]]
    };
    const map = {};
    list.forEach((p) => {
      p.form = p.hist.reduce((t, v) => t + v, 0) / p.hist.length;
      p.fix = fx[p.club] || [];
      map[p.id] = p;
    });
    this._db = { list, map };
    return this._db;
  }

  pl(id) { return this.db().map[id]; }
  tone(pos) { return { GK: '#636366', DEF: '#8E8E93', MID: '#C7C7CC', FWD: '#F5F5F7' }[pos] || '#C7C7CC'; }
  diffBg(d) { return ['#E5E5EA', '#E5E5EA', '#E5E5EA', '#8E8E93', '#3A3A3F', '#232327'][d] || '#8E8E93'; }
  diffFg(d) { return d >= 4 ? '#F5F5F7' : '#111113'; }
  fixShort(p) { return p.fix.map((f) => f[0] + ' ' + f[1]).join(' · '); }
  odo(v) {
    const x = Math.max(0, Math.min(9.9, v));
    const i = Math.floor(x + 1e-6);
    const d = Math.round((x - i) * 10) % 10;
    return { i: (-i) + 'em', d: (-d) + 'em' };
  }
  spark(hist, w, h) {
    const max = 14;
    return hist.map((v, k) => (k * (w / (hist.length - 1))).toFixed(1) + ',' + (h - (v / max) * h).toFixed(1)).join(' ');
  }
  segColors() { return ['#F5F5F7', '#C7C7CC', '#8E8E93', '#636366', '#48484A']; }
  segs(p) {
    const tot = p.br.reduce((t, b) => t + b[1], 0) || 1;
    const cols = this.segColors();
    return p.br.map((b, k) => ({ label: b[0], val: b[1].toFixed(1), w: ((b[1] / tot) * 100).toFixed(1) + '%', bw: Math.min(100, (b[1] / 3.5) * 100).toFixed(1) + '%', c: cols[k % cols.length] }));
  }

  baseSquadIds() { return ['calloway', 'oduya', 'ferreira', 'lindgren', 'mensah', 'achterberg', 'doyle', 'varela', 'haddad', 'brandt', 'sorensen', 'kerr', 'moreau', 'akande', 'quaye']; }

  freshSquad() {
    return {
      squad: this.baseSquadIds(),
      market: ['nwosu', 'rocha', 'teale', 'ivers'],
      starters: ['calloway', 'ferreira', 'lindgren', 'mensah', 'varela', 'haddad', 'brandt', 'sorensen', 'moreau', 'akande', 'quaye'],
      captain: 'moreau',
      selected: null,
      msg: ''
    };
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

  componentDidUpdate() { this.updateScroll(); }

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
    if (this.railCleanup) this.railCleanup();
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

  deadline() {
    const raw = this.props.deadline;
    if (raw) {
      const t = Date.parse(raw);
      if (!isNaN(t)) return t;
    }
    const now = new Date(this.state.now);
    const d = new Date(now);
    d.setHours(11, 0, 0, 0);
    d.setDate(now.getDate() + ((6 - now.getDay() + 7) % 7));
    if (d.getTime() <= now.getTime()) d.setDate(d.getDate() + 7);
    return d.getTime();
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
    squad.forEach((p) => { clubs[p.club] = (clubs[p.club] || 0) + 1; });
    const busted = Object.keys(clubs).filter((c) => clubs[c] > 3);
    squad.forEach((p) => { if (busted.includes(p.club)) flags.add(p.id); });
    const need = { GK: 2, DEF: 5, MID: 5, FWD: 3 };
    const have = { GK: 0, DEF: 0, MID: 0, FWD: 0 };
    squad.forEach((p) => { have[p.pos] += 1; });
    const shape = Object.keys(need).filter((k) => have[k] !== need[k]);
    squad.forEach((p) => { if (have[p.pos] > need[p.pos]) flags.add(p.id); });
    const xi = { GK: 0, DEF: 0, MID: 0, FWD: 0 };
    starters.forEach((p) => { xi[p.pos] += 1; });
    const f = [];
    if (xi.GK !== 1) f.push('exactly 1 goalkeeper, has ' + xi.GK);
    if (xi.DEF < 3) f.push('at least 3 defenders');
    if (xi.FWD < 1) f.push('at least 1 forward');
    if (xi.DEF > 5) f.push('at most 5 defenders');
    if (xi.MID > 5) f.push('at most 5 midfielders');
    if (xi.FWD > 3) f.push('at most 3 forwards');
    const row = (label, ok, okText, badText) => ({ label, ok, bad: !ok, verdict: ok ? 'OK' : 'Problem', color: ok ? '#30D158' : '#FF453A', detail: ok ? okText : badText });
    return {
      flags,
      formation: xi.DEF + '-' + xi.MID + '-' + xi.FWD,
      bank: Math.max(0, 100 - total),
      list: [
        row('Budget', budgetOk, '£' + total.toFixed(1) + 'm of £100.0m, £' + Math.max(0, 100 - total).toFixed(1) + 'm in the bank', '£' + over.toFixed(1) + 'm over the £100.0m budget'),
        row('Three per club', busted.length === 0, 'No club has more than three players', busted.map((c) => clubs[c] + ' players from ' + c).join(', ') + '. The limit is three.'),
        row('Squad shape', shape.length === 0, '2 GK, 5 DEF, 5 MID, 3 FWD', shape.map((k) => have[k] + ' ' + k + ' (needs ' + need[k] + ')').join(', ')),
        row('Starting XI', f.length === 0, 'Formation ' + xi.DEF + '-' + xi.MID + '-' + xi.FWD + ' is allowed', 'Needs ' + f.join(', ') + '.')
      ]
    };
  }

  token(p, isStarter, flags) {
    const st = this.state;
    const sel = st.selected === p.id;
    const cap = isStarter && st.captain === p.id;
    const dragging = st.dragId === p.id;
    const target = st.dropId === p.id;
    const popped = st.popIds.includes(p.id);
    return {
      id: p.id, name: p.name, num: String(p.num), tone: this.tone(p.pos),
      pred: p.pred.toFixed(1), price: '£' + p.price.toFixed(1),
      isCaptain: cap, flagged: flags.has(p.id),
      doubt: p.status !== 'fit', doubtText: p.status === 'out' ? 'Out' : p.chance + '%',
      doubtBg: p.status === 'out' ? '#FF453A' : '#FFD60A',
      hint: !st.touched && p.id === 'kerr' && !isStarter,
      ring: target ? '#F5F5F7' : (sel ? 'rgba(245,245,247,0.85)' : 'transparent'),
      sc: target ? '1.1' : '1', op: dragging ? '0.25' : '1',
      pop: popped ? (st.popKey % 2 ? 'pl-popA' : 'pl-popB') : '',
      pressed: sel ? 'true' : 'false',
      aria: p.name + ', ' + p.club + ' ' + p.pos + ', £' + p.price.toFixed(1) + 'm, predicted ' + p.pred.toFixed(1) + ' points' + (cap ? ', captain' : '') + (isStarter ? '' : ', on the bench') + (flags.has(p.id) ? ', breaks a rule' : ''),
      onDown: (e) => this.onTokDown(e, p.id),
      onKey: (e) => { if (e && e.detail === 0) this.tapPlayer(p.id); }
    };
  }

  plannerVals() {
    const st = this.state;
    const squad = st.squad.map((id) => this.pl(id));
    const starters = st.starters.map((id) => this.pl(id));
    const bench = squad.filter((p) => !st.starters.includes(p.id)).sort((a, b) => (b.pos === 'GK') - (a.pos === 'GK'));
    const checks = this.runChecks(starters, squad);
    const byPos = (pos) => starters.filter((p) => p.pos === pos);
    const mk = (list, isStarter) => list.map((p) => this.token(p, isStarter, checks.flags));
    let proj = starters.reduce((t, p) => t + p.pred, 0);
    let projF = starters.reduce((t, p) => t + p.xp, 0);
    const capP = starters.find((p) => p.id === st.captain);
    if (capP) { proj += capP.pred; projF += capP.xp; }
    const selP = st.selected ? this.pl(st.selected) : null;
    const selIn = selP ? st.starters.includes(selP.id) : false;
    const canCap = !!(selP && selIn && st.captain !== selP.id);
    const o = this.odo(selP ? selP.pred : 0);
    const dragP = st.dragId ? this.pl(st.dragId) : null;
    return {
      rowFwd: mk(byPos('FWD'), true), rowMid: mk(byPos('MID'), true), rowDef: mk(byPos('DEF'), true), rowGk: mk(byPos('GK'), true),
      bench: mk(bench, false),
      checks: checks.list, formation: checks.formation,
      projected: proj.toFixed(1), projectedFpl: projF.toFixed(1),
      hasSel: !!selP, noSel: !selP,
      sel: selP ? {
        name: selP.name, num: String(selP.num), tone: this.tone(selP.pos),
        meta: selP.club + ' · ' + selP.pos + ' · £' + selP.price.toFixed(1) + 'm',
        status: selIn ? (st.captain === selP.id ? 'Starting · captain' : 'Starting') : 'On the bench',
        fpl: selP.xp.toFixed(1), oi: o.i, od: o.d, segs: this.segs(selP),
        fix: selP.fix.map((f) => ({ opp: f[0], ha: f[1] === 'H' ? 'Home' : 'Away', d: String(f[2]), bg: this.diffBg(f[2]), fg: this.diffFg(f[2]) }))
      } : { name: '', num: '', tone: '#8E8E93', meta: '', status: '', fpl: '', oi: '0em', od: '0em', segs: [], fix: [] },
      canCap: canCap, captainDisabled: !canCap, captainOpacity: canCap ? '1' : '0.45',
      makeCaptain: () => { if (canCap) this.setState({ captain: selP.id, msg: selP.name + ' has the armband. Their points count double.' }); },
      deselect: () => this.setState({ selected: null }),
      market: st.market.map((id) => {
        const m = this.pl(id);
        return {
          name: m.name, num: String(m.num), tone: this.tone(m.pos), meta: m.club + ' · ' + m.pos, pred: m.pred.toFixed(1), price: '£' + m.price.toFixed(1) + 'm',
          disabled: !selP, opacity: selP ? '1' : '0.45',
          aria: selP ? 'Bring in ' + m.name + ' for ' + selP.name : 'Bring in ' + m.name + '. Select a player to replace first.',
          bring: () => this.bringIn(m.id)
        };
      }),
      msg: st.msg,
      reset: () => this.setState(Object.assign(this.freshSquad(), { msg: 'Squad reset.', popIds: [], dragId: null, dropId: null })),
      dragging: !!dragP,
      ghost: dragP ? { name: dragP.name, num: String(dragP.num), tone: this.tone(dragP.pos), pred: dragP.pred.toFixed(1) } : { name: '', num: '', tone: '#8E8E93', pred: '' }
    };
  }

  // ---------- analytics table
  analyticsVals() {
    const st = this.state;
    const ids = ['moreau', 'varela', 'haddad', 'akande', 'ferreira', 'kerr', 'quaye', 'lindgren', 'doyle'];
    const all = ids.map((id) => this.pl(id));
    const keep = (p) => {
      if (st.anFilter === 'cheap') return p.price < 6.0;
      if (st.anFilter === 'rising') return p.rising;
      if (st.anFilter === 'favs') return st.favs.includes(p.id);
      return true;
    };
    const key = st.anSort === 'price' ? 'price' : 'xp';
    const shown = all.filter(keep).sort((a, b) => b[key] - a[key]);
    const pos = {};
    shown.forEach((p, i) => { pos[p.id] = i; });
    const chip = (id, label) => ({
      label, pressed: st.anFilter === id ? 'true' : 'false',
      bg: st.anFilter === id ? '#F5F5F7' : 'transparent', fg: st.anFilter === id ? '#111113' : '#A1A1A6', bd: st.anFilter === id ? '#F5F5F7' : '#2C2C31',
      pick: () => this.setState({ anFilter: id })
    });
    return {
      chips: [chip('all', 'All'), chip('cheap', 'Under £6.0m'), chip('rising', 'Rising'), chip('favs', 'Favourites')],
      count: shown.length + (shown.length === 1 ? ' player' : ' players'),
      empty: shown.length === 0,
      sortPrice: () => this.setState({ anSort: 'price' }), sortXp: () => this.setState({ anSort: 'xp' }),
      priceCol: key === 'price' ? '#F5F5F7' : '#6E6E73', xpCol: key === 'xp' ? '#F5F5F7' : '#6E6E73',
      priceSort: key === 'price' ? 'descending' : 'none', xpSort: key === 'xp' ? 'descending' : 'none',
      rows: all.map((p, i) => {
        const vis = pos[p.id] !== undefined;
        const y = (vis ? pos[p.id] : i) * 46;
        const fav = st.favs.includes(p.id);
        return {
          id: p.id, name: p.name, meta: p.club + ' · ' + p.pos, num: String(p.num), tone: this.tone(p.pos),
          price: '£' + p.price.toFixed(1), form: p.form.toFixed(1), xp: p.xp.toFixed(1),
          bar: ((p.xp / 7) * 100).toFixed(1) + '%',
          y: y + 'px', o: vis ? '1' : '0', sc: vis ? '1' : '0.97', pe: vis ? 'auto' : 'none', hidden: vis ? 'false' : 'true', inert: !vis,
          rising: p.rising, doubt: p.status !== 'fit', doubtText: p.status === 'out' ? 'Out' : p.chance + '%',
          fix: p.fix.map((f) => ({ t: f[0] + ' ' + f[1], bg: this.diffBg(f[2]), fg: this.diffFg(f[2]) })),
          star: fav ? '1' : '0', starLabel: (fav ? 'Remove ' : 'Add ') + p.name + (fav ? ' from favourites' : ' to favourites'), starPressed: fav ? 'true' : 'false',
          toggle: () => {
            const favs = this.state.favs.includes(p.id) ? this.state.favs.filter((x) => x !== p.id) : this.state.favs.concat([p.id]);
            this.setState({ favs });
          }
        };
      })
    };
  }

  // ---------- hero A: player story
  heroAVals() {
    const st = this.state;
    const order = ['haddad', 'moreau', 'ferreira', 'kerr', 'calloway'];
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
    const o = this.odo(p.pred);
    const manual = (changes) => this.setState(Object.assign({ haAuto: false, haIdx: idx, haOpen: open }, changes));
    const setOpen = (v) => (flat ? this.setState({ hfOpen: v }) : manual({ haOpen: v }));
    const pickK = (k) => {
      if (flat) { this.hu = 0; this.hAdv = false; this.setState({ hIdx: k, hfOpen: false }); }
      else manual({ haIdx: k, haOpen: true });
    };
    const calls = [
      ['Form', p.form.toFixed(1) + ' pts a game'],
      ['Price', '£' + p.price.toFixed(1) + 'm' + (p.rising ? ' · rising' : '')],
      ['Owned by', p.own.toFixed(1) + '% of managers'],
      ['FPL expected points', p.xp.toFixed(1) + ' this gameweek'],
      ['Next three', this.fixShort(p)],
      ['Our prediction', p.pred.toFixed(1) + ' pts · January']
    ];
    const squadClubs = {};
    this.baseSquadIds().forEach((id) => { const c = this.pl(id).club; squadClubs[c] = (squadClubs[c] || 0) + 1; });
    return Object.assign(this.hxVals(order[idx], flat), {
      open, closed: !open,
      px: open ? '-300px' : '0px',
      callO: open ? '0' : '1', callY: open ? '12px' : '0px',
      boxO: open ? '1' : '0', boxX: open ? '0px' : '60px', boxPE: open ? 'auto' : 'none',
      hintO: open ? '0' : '1',
      aria: open ? 'Close ' + p.name + "'s story" : 'Open ' + p.name + "'s story",
      toggle: () => setOpen(!open),
      close: () => setOpen(false),
      name: p.name, meta: p.club + ' · ' + p.pos + ' · No. ' + p.num, num: String(p.num), tone: this.tone(p.pos),
      c1: { label: calls[0][0], value: calls[0][1] }, c2: { label: calls[1][0], value: calls[1][1] }, c3: { label: calls[2][0], value: calls[2][1] },
      c4: { label: calls[3][0], value: calls[3][1] }, c5: { label: calls[4][0], value: calls[4][1] }, c6: { label: calls[5][0], value: calls[5][1] },
      lineOff: open ? '1' : '0', expanded: open ? 'true' : 'false',
      fpl: p.xp.toFixed(1), oi: o.i, od: o.d, segs: this.segs(p),
      fix: p.fix.map((f) => ({ opp: f[0], ha: f[1] === 'H' ? 'Home' : 'Away', d: String(f[2]), bg: this.diffBg(f[2]), fg: this.diffFg(f[2]) })),
      spark: this.spark(p.hist, 236, 56), form: p.form.toFixed(1),
      checks: [
        { t: 'Fits the budget', v: '£' + p.price.toFixed(1) + 'm' },
        { t: 'Club limit', v: ((squadClubs[p.club] || 0) >= 3 && !this.baseSquadIds().includes(p.id) ? 'Full' : 'OK') },
        { t: 'Position', v: p.pos }
      ],
      players: order.map((id, k) => {
        const q = this.pl(id);
        const on = k === idx;
        return { name: q.name, num: String(q.num), tone: this.tone(q.pos), pressed: on ? 'true' : 'false', bg: on ? '#F5F5F7' : 'transparent', fg: on ? '#000000' : '#A1A1A6', bd: on ? '#F5F5F7' : '#2C2C31', pick: () => pickK(k) };
      })
    });
  }

  hxPos() {
    return { akande: [450, 168], moreau: [620, 168], quaye: [790, 168], kerr: [385, 288], haddad: [540, 288], varela: [700, 288], sorensen: [855, 288],
      ferreira: [450, 400], lindgren: [620, 400], mensah: [790, 400], calloway: [620, 510], brandt: [470, 620], oduya: [590, 620], achterberg: [710, 620], doyle: [830, 620] };
  }

  hxVals(id, flat) {
    const st = this.state;
    const pos = this.hxPos();
    const at = pos[id] || pos.moreau;
    const sel = st.hxSel && pos[st.hxSel] ? st.hxSel : null;
    if (sel) this.hxLast = sel;
    const show = this.hxLast || 'moreau';
    const q = this.pl(show);
    const sp = pos[show];
    const bench = sp[1] >= 600;
    const left = sp[0] <= 620 ? sp[0] + 34 : sp[0] - 34 - 232;
    const top = bench ? sp[1] - 214 : Math.max(56, Math.min(470, sp[1] - 70));
    const tk = {};
    const tp = {};
    const tr = {};
    Object.keys(pos).forEach((k) => {
      tk[k] = () => {
        const next = this.state.hxSel === k ? null : k;
        if (flat && next && (this.hu < 8 || this.hu > 13.5)) { this.hu = 8; this.hAdv = false; }
        this.setState({ hxSel: next });
      };
      tp[k] = sel === k ? 'true' : 'false';
      tr[k] = sel === k ? '0 0 0 2px #F5F5F7' : '0 0 0 0 rgba(0, 0, 0, 0)';
    });
    let status = show === 'moreau' ? 'Your captain' : (bench ? 'On your bench' : 'In your starting XI');
    if (q.status === 'out') status = 'Out this week';
    else if (q.status !== 'fit') status = q.chance + '% chance of playing';
    return {
      tx: String(at[0]), ty: String(at[1]),
      camPE: st.hxLive ? 'auto' : 'none', closePE: st.hxLive ? 'none' : 'auto', pickPE: (st.hzOn || st.hxLive) ? 'none' : 'auto',
      tk, tp, tr,
      pop: {
        l: left + 'px', t: top + 'px', o: sel ? '1' : '0', y: sel ? '0px' : '10px', sc: sel ? '1' : '0.96', pe: sel ? 'auto' : 'none', hidden: sel ? 'false' : 'true',
        name: q.name, meta: q.club + ' · ' + q.pos + ' · £' + q.price.toFixed(1) + 'm', status,
        form: q.form.toFixed(1), xp: q.xp.toFixed(1), pred: q.pred.toFixed(1),
        fix: q.fix.map((f) => ({ opp: f[0] + ' ' + f[1], bg: this.diffBg(f[2]), fg: this.diffFg(f[2]) })),
        close: () => this.setState({ hxSel: null })
      }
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

  // ---------- hero B: player cards
  heroBVals() {
    const st = this.state;
    const ids = ['haddad', 'moreau', 'kerr', 'ferreira', 'varela', 'quaye', 'nwosu', 'rocha', 'sorensen', 'akande', 'calloway', 'lindgren', 'doyle', 'teale', 'ivers'];
    const keep = (p) => {
      const f = st.hbFilter;
      if (f === 'cheap') return p.price < 6.0;
      if (f === 'rising') return p.rising;
      if (['GK', 'DEF', 'MID', 'FWD'].includes(f)) return p.pos === f;
      return true;
    };
    const chip = (id, label) => ({
      label, pressed: st.hbFilter === id ? 'true' : 'false',
      bg: st.hbFilter === id ? '#F5F5F7' : 'transparent', fg: st.hbFilter === id ? '#000000' : '#A1A1A6', bd: st.hbFilter === id ? '#F5F5F7' : '#2C2C31',
      pick: () => this.setState({ hbFilter: id })
    });
    let n = 0;
    const cards = ids.map((id) => {
      const p = this.pl(id);
      const vis = keep(p);
      const sel = st.hbSel === id;
      const d = vis ? n++ : 0;
      return {
        id, name: p.name, meta: p.club + ' · ' + p.pos, num: String(p.num), tone: this.tone(p.pos),
        price: '£' + p.price.toFixed(1) + 'm', pred: p.pred.toFixed(1), xp: p.xp.toFixed(1),
        w: vis ? '264px' : '0px', m: vis ? '16px' : '0px', o: vis ? '1' : '0', pe: vis ? 'auto' : 'none', tab: vis ? '0' : '-1', hidden: vis ? 'false' : 'true',
        delay: (0.5 + Math.min(d, 6) * 0.07).toFixed(2) + 's',
        ring: sel ? '#F5F5F7' : '#232327', pressed: sel ? 'true' : 'false',
        rising: p.rising, doubt: p.status !== 'fit', doubtText: p.status === 'out' ? 'Out' : p.chance + '%',
        aria: p.name + ', ' + p.club + ' ' + p.pos + ', £' + p.price.toFixed(1) + 'm, predicted ' + p.pred.toFixed(1) + ' points. ' + (sel ? 'Close details' : 'Show details'),
        open: () => {
          if (this.suppressClick) return;
          const next = st.hbSel === id ? null : id;
          this.setState({ hbSel: next });
          if (next) setTimeout(() => { const el = document.getElementById('hb-detail'); if (el && el.scrollIntoView) el.scrollIntoView({ behavior: this.reduced() ? 'auto' : 'smooth', block: 'nearest' }); }, 380);
        },
        tilt: (e) => {
          if (e.pointerType && e.pointerType !== 'mouse') return;
          const el = e.currentTarget;
          const r = el.getBoundingClientRect();
          const x = (e.clientX - r.left) / r.width - 0.5;
          const y = (e.clientY - r.top) / r.height - 0.5;
          el.style.setProperty('--rx', (x * 12).toFixed(2) + 'deg');
          el.style.setProperty('--ry', (-y * 12).toFixed(2) + 'deg');
          el.style.setProperty('--mx', ((x + 0.5) * 100).toFixed(1) + '%');
          el.style.setProperty('--my', ((y + 0.5) * 100).toFixed(1) + '%');
        },
        untilt: (e) => {
          const el = e.currentTarget;
          el.style.setProperty('--rx', '0deg');
          el.style.setProperty('--ry', '0deg');
        }
      };
    });
    const sp = st.hbSel ? this.pl(st.hbSel) : null;
    const o = this.odo(sp ? sp.pred : 0);
    const fav = sp ? st.hbFavs.includes(sp.id) : false;
    const scrollRail = (dir) => {
      const rail = document.querySelector('[data-rail]');
      if (rail) rail.scrollBy({ left: dir * 560, behavior: this.reduced() ? 'auto' : 'smooth' });
    };
    return {
      chips: [chip('all', 'All'), chip('GK', 'Goalkeepers'), chip('DEF', 'Defenders'), chip('MID', 'Midfielders'), chip('FWD', 'Forwards'), chip('cheap', 'Under £6.0m'), chip('rising', 'Rising')],
      count: n + (n === 1 ? ' player' : ' players'),
      cards,
      prev: () => scrollRail(-1), next: () => scrollRail(1),
      railDown: (e) => this.onRailDown(e),
      detRows: sp ? '1fr' : '0fr', detO: sp ? '1' : '0', detY: sp ? '0px' : '24px', hasSel: !!sp,
      close: () => this.setState({ hbSel: null }),
      sel: sp ? {
        name: sp.name, num: String(sp.num), tone: this.tone(sp.pos),
        meta: sp.club + ' · ' + sp.pos + ' · No. ' + sp.num, price: '£' + sp.price.toFixed(1) + 'm', own: sp.own.toFixed(1) + '%',
        status: sp.status === 'fit' ? 'Available' : (sp.status === 'out' ? 'Suspended' : sp.chance + '% chance of playing'),
        statusCol: sp.status === 'fit' ? '#30D158' : (sp.status === 'out' ? '#FF453A' : '#FFD60A'),
        fpl: sp.xp.toFixed(1), oi: o.i, od: o.d, segs: this.segs(sp), form: sp.form.toFixed(1), spark: this.spark(sp.hist, 300, 64),
        fix: sp.fix.map((f) => ({ opp: f[0], ha: f[1] === 'H' ? 'Home' : 'Away', d: String(f[2]), bg: this.diffBg(f[2]), fg: this.diffFg(f[2]) })),
        favLabel: fav ? 'Favourited' : 'Favourite', favFill: fav ? '1' : '0', favPressed: fav ? 'true' : 'false'
      } : { name: '', num: '', tone: '#8E8E93', meta: '', price: '', own: '', status: '', statusCol: '#8E8E93', fpl: '', oi: '0em', od: '0em', segs: [], form: '', spark: '', fix: [], favLabel: 'Favourite', favFill: '0', favPressed: 'false' },
      toggleFav: () => {
        if (!sp) return;
        const favs = st.hbFavs.includes(sp.id) ? st.hbFavs.filter((x) => x !== sp.id) : st.hbFavs.concat([sp.id]);
        this.setState({ hbFavs: favs });
      }
    };
  }

  onRailDown(e) {
    if (e.pointerType && e.pointerType !== 'mouse') return;
    if (e.button !== undefined && e.button !== 0) return;
    const rail = e.currentTarget;
    const info = { x: e.clientX, left: rail.scrollLeft, moved: false };
    const move = (ev) => {
      const dx = ev.clientX - info.x;
      if (!info.moved && Math.abs(dx) > 5) { info.moved = true; rail.style.scrollSnapType = 'none'; rail.style.cursor = 'grabbing'; }
      if (info.moved) rail.scrollLeft = info.left - dx;
    };
    const up = () => {
      cleanup();
      rail.style.scrollSnapType = '';
      rail.style.cursor = '';
      if (info.moved) {
        this.suppressClick = true;
        setTimeout(() => { this.suppressClick = false; }, 60);
      }
    };
    const cleanup = () => {
      document.removeEventListener('pointermove', move);
      document.removeEventListener('pointerup', up);
      document.removeEventListener('pointercancel', up);
      this.railCleanup = null;
    };
    this.railCleanup = cleanup;
    document.addEventListener('pointermove', move);
    document.addEventListener('pointerup', up);
    document.addEventListener('pointercancel', up);
  }

  // ---------- render
  renderVals() {
    if (!this.state || !this.state.squad) this.state = Object.assign({}, this.state || {}, this.initState());
    const st = this.state;
    const left = Math.max(0, this.deadline() - st.now);
    const secs = Math.floor(left / 1000);
    const pad = (n) => String(n).padStart(2, '0');
    const dd = Math.floor(secs / 86400);
    const hh = Math.floor((secs % 86400) / 3600);
    const mm = Math.floor((secs % 3600) / 60);
    const words = this.variant() === 'A' ? ['explained.', 'compared.', 'planned.', 'predicted.'] : ['differential.', 'captain.', 'bargain.', 'enabler.'];
    const still = this.reduced();
    const idx = still ? 0 : Math.floor(st.now / 3000) % words.length;
    const rot = words.map((t, i) => {
      const on = i === idx;
      const prev = i === (idx + words.length - 1) % words.length;
      return { t, hidden: on ? 'false' : 'true', o: on ? '1' : '0', y: on ? '0' : (prev ? '-45%' : '45%'), b: on ? '0px' : '10px' };
    });
    return {
      rot,
      cdShort: dd + 'd ' + pad(hh) + 'h ' + pad(mm) + 'm',
      cdD: pad(dd), cdH: pad(hh), cdM: pad(mm), cdS: pad(secs % 60),
      teamMsg: st.teamMsg, hasTeamMsg: !!st.teamMsg,
      submitTeam: (e) => {
        e.preventDefault();
        let v = '';
        try { v = String(e.target.elements.teamId.value || '').trim(); } catch (err) { v = ''; }
        if (!/^\d{1,10}$/.test(v)) { this.setState({ teamMsg: 'Team IDs are numbers only, like 4120337.' }); return; }
        this.setState({ teamMsg: 'Demo: team ' + v + ' would load here. Try the sample squad above.' });
        const target = document.getElementById('try');
        if (target && target.scrollIntoView) target.scrollIntoView({ behavior: this.reduced() ? 'auto' : 'smooth', block: 'start' });
      },
      jump0: () => this.jump(0), jump1: () => this.jump(1), jump2: () => this.jump(2), jump3: () => this.jump(3),
      an: this.analyticsVals(),
      pl: this.plannerVals(),
      ha: this.variant() === 'A' ? this.heroAVals() : {},
      hb: this.variant() === 'B' ? this.heroBVals() : {}
    };
  }
}
