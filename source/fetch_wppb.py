"""Add wild pitches (pitchers) and passed balls (catchers) to the player pools, for engine 2.

    python3 source/fetch_wppb.py 2026

Pitchers get wp (wild pitches); anyone who caught gets pb (passed balls) and ci (innings caught).
MLB: statsapi.mlb.com. CPBL: wild pitches from the 中華職棒 official season table, passed balls from each
catcher's official fielding page, innings caught from 野球革命 (rebas.tw).
The numbers are saved to wppb_<year>.json beside this script and then written into pool.json and
pool_cpbl.json where those exist (`--apply` re-applies a saved file without downloading).
Only engine-2 series read these fields, so adding them leaves series in progress unchanged.
"""
import json, os, re, sys, time, urllib.parse, urllib.request, http.cookiejar

YEAR = next((a for a in sys.argv[1:] if a.isdigit()), '2026')
SRC = os.path.dirname(os.path.abspath(__file__))
SAVE = os.path.join(SRC, f'wppb_{YEAR}.json')
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/126 Safari/537.36'
jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def get(url, data=None, headers=None, tries=3):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={'User-Agent': UA, **(headers or {})})
            with opener.open(req, timeout=120) as r:
                return r.read().decode('utf-8')
        except Exception as e:
            if k == tries - 1:
                raise
            print('  retry', url[:80], e)
            time.sleep(3)


def ip_of(s):  # "12.2" innings -> 12.667
    w, _, f = str(s).partition('.')
    return int(w or 0) + int(f or 0) / 3


def fetch():
    out = {'MLB': {'wp': {}, 'pb': {}}, 'CPBL': {'wp': {}, 'pb': {}}}
    # ---------- MLB ----------
    api = 'https://statsapi.mlb.com/api/v1/stats?stats=season&season={}&sportId=1&playerPool=ALL&limit=3000&group='.format(YEAR)
    best = {}
    for s in json.loads(get(api + 'pitching'))['stats'][0]['splits']:  # the same split fetch_stats.py keeps: most batters faced
        pid = s['player']['id']
        if pid not in best or s['stat'].get('battersFaced', 0) > best[pid]['stat'].get('battersFaced', 0):
            best[pid] = s
    out['MLB']['wp'] = {str(k): s['stat'].get('wildPitches', 0) for k, s in best.items()}
    for s in json.loads(get(api + 'fielding&position=C'))['stats'][0]['splits']:
        if s.get('position', {}).get('abbreviation', 'C') != 'C':
            continue
        pid = str(s['player']['id'])
        o = out['MLB']['pb'].setdefault(pid, {'pb': 0, 'ci': 0.0, 'n': s['player']['fullName']})
        o['pb'] += s['stat'].get('passedBall', 0)
        o['ci'] += ip_of(s['stat'].get('innings', 0))
    print('MLB pitchers', len(out['MLB']['wp']), 'catchers', len(out['MLB']['pb']))

    # ---------- CPBL ----------
    URL = 'https://www.cpbl.com.tw/stats/recordall'
    page = get(URL)
    tok = re.search(r'name="__RequestVerificationToken" type="hidden" value="([^"]+)"', page).group(1)

    def table(position, defence):
        # sorted by a counting column so the site lists everyone, not only qualified players; pages count from 0.
        # A player traded mid-season has a row per team: rows are kept per (player, cells).
        rows, seen = [], set()
        for idx in range(0, 30):
            form = urllib.parse.urlencode({'__RequestVerificationToken': tok, 'Year': YEAR, 'KindCode': 'A', 'Position': position,
                                           'Online': '01', 'DefenceType': defence, 'Sortby': '03' if position == '01' else '11', 'PageSize': '60',
                                           'IndexOfPages': str(idx), 'ExecAction': 'Q'}).encode()
            html = get(URL, form)
            head = [re.sub(r'<[^>]+>', '', x).strip() for x in re.findall(r'<th[^>]*>(.*?)</th>', html, re.S)]
            trs = re.findall(r'<tr.*?</tr>', html, re.S)[1:]
            new = 0
            for r in trs:
                m = re.search(r'<span class="name"><a[^>]*person\?acnt=(\d+)[^>]*>([^<]+)</a>', r)
                cells = [re.sub(r'<[^>]+>', '', c).strip() for c in re.findall(r'<td class="num">(.*?)</td>', r, re.S)]
                if not m or (m.group(1), tuple(cells)) in seen:
                    continue
                seen.add((m.group(1), tuple(cells)))
                rows.append((m.group(1), m.group(2).strip().lstrip('#'), dict(zip(head[1:], cells))))  # '#': no longer on a roster
                new += 1
            if len(trs) < 60 or new == 0:
                break
        return rows

    for acnt, name, c in table('02', '99'):
        out['CPBL']['wp'][name] = out['CPBL']['wp'].get(name, 0) + int(c.get('暴投') or 0)
    print('CPBL pitchers', len(out['CPBL']['wp']))
    # innings caught (rebas), passed balls (each catcher's official fielding page)
    league = json.loads(get('https://www.rebas.tw/api/leagues/CPBL'))['data']
    sid = next(s for s in league['seasons'] if s['year'] == int(YEAR) and s['type'] == 'LEAGUE_MATCHES')['uniqid']
    inn = {}
    for r in json.loads(get(f'https://www.rebas.tw/api/catcher_framing?season_id={sid}'))['data']:
        inn[r['name']] = inn.get(r['name'], 0) + float(r.get('innings') or 0)
    for acnt, name in dict((a, n) for a, n, _ in table('01', '2')).items():
        p = get('https://www.cpbl.com.tw/team/person?acnt=' + acnt)
        t = re.search(r'url: "/team/getdefencescore".*?RequestVerificationToken: \'([^\']+)\'', p, re.S).group(1)
        r = json.loads(get('https://www.cpbl.com.tw/team/getdefencescore', urllib.parse.urlencode({'acnt': acnt, 'kindCode': 'A'}).encode(),
                           {'RequestVerificationToken': t, 'X-Requested-With': 'XMLHttpRequest'}))
        rows = [x for v in json.loads(r['DefenceScore']).values() for x in v
                if str(x.get('Year')) == YEAR and x.get('DefendStationName') == '捕手']
        pb, g = sum(x.get('PassedBallCnt') or 0 for x in rows), sum(x.get('TotalGames') or 0 for x in rows)
        # rebas innings when it has the catcher, else about eight innings a game
        out['CPBL']['pb'][name] = {'pb': pb, 'ci': round(inn.get(name) or g * 8, 1), 'g': g}
        time.sleep(.3)
    print('CPBL catchers', len(out['CPBL']['pb']))
    json.dump(out, open(SAVE, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('saved', SAVE)
    return out


def apply(out):
    for lg, fn in (('MLB', 'pool.json'), ('CPBL', 'pool_cpbl.json')):
        path = os.path.join(SRC, fn)
        if not os.path.exists(path):
            continue
        pool = json.load(open(path, encoding='utf-8'))
        key = (lambda p: str(p['id'])) if lg == 'MLB' else (lambda p: p['n'])
        W, B = out[lg]['wp'], out[lg]['pb']
        nw = nb = 0
        for p in pool:
            k = key(p)
            if p['type'] == 'P' and k in W:
                p['wp'] = W[k]; nw += 1
            if p['type'] == 'H' and k in B and B[k]['ci'] > 0:
                p['pb'] = B[k]['pb']; p['ci'] = round(B[k]['ci'], 1); nb += 1
        json.dump(pool, open(path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        print(fn, 'pitchers with wp', nw, '/', sum(p['type'] == 'P' for p in pool),
              ' catchers with pb', nb, '/', sum(p['pos'] == 'C' for p in pool))


if __name__ == '__main__':
    apply(json.load(open(SAVE, encoding='utf-8')) if '--apply' in sys.argv else fetch())
