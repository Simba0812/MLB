"""Build legends_mlb.json: MLB legends from past seasons, put on today's footing.

    python3 source/fetch_legends_mlb.py

Reads legends_mlb_list.json ({"id": Lahman playerID, "y": season, "pos": position, "n": name to show, optional})
and the Lahman Baseball Database (season totals for every player since 1871), and writes legends_mlb.json.
Then run source/build.py.

The Lahman tables (about 30 MB) are downloaded only when a season's summary is missing; the summary (that
season's league baseline and the listed players' lines) is kept small in source/legend_seasons_mlb/.

Close to fetch_legends.py for the CPBL, but every rate the games use (K, BB+HBP, 1B, 2B, 3B, HR per plate
appearance) is the legend's rate minus that season's league rate, plus today's league rate in pool.json (a
ratio, as the CPBL uses over two decades, runs away over a century; see below);
hitters against that season's hitters (60 PA, pitchers left out, since today's pool has no pitchers batting),
pitchers against that season's pitchers (the SP / CL / RP roles). The number the rating reads (OBP/SLG for a
hitter, ERA/FIP for a pitcher) is scaled the same way, into nwoba / nera. The season line on the card stays as
it was. Lahman has no pitch counts: a legend throws today's pitches per batter, and a starter's pitches per
game stop at today's busiest starter, so a 1968 complete-game workload doesn't turn into a 140-pitch arm.
"""
import csv, json, os, sys, tempfile, urllib.request

SRC = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(SRC, 'legend_seasons_mlb')
LIST = json.load(open(os.path.join(SRC, 'legends_mlb_list.json'), encoding='utf-8'))
KEYS = ['k', 'bb', 's1', 's2', 's3', 'hr']
EDGE = 1.05   # the legend edge (see below)
LAHMAN = 'https://raw.githubusercontent.com/cbwinslow/baseballdatabank/master/core/'
os.makedirs(CACHE, exist_ok=True)
_tables = {}


def table(name):
    """One Lahman table as a list of dicts (downloaded once per run)."""
    if name not in _tables:
        d = os.environ.get('LAHMAN_DIR')
        path = os.path.join(d, name + '.csv') if d else None
        if not path or not os.path.exists(path):
            path = os.path.join(tempfile.gettempdir(), 'lahman-' + name + '.csv')
            if not os.path.exists(path):
                print('downloading', name, flush=True)
                urllib.request.urlretrieve(LAHMAN + name + '.csv', path)
        _tables[name] = list(csv.DictReader(open(path, encoding='utf-8')))
    return _tables[name]


def n(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def merge(rows, keys):
    """A player's season over all his stints (traded mid-season); the team is where he did the most."""
    out = {}
    for r in rows:
        o = out.setdefault(r['playerID'], dict(id=r['playerID'], stints=[]))
        o['stints'].append(r)
        for k in keys:
            o[k] = o.get(k, 0) + n(r.get(k))
    return out


HK = ['G', 'AB', 'R', 'H', '2B', '3B', 'HR', 'RBI', 'SB', 'CS', 'BB', 'SO', 'IBB', 'HBP', 'SH', 'SF', 'GIDP']
PK = ['W', 'L', 'G', 'GS', 'CG', 'SHO', 'SV', 'IPouts', 'H', 'ER', 'HR', 'BB', 'SO', 'HBP', 'BFP', 'WP', 'GF']


def hitter(b):
    pa = b['AB'] + b['BB'] + b['HBP'] + b['SH'] + b['SF']
    s1 = b['H'] - b['2B'] - b['3B'] - b['HR']
    avg = b['H'] / b['AB'] if b['AB'] else 0
    obp = (b['H'] + b['BB'] + b['HBP']) / max(1, b['AB'] + b['BB'] + b['HBP'] + b['SF'])
    slg = (s1 + 2 * b['2B'] + 3 * b['3B'] + 4 * b['HR']) / b['AB'] if b['AB'] else 0
    return dict(pa=pa, ab=b['AB'], h=b['H'], s1=s1, s2=b['2B'], s3=b['3B'], hr=b['HR'], rbi=b['RBI'], sb=b['SB'], cs=b['CS'],
                so=b['SO'], bb=b['BB'] + b['HBP'], gidp=b['GIDP'], avg=avg, obp=obp, slg=slg, ops=obp + slg)


def pitcher(p):
    o = p['IPouts']
    ip = o / 3
    return dict(g=p['G'], gs=p['GS'], w=p['W'], l=p['L'], sv=p['SV'], outs=o, bf=p['BFP'], h=p['H'], hr=p['HR'], er=p['ER'],
                bb=p['BB'] + p['HBP'], so=p['SO'], wp=p['WP'], era=p['ER'] * 9 / ip if ip else 99, whip=(p['H'] + p['BB']) / ip if ip else 9)


def role(p):
    if p['gs'] >= 8 and p['outs'] >= 120:
        return 'SP'
    if p['sv'] >= 8:
        return 'CL'
    if p['gs'] <= 3 and p['outs'] >= 45:
        return 'RP'
    return None


def hraw_line(obp, slg):
    return (obp * 1.8 + slg) / 3.1


def praw_line(era, fip):
    return .5 * era + .5 * fip if fip else era


HPR = dict(avg=lambda h: h['avg'], obp=lambda h: h['obp'], slg=lambda h: h['slg'], ops=lambda h: h['ops'], hr=lambda h: h['hr'],
           rbi=lambda h: h['rbi'], sb=lambda h: h['sb'], kr=lambda h: -h['so'] / h['pa'], opsp=lambda h: h['opsp'], iso=lambda h: h['slg'] - h['avg'])
PPR = dict(era=lambda p: -p['era'], ip=lambda p: p['outs'], w=lambda p: p['w'], so=lambda p: p['so'], whip=lambda p: -p['whip'],
           kr=lambda p: p['so'] / p['bf'], bbr=lambda p: -p['bb'] / p['bf'], fip=lambda p: -p['fip'], erap=lambda p: p['erap'])


def season_pr(group, s, keys):
    out = {}
    for k, f in keys.items():
        v, a = f(s), [f(x) for x in group]
        lt, le = sum(x < v for x in a), sum(x <= v for x in a)
        out[k] = max(0, min(100, round((lt + le) / 2 / len(a) * 100)))  # same formula as prOf in the page
    return out


def season(y):
    path = os.path.join(CACHE, f'{y}.json')
    want = {e['id'] for e in LIST if e['y'] == y}
    if os.path.exists(path):
        d = json.load(open(path, encoding='utf-8'))
        if want <= set(d['H']) | set(d['P']):   # a player added to the list since: build the season again
            return d
    print(f'building {y} ...', flush=True)
    teams = {r['teamID']: r for r in table('Teams') if r['yearID'] == str(y)}
    app = {}
    for r in table('Appearances'):
        if r['yearID'] == str(y):
            a = app.setdefault(r['playerID'], {})
            for k in ('G_all', 'G_p', 'G_c', 'G_1b', 'G_2b', 'G_3b', 'G_ss', 'G_lf', 'G_cf', 'G_rf', 'G_dh'):
                a[k] = a.get(k, 0) + n(r[k])
    bat = merge([r for r in table('Batting') if r['yearID'] == str(y)], HK)
    pit = merge([r for r in table('Pitching') if r['yearID'] == str(y)], PK)
    # hitters: 60 PA and not mainly a pitcher (today's pool has no pitchers batting)
    H = {}
    for pid, b in bat.items():
        a = app.get(pid, {})
        if a.get('G_p', 0) * 2 > a.get('G_all', 1):
            continue
        h = hitter(b)
        if h['pa'] >= 60:
            h['team'] = max(b['stints'], key=lambda s: n(s['AB']))['teamID']
            H[pid] = h
    P = {}
    for pid, q in pit.items():
        p = pitcher(q)
        if role(p) and p['bf'] > 0:
            p['team'] = max(q['stints'], key=lambda s: n(s['IPouts']))['teamID']
            P[pid] = p
    # league lines for OPS+ / ERA+ / FIP, from every player that season (the usual definitions)
    allb = [hitter(b) for pid, b in bat.items() if app.get(pid, {}).get('G_p', 0) * 2 <= app.get(pid, {}).get('G_all', 1)]
    T = lambda k: sum(x[k] for x in allb)
    lobp = (T('h') + T('bb')) / sum(x['ab'] + x['bb'] + (x['pa'] - x['ab'] - x['bb']) for x in allb)  # SH counted in; close enough
    lslg = (T('s1') + 2 * T('s2') + 3 * T('s3') + 4 * T('hr')) / T('ab')
    allp = [pitcher(q) for q in pit.values()]
    po = sum(p['outs'] for p in allp)
    lera = sum(p['er'] for p in allp) * 27 / po
    cfip = lera - (13 * sum(p['hr'] for p in allp) + 3 * sum(p['bb'] for p in allp) - 2 * sum(p['so'] for p in allp)) / (po / 3)
    bpf = lambda t: n(teams[t]['BPF']) / 100 if t in teams and teams[t]['BPF'] else 1
    ppf = lambda t: n(teams[t]['PPF']) / 100 if t in teams and teams[t]['PPF'] else 1
    for h in H.values():
        h['opsp'] = round(100 * (h['obp'] / lobp + h['slg'] / lslg - 1) / bpf(h['team']))
    for p in P.values():
        ip = p['outs'] / 3
        p['fip'] = round((13 * p['hr'] + 3 * p['bb'] - 2 * p['so']) / ip + cfip, 2)
        p['erap'] = round(100 * lera / p['era'] * ppf(p['team'])) if p['era'] else 999
    Hl, Pl = list(H.values()), list(P.values())
    hw, pw = sum(h['pa'] for h in Hl), sum(p['bf'] for p in Pl)
    tot = lambda k: sum(h[k] for h in Hl)
    nonhr = tot('s1') + tot('s2') + tot('s3')
    split = dict(s1=tot('s1') / nonhr, s2=tot('s2') / nonhr, s3=tot('s3') / nonhr)  # pitcher tables have no 2B / 3B allowed
    ph = sum(p['h'] - p['hr'] for p in Pl)
    then = dict(
        h=dict(k=tot('so') / hw, bb=tot('bb') / hw, s1=tot('s1') / hw, s2=tot('s2') / hw, s3=tot('s3') / hw, hr=tot('hr') / hw),
        p=dict(k=sum(p['so'] for p in Pl) / pw, bb=sum(p['bb'] for p in Pl) / pw, hr=sum(p['hr'] for p in Pl) / pw,
               **{k: ph * split[k] / pw for k in split}),
        split=split,
        hb=sum(hraw_line(h['obp'], h['slg']) * h['pa'] for h in Hl) / hw,
        pb=sum(praw_line(p['era'], p['fip']) * p['bf'] for p in Pl) / pw)
    LH, LP = {}, {}
    for pid in want:
        if pid in H:
            LH[pid] = dict(H[pid], pr=season_pr(Hl, H[pid], HPR), name=team_name(teams, H[pid]['team']),
                           poss={k[2:].upper(): int(v) for k, v in app.get(pid, {}).items() if k not in ('G_all', 'G_p', 'G_dh') and v > 0})
        if pid in P:
            sp = role(P[pid]) == 'SP'
            grp = [p for p in Pl if (role(p) == 'SP') == sp]
            LP[pid] = dict(P[pid], pr=season_pr(grp, P[pid], PPR), name=team_name(teams, P[pid]['team']))
    d = dict(then=then, H=LH, P=LP)
    json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    return d


# fielding runs (Baseball-Reference's Rfield, its WAR file) for the listed hitters: the same kind of number as the Savant
# fielding runs today's cards rate on. Kept small in legend_fielding_mlb.json; the 35 MB file is read only for a player
# not in it yet. A catcher's adds b-ref's catcher runs (throwing out runners, blocking), its nearest thing to framing.
FIELD = os.path.join(SRC, 'legend_fielding_mlb.json')
WAR = 'https://www.baseball-reference.com/data/war_daily_bat.txt'


def fielding():
    have = json.load(open(FIELD, encoding='utf-8')) if os.path.exists(FIELD) else {}
    want = {f"{e['id']}-{e['y']}" for e in LIST if e['pos'] not in ('SP', 'RP', 'CL', 'DH')}
    if want - set(have):
        bb = {r['playerID']: r['bbrefID'] or r['playerID'] for r in table('People')}
        look = {(bb.get(k.split('-')[0], k.split('-')[0]), k.split('-')[1]): k for k in want - set(have)}
        path = os.path.join(tempfile.gettempdir(), 'bref-war-bat.txt')
        if not os.path.exists(path):
            print('downloading', WAR, flush=True)
            urllib.request.urlretrieve(WAR, path)
        for r in csv.DictReader(open(path, encoding='utf-8')):
            k = look.get((r['player_ID'], r['year_ID']))
            if k:
                o = have.setdefault(k, dict(field=0.0, catcher=0.0))
                o['field'] += n(r['runs_field'])
                o['catcher'] += n(r['runs_catcher'])
        json.dump(have, open(FIELD, 'w', encoding='utf-8'), indent=0, sort_keys=True)
    return have


def team_name(teams, t):
    return teams[t]['name'] if t in teams else t


def f3(x):
    return ('%.3f' % x).replace('0.', '.', 1) if x < 1 else '%.3f' % x


# today's league, read exactly as the game reads pool.json (hitBlendRaw / pitBlendRaw, computeLG / computeLGP)
def now_base(pool):
    H = [p for p in pool if p['type'] == 'H']
    P = [p for p in pool if p['type'] == 'P']
    bf = lambda p: (p.get('bfg') or 4) * (p.get('g') or 1)
    hraw = lambda p: .5 * p['woba'] + .5 * p['xwoba'] if p.get('woba') and p.get('xwoba') else p['woba'] if p.get('woba') else hraw_line(float(p['obp']), float(p['slg']))
    praw = lambda p: .5 * float(p['era']) + .5 * p['xera'] if p.get('xera') is not None else float(p['era'])
    hw, pw = sum(p['pa'] for p in H), sum(bf(p) for p in P)
    sp = [p for p in P if p['pos'] == 'SP']
    return dict(h={k: sum(p['r'][k] * p['pa'] for p in H) / hw for k in KEYS + ['gidp']},
                p={k: sum(p['r'][k] * bf(p) for p in P) / pw for k in KEYS},
                hb=sum(hraw(p) * p['pa'] for p in H) / hw, pb=sum(praw(p) * bf(p) for p in P) / pw,
                ppa=sum(p['ppa'] * bf(p) for p in P) / pw, npmax=max(p['np'] for p in sp))


FLD = fielding()
now = now_base(json.load(open(os.path.join(SRC, 'pool.json'), encoding='utf-8')))
people = None
out, missing = [], []
for e in LIST:
    d = season(e['y'])
    then = d['then']
    pit = e['pos'] in ('SP', 'RP', 'CL')
    s = (d['P'] if pit else d['H']).get(e['id'])
    if not s:
        missing.append(f"{e['id']} {e['y']}: not in that season's table")
        continue
    if 'n' in e:
        name = e['n']
    else:
        if people is None:
            people = {r['playerID']: r for r in table('People')}
        name = people[e['id']]['nameFirst'] + ' ' + people[e['id']]['nameLast']
    # an id names one exact card for good: a live game replays from it ("v" in the list for a changed card)
    pid = f"L{e['y']}{e['id']}" + (f"v{e['v']}" if e.get('v') else '')
    if pit:
        bf, nonhr = s['bf'], s['h'] - s['hr']
        r = dict(k=s['so'] / bf, bb=s['bb'] / bf, hr=s['hr'] / bf, **{k: nonhr * then['split'][k] / bf for k in ('s1', 's2', 's3')})
        raw = praw_line(s['era'], s['fip'])
        bfg = bf / max(1, s['g'])
        p = dict(id=pid, n=name, zh=e.get('zh'), t=s['name'], pos=e['pos'], type='P', g=int(s['g']), gs=int(s['gs']),
                 ip=f"{int(s['outs']) // 3}.{int(s['outs']) % 3}", era='%.2f' % s['era'], whip='%.2f' % s['whip'],
                 w=int(s['w']), l=int(s['l']), sv=int(s['sv']), hld=None, so=int(s['so']),
                 bfg=bfg, np=round(min(bfg * now['ppa'], now['npmax'] if e['pos'] == 'SP' else 99), 2), ppa=round(now['ppa'], 4),
                 velo=None, fip=s['fip'], erap=s['erap'], xera=None, xwoba=None, woba=None,
                 m=round(max(.8, min(1.25, raw / s['era'])), 4) if s['era'] else 1,
                 nera=round(raw * now['pb'] / then['pb'], 3))
        side = 'p'
    else:
        pa = s['pa']
        r = dict(k=s['so'] / pa, bb=s['bb'] / pa, s1=s['s1'] / pa, s2=s['s2'] / pa, s3=s['s3'] / pa, hr=s['hr'] / pa,
                 gidp=s['gidp'] / pa if s['gidp'] else now['h']['gidp'], sbr=s['sb'] / pa)
        poss = s['poss'] if len(s['poss']) > 1 else {}
        p = dict(id=pid, n=name, zh=e.get('zh'), t=s['name'], pos=e['pos'], type='H', pa=int(pa), avg=f3(s['avg']), obp=f3(s['obp']),
                 slg=f3(s['slg']), ops=f3(s['ops']), hr=int(s['hr']), rbi=int(s['rbi']), sb=int(s['sb']),
                 woba=None, xwoba=None, xba=None, xslg=None, brl=None, ev=None, oaa=None, frp=None, frm=None,
                 opsp=s['opsp'], iso=round(s['slg'] - s['avg'], 3),
                 spd=round(26 + min(3.5, (s['sb'] + s['cs']) / pa * 70), 1),
                 nwoba=round(hraw_line(s['obp'], s['slg']) * now['hb'] / then['hb'], 4))
        if poss:
            p['poss'] = poss
        fr = FLD.get(f"{e['id']}-{e['y']}")
        if fr and e['pos'] == 'C':
            p['frm'] = round(fr['field'] + fr['catcher'], 1)
        elif fr and e['pos'] != 'DH':
            p['frp'] = round(fr['field'], 1)
        side = 'h'
    # each rate keeps the legend's gap over his league, added to today's league rate. (fetch_legends.py multiplies by
    # today / then; across a century that ratio runs away: the 1927 league hit a homer in 1% of its plate appearances,
    # today's in 3%, so Ruth's 8.7% became 27%, 163 homers a season, and his 13% strikeouts became 46%.)
    p['r'] = {**r, **{k: round(max(.001, r[k] + now[side][k] - then[side][k]), 5) for k in KEYS}}
    p['rk'], p['rbb'] = round(r['k'], 4), round(r['bb'], 4)  # as played, for the card; r is on today's footing
    # every legend gets a small edge over his era-adjusted line, so a legend stands a step above today's best: a hitter's
    # walks and hits x1.05 and strikeouts x0.95, a pitcher's the other way (without it they played level with today's top)
    up = 1 / EDGE if side == 'p' else EDGE
    for k in ('bb', 's1', 's2', 's3', 'hr'):
        p['r'][k] = round(p['r'][k] * up, 5)
    p['r']['k'] = round(p['r']['k'] / up, 5)
    if side == 'p':
        p['nera'] = round(p['nera'] / EDGE ** 1.5, 3)
    else:
        p['nwoba'] = round(p['nwoba'] * EDGE ** .6, 4)
    # a card the list boosts ("boost": nera = the ERA it is rated on, hit = a factor on the hits and homers it allows),
    # shown on the card as a bonus, never hidden: the season line on the card stays as played
    if e.get('boost'):
        bo = e['boost']
        if 'nera' in bo:
            p['nera'] = bo['nera']
        for k in ('s1', 's2', 's3', 'hr'):
            p['r'][k] = round(p['r'][k] * bo.get('hit', 1), 5)
        p['bonus'] = 'tw'
    p.update(yr=e['y'], legend=True, pr=s['pr'])
    out.append(p)
    print(f"{p['n']:<18}{e['y']} {e['pos']:<3} " + (
        f"ERA {p['era']} FIP {p['fip']:.2f} ERA+ {p['erap']}  league {then['pb']:.2f} -> rated {p['nera']:.2f} (today {now['pb']:.2f}) np {p['np']}" if pit else
        f"{p['avg']}/{p['obp']}/{p['slg']} OPS+ {p['opsp']} {p['pa']}PA  league {then['hb']:.3f} -> rated {p['nwoba']:.3f} (today {now['hb']:.3f})"))

# a shipped id keeps its game data for good (see fetch_legends.py); a dropped card stays readable in the retired file
OUT, RET = os.path.join(SRC, 'legends_mlb.json'), os.path.join(SRC, 'legends_mlb_retired.json')
DISPLAY = {'t', 'zh', 'pr', 'rk', 'rbb', 'bonus'}
game = lambda p: {k: v for k, v in p.items() if k not in DISPLAY}
shipped = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else []
retired = json.load(open(RET, encoding='utf-8')) if os.path.exists(RET) else []
known = {p['id']: p for p in shipped + retired}
clash = [p['n'] + ' ' + p['id'] for p in out if p['id'] in known and game(p) != game(known[p['id']])]
if clash:
    sys.exit('game data would change under a shipped id (add "v" to these in the list): ' + ', '.join(clash))
ids = {p['id'] for p in out}
retired += [p for p in shipped if p['id'] not in ids and p['id'] not in {q['id'] for q in retired}]
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
json.dump(retired, open(RET, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('wrote legends_mlb.json', len(out), 'players;', len(retired), 'retired ids kept readable')
if missing:
    print('missing:\n  ' + '\n  '.join(missing))
