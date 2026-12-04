"""Build legends_cpbl.json: CPBL legends from past seasons, put on today's footing.

    python3 source/fetch_legends.py

Reads legends_cpbl_list.json ({"n": name, "y": season, "pos": position} per player), fetches each
season it names with fetch_cpbl.py (cached in source/legend_seasons/), and writes legends_cpbl.json.
Then run source/build.py.

Era adjustment: every rate the games use (K, BB, 1B, 2B, 3B, HR per plate appearance) is scaled by
today's league rate over that season's, for hitters against that season's hitters and for pitchers
against that season's pitchers (the same weighting the game uses for its own league averages). The
number the rating reads (wOBA for a hitter, ERA/FIP for a pitcher) is scaled the same way, into
nwoba / nera. The season line shown on the card stays exactly as it was.
"""
import json, os, subprocess, sys

SRC = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(SRC, 'legend_seasons')
LIST = json.load(open(os.path.join(SRC, 'legends_cpbl_list.json'), encoding='utf-8'))
NOW = json.load(open(os.path.join(SRC, 'pool_cpbl.json'), encoding='utf-8'))
KEYS = ['k', 'bb', 's1', 's2', 's3', 'hr']
os.makedirs(CACHE, exist_ok=True)


def season(y):
    path = os.path.join(CACHE, f'{y}.json')
    if not os.path.exists(path):
        print(f'fetching {y} ...')
        r = subprocess.run([sys.executable, os.path.join(SRC, 'fetch_cpbl.py'), str(y)], env={**os.environ, 'CPBL_OUT': path})
        if r.returncode or not os.path.exists(path):
            return None
    return json.load(open(path, encoding='utf-8'))


# the same numbers the game reads (hitBlendRaw / pitBlendRaw / computeLG / computeLGP)
def hraw(p):
    return p['woba'] if p.get('woba') else (float(p['obp']) * 1.8 + float(p['slg'])) / 3.1


def praw(p):
    e = float(p['era'])
    return .5 * e + .5 * p['fip'] if p.get('fip') is not None else e


def bf(p):
    return (p.get('bfg') or 4) * (p.get('g') or 1)


def base(pool):
    H = [p for p in pool if p['type'] == 'H']
    P = [p for p in pool if p['type'] == 'P']
    hw, pw = sum(p['pa'] for p in H), sum(bf(p) for p in P)
    return dict(
        h={k: sum(p['r'][k] * p['pa'] for p in H) / hw for k in KEYS},
        p={k: sum(p['r'][k] * bf(p) for p in P) / pw for k in KEYS},
        hb=sum(hraw(p) * p['pa'] for p in H) / hw,
        pb=sum(praw(p) * bf(p) for p in P) / pw)


now = base(NOW)
out, missing = [], []
for e in LIST:
    pool = season(e['y'])
    if pool is None:
        missing.append(f"{e['n']} {e['y']}: season not available")
        continue
    pit = e['pos'] in ('SP', 'RP', 'CL')
    hit = [p for p in pool if p['n'] == e['n'] and p['type'] == ('P' if pit else 'H')]
    if not hit:
        missing.append(f"{e['n']} {e['y']}: not in that season's list (too few PA / innings, or a different name)")
        continue
    p, then = dict(hit[0]), base(pool)
    side = 'p' if pit else 'h'
    p['r'] = {**p['r'], **{k: p['r'][k] * now[side][k] / then[side][k] for k in KEYS if then[side][k] > 0}}
    if pit:
        p['nera'] = round(praw(p) * now['pb'] / then['pb'], 3)
    else:
        p['nwoba'] = round(hraw(p) * now['hb'] / then['hb'], 4)
    p.update(id=f"L{e['y']}{p['id']}", pos=e['pos'], yr=e['y'], legend=True)
    for k in ('poss', 'pdef', 'pinn'):
        p.pop(k, None)
    out.append(p)
    print(f"{p['n']:<6}{e['y']}  {e['pos']:<3}  " + (f"ERA {p['era']} -> rated as {p['nera']:.2f}" if pit else f"OPS {p['ops']} -> rated wOBA {p['nwoba']:.3f}"))

json.dump(out, open(os.path.join(SRC, 'legends_cpbl.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('wrote legends_cpbl.json', len(out), 'players')
if missing:
    print('missing:\n  ' + '\n  '.join(missing))
