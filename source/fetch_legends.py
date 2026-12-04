"""Build legends_cpbl.json: CPBL legends from past seasons, put on today's footing.

    python3 source/fetch_legends.py

Reads legends_cpbl_list.json ({"n": name, "y": season, "pos": position} per player) and the
中華職棒 official season tables (cpbl.com.tw/stats/recordall, every player who appeared; cached in
source/legend_seasons/), and writes legends_cpbl.json. Then run source/build.py.

野球革命 (which fetch_cpbl.py uses for today's pool) only goes back to 2018, so the past seasons come
from the official site, and each legend is compared with his own season on that same site.

Era adjustment: every rate the games use (K, BB, 1B, 2B, 3B, HR per plate appearance) is the legend's
rate over that season's league rate, times today's league rate in pool_cpbl.json; hitters against that
season's hitters, pitchers against that season's pitchers, using the pool's own cut (60 PA; the SP / CL /
RP roles) and its weighting (PA, batters faced). The number the rating reads (OBP/SLG for a hitter,
ERA/FIP for a pitcher) is scaled the same way, into nwoba / nera. The season line on the card stays as it was.
"""
import json, os, re, sys, time, urllib.parse, urllib.request, http.cookiejar, zlib

SRC = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(SRC, 'legend_seasons')
LIST = json.load(open(os.path.join(SRC, 'legends_cpbl_list.json'), encoding='utf-8'))
KEYS = ['k', 'bb', 's1', 's2', 's3', 'hr']
URL = 'https://www.cpbl.com.tw/stats/recordall'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126 Safari/537.36'
os.makedirs(CACHE, exist_ok=True)
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def get(data=None):
    for k in range(3):
        try:
            with opener.open(urllib.request.Request(URL, data=data, headers={'User-Agent': UA}), timeout=120) as r:
                return r.read().decode('utf-8')
        except Exception as e:
            if k == 2:
                raise
            print('  retry', e)
            time.sleep(3)


TOKEN = None


def table(year, position):
    """Every row of one season table. position '01' hitters, '02' pitchers. Sorted by a counting
    column so the site lists everyone, not only qualified players; IndexOfPages counts from 0."""
    global TOKEN
    if TOKEN is None:
        TOKEN = re.search(r'name="__RequestVerificationToken" type="hidden" value="([^"]+)"', get()).group(1)
    out, seen = [], set()
    for idx in range(0, 30):
        form = urllib.parse.urlencode({'__RequestVerificationToken': TOKEN, 'Year': str(year), 'KindCode': 'A', 'Position': position,
                                       'Online': '01', 'DefenceType': '99', 'Sortby': '03' if position == '01' else '11',
                                       'PageSize': '60', 'IndexOfPages': str(idx), 'ExecAction': 'Q'}).encode()
        rows = re.findall(r'<tr.*?</tr>', get(form), re.S)[1:]
        new = 0
        for r in rows:
            m = re.search(r'<span class="name"><a[^>]*>([^<]+)</a>', r)
            cells = [re.sub(r'<[^>]+>|[（）()\s]', '', c) for c in re.findall(r'<td class="num">(.*?)</td>', r, re.S)]
            if not m or len(cells) < 20:
                continue
            tm = re.search(r'<span class="team_logo"><a[^>]*title="([^"]*)"', r)
            ac = re.search(r'person\?acnt=(\d+)', r)
            team, acnt = tm.group(1) if tm else '', ac.group(1) if ac else ''
            key = (acnt or m.group(1).strip(), team, tuple(cells[:4]))
            if key in seen:
                continue
            seen.add(key)
            out.append(dict(n=m.group(1).strip(), t=team, a=acnt, c=cells))
            new += 1
        if len(rows) < 60 or new == 0:
            break
    return out


def num(x):
    try:
        return float(x)
    except ValueError:
        return 0.0


def outs(ip):
    w, _, f = ip.partition('.')
    return int(w or 0) * 3 + int(f or 0)


def hitter(row):
    c = [num(x) for x in row['c']]
    avg, g, pa, ab, r, rbi, h, s1, s2, s3, hr = c[0:11]
    bb, ibb, hbp, so, gidp, sb, cs, obp, slg, ops, opsp = c[13], c[14], c[15], c[16], c[17], c[20], c[21], c[22], c[23], c[24], c[27]
    return dict(n=row['n'], t=row['t'], a=row.get('a', ''), pa=pa, ab=ab, h=h, s1=s1, s2=s2, s3=s3, hr=hr, rbi=rbi, sb=sb, cs=cs, so=so,
                bb=bb + ibb + hbp, gidp=gidp, avg=avg, obp=obp, slg=slg, ops=ops, opsp=opsp)


def pitcher(row):
    c = [num(x) for x in row['c']]
    o = outs(row['c'][12])
    return dict(n=row['n'], t=row['t'], a=row.get('a', ''), era=c[0], g=c[1], gs=c[2], w=c[6], l=c[7], sv=c[8], hld=c[9], bf=c[10], np=c[11], outs=o,
                h=c[13], hr=c[14], er=c[16], bb=c[17] + c[18], hbp=c[19], so=c[20], whip=c[23], fip=num(row['c'][33]) if len(c) > 33 else None,
                erap=c[34] if len(c) > 34 else None)


def season(y):
    """That season's league baseline and the listed players' lines, kept in a small summary file;
    the full table it is made from stays beside it in the cache."""
    path = os.path.join(CACHE, f'{y}_summary.json')
    if not os.path.exists(path):
        raw = os.path.join(CACHE, f'{y}_official.json')
        if not os.path.exists(raw):
            print(f'fetching {y} ...', flush=True)
            json.dump(dict(H=table(y, '01'), P=table(y, '02')), open(raw, 'w', encoding='utf-8'), ensure_ascii=False)
        d = json.load(open(raw, encoding='utf-8'))
        H, P = [hitter(r) for r in d['H']], [pitcher(r) for r in d['P']]
        names = {e['n'] for e in LIST if e['y'] == y}
        LH = [dict(h, pr=season_pr(H, h, False)) for h in H if h['n'] in names and h['pa'] > 0]
        LP = [dict(p, pr=season_pr(P, p, True)) for p in P if p['n'] in names and role(p)]
        json.dump(dict(then=then_base(H, P), H=LH, P=LP),
                  open(path, 'w', encoding='utf-8'), ensure_ascii=False)
    return json.load(open(path, encoding='utf-8'))


# the card's PR boxes for a legend: his rank among that season's players, cut and grouped the way the
# game groups today's pool (hitters with 60 PA; starters vs starters, relievers vs relievers)
HPR = dict(avg=lambda h: h['avg'], obp=lambda h: h['obp'], slg=lambda h: h['slg'], ops=lambda h: h['ops'], hr=lambda h: h['hr'],
           rbi=lambda h: h['rbi'], sb=lambda h: h['sb'], kr=lambda h: -h['so'] / h['pa'], opsp=lambda h: h['opsp'], iso=lambda h: h['slg'] - h['avg'])
PPR = dict(era=lambda p: -p['era'], ip=lambda p: p['outs'], w=lambda p: p['w'], so=lambda p: p['so'], whip=lambda p: -p['whip'],
           kr=lambda p: p['so'] / p['bf'], bbr=lambda p: -p['bb'] / p['bf'], fip=lambda p: -(p['fip'] or 0), erap=lambda p: p['erap'])


def season_pr(rows, s, pit):
    if pit:
        group = [p for p in rows if role(p) and p['bf'] > 0 and (role(p) == 'SP') == (role(s) == 'SP')]
        keys = PPR
    else:
        group = [h for h in rows if h['pa'] >= 60]
        keys = HPR
    out = {}
    for k, f in keys.items():
        v = f(s)
        a = [f(x) for x in group]
        a = [x for x in a if x == x]  # drop NaN (ERA+ of a pitcher with no innings)
        if v != v or not a:
            continue
        lt, le = sum(x < v for x in a), sum(x <= v for x in a)
        out[k] = max(0, min(100, round((lt + le) / 2 / len(a) * 100)))  # same formula as prOf; lower-is-better stats are negated above
    return out


def role(p):
    if p['gs'] >= 8 and p['outs'] >= 120:
        return 'SP'
    if p['sv'] >= 8:
        return 'CL'
    if p['gs'] <= 3 and p['outs'] >= 45:
        return 'RP'
    return None


# the numbers the game rates on: hitBlendRaw's OBP/SLG stand-in for wOBA, pitBlendRaw's half ERA half FIP
def hraw_line(obp, slg):
    return (obp * 1.8 + slg) / 3.1


def praw_line(era, fip):
    return .5 * era + .5 * fip if fip else era


def then_base(H, P):
    H = [h for h in H if h['pa'] >= 60]
    P = [p for p in P if role(p) and p['bf'] > 0]
    hw, pw = sum(h['pa'] for h in H), sum(p['bf'] for p in P)
    tot = lambda k: sum(h[k] for h in H)
    nonhr = tot('s1') + tot('s2') + tot('s3')
    split = dict(s1=tot('s1') / nonhr, s2=tot('s2') / nonhr, s3=tot('s3') / nonhr)  # pitcher tables have no 2B / 3B allowed
    ph = sum(p['h'] - p['hr'] for p in P)
    return dict(
        h=dict(k=tot('so') / hw, bb=tot('bb') / hw, s1=tot('s1') / hw, s2=tot('s2') / hw, s3=tot('s3') / hw, hr=tot('hr') / hw),
        p=dict(k=sum(p['so'] for p in P) / pw, bb=sum(p['bb'] for p in P) / pw, hr=sum(p['hr'] for p in P) / pw,
               **{k: ph * split[k] / pw for k in split}),
        split=split,
        hb=sum(hraw_line(h['obp'], h['slg']) * h['pa'] for h in H) / hw,
        pb=sum(praw_line(p['era'], p['fip']) * p['bf'] for p in P) / pw)


# today's league, read exactly as the game reads pool_cpbl.json (computeLG / computeLGP)
def now_base(pool):
    H = [p for p in pool if p['type'] == 'H']
    P = [p for p in pool if p['type'] == 'P']
    bf = lambda p: (p.get('bfg') or 4) * (p.get('g') or 1)
    hraw = lambda p: p['woba'] if p.get('woba') else hraw_line(float(p['obp']), float(p['slg']))
    praw = lambda p: praw_line(float(p['era']), p.get('fip'))
    hw, pw = sum(p['pa'] for p in H), sum(bf(p) for p in P)
    return dict(h={k: sum(p['r'][k] * p['pa'] for p in H) / hw for k in KEYS},
                p={k: sum(p['r'][k] * bf(p) for p in P) / pw for k in KEYS},
                hb=sum(hraw(p) * p['pa'] for p in H) / hw, pb=sum(praw(p) * bf(p) for p in P) / pw)


# the official site labels past seasons with the franchise's current short name
def team_name(t, y):
    if t == 'Lamigo':
        return 'La New熊' if y <= 2010 else 'Lamigo桃猿'
    if t == '統一7-ELEVEn獅' and y < 2008:
        return '統一獅'
    return {'兄弟': '兄弟象', '中信': '中信鯨', '興農': '興農牛', '誠泰': '誠泰COBRAS', '米迪亞': '米迪亞暴龍', '義大': '義大犀牛'}.get(t, t)


def f3(x):
    return ('%.3f' % x).replace('0.', '.', 1) if x < 1 else '%.3f' % x


if '--fetch' in sys.argv:  # download only (no pool needed), e.g. on a machine whose network reaches cpbl.com.tw
    for y in sorted({e['y'] for e in LIST}):
        d = season(y)
        print(y, 'league', {k: round(v, 4) for k, v in d['then']['h'].items()}, 'listed', [x['n'] for x in d['H'] + d['P']])
    sys.exit()
now = now_base(json.load(open(os.path.join(SRC, 'pool_cpbl.json'), encoding='utf-8')))
out, missing = [], []
for e in LIST:
    d = season(e['y'])
    H, P, then = d['H'], d['P'], d['then']
    pit = e['pos'] in ('SP', 'RP', 'CL')
    cand = [p for p in (P if pit else H) if p['n'] == e['n']]
    if not cand:
        missing.append(f"{e['n']} {e['y']}: not in that season's table")
        continue
    s = max(cand, key=lambda p: p['bf'] if pit else p['pa'])  # traded mid-season: the team with the most work
    # an id names one exact card for good: a live game replays from it, so a card whose game data changes takes a new
    # version ("v" in the list) and its old form goes on in legends_cpbl_retired.json
    pid = f"L{e['y']}{s['a'] or zlib.crc32(e['n'].encode())}" + (f"v{e['v']}" if e.get('v') else '')
    if pit:
        bf, nonhr = s['bf'], s['h'] - s['hr']
        r = dict(k=s['so'] / bf, bb=s['bb'] / bf, hr=s['hr'] / bf, **{k: nonhr * then['split'][k] / bf for k in ('s1', 's2', 's3')})
        raw = praw_line(s['era'], s['fip'])
        p = dict(id=pid, n=s['n'], zh=None, t=team_name(s['t'], e['y']), pos=e['pos'], type='P', g=int(s['g']), gs=int(s['gs']),
                 ip=f"{s['outs'] // 3}.{s['outs'] % 3}", era='%.2f' % s['era'], whip='%.2f' % s['whip'],
                 w=int(s['w']), l=int(s['l']), sv=int(s['sv']), hld=int(s['hld']), so=int(s['so']),
                 bfg=bf / max(1, s['g']), np=s['np'] / max(1, s['g']), ppa=s['np'] / max(1, bf) if s['np'] else None, velo=None,
                 fip=s['fip'], erap=s['erap'], whiff=None, gbp=None, opsp=None,
                 m=max(.8, min(1.25, raw / s['era'])) if s['era'] and s['fip'] else 1,
                 nera=round(raw * now['pb'] / then['pb'], 3))
        side = 'p'
    else:
        pa = s['pa']
        r = dict(k=s['so'] / pa, bb=s['bb'] / pa, s1=s['s1'] / pa, s2=s['s2'] / pa, s3=s['s3'] / pa, hr=s['hr'] / pa,
                 gidp=s['gidp'] / pa, sbr=s['sb'] / pa)
        p = dict(id=pid, n=s['n'], zh=None, t=team_name(s['t'], e['y']), pos=e['pos'], type='H', pa=int(pa), avg=f3(s['avg']), obp=f3(s['obp']),
                 slg=f3(s['slg']), ops=f3(s['ops']), hr=int(s['hr']), rbi=int(s['rbi']), sb=int(s['sb']),
                 woba=None, wrc=None, opsp=s['opsp'] or None, iso=round(s['slg'] - s['avg'], 3), whiff=None, gbp=None, uzr=None, frm=None,
                 spd=round(26 + min(3.5, (s['sb'] + s['cs']) / pa * 70), 1),
                 nwoba=round(hraw_line(s['obp'], s['slg']) * now['hb'] / then['hb'], 4))
        side = 'h'
    p['r'] = {**r, **{k: r[k] * now[side][k] / then[side][k] for k in KEYS if then[side][k] > 0}}
    p['rk'], p['rbb'] = round(r['k'], 4), round(r['bb'], 4)  # as played, for the card; r is on today's footing
    p.update(yr=e['y'], legend=True, pr=s['pr'])
    out.append(p)
    print(f"{p['n']:<4}{e['y']} {e['pos']:<3} {p['t']:<8} " + (
        f"ERA {p['era']} FIP {p['fip']}  league {then['pb']:.2f} -> rated {p['nera']:.2f} (today {now['pb']:.2f})" if pit else
        f"{p['avg']}/{p['obp']}/{p['slg']} {p['pa']}PA  league {then['hb']:.3f} -> rated {p['nwoba']:.3f} (today {now['hb']:.3f})"))

# A game in progress holds its cards by id and both phones replay it from them, so a shipped id must keep its game
# data for good. (Changing 4 positions and dropping 3 ids broke the ranked series that were on during that deploy.)
# A card dropped from the list moves to legends_cpbl_retired.json (readable, never dealt); a card whose game data
# would change under the same id stops the run: give it "v" in the list instead.
OUT, RET = os.path.join(SRC, 'legends_cpbl.json'), os.path.join(SRC, 'legends_cpbl_retired.json')
DISPLAY = {'t', 'zh', 'pr', 'rk', 'rbb'}   # shown on the card only; the game never reads them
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
print('wrote legends_cpbl.json', len(out), 'players;', len(retired), 'retired ids kept readable')
if missing:
    print('missing:\n  ' + '\n  '.join(missing))
