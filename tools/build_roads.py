"""Turn an OpenStreetMap extract into small road files for the speed display.
Usage: python build_roads.py utah-latest.osm.pbf roads
Data (c) OpenStreetMap contributors, ODbL."""
import sys, re, json, math, os, collections, osmium
KINDS = {k + s for k in ('motorway','trunk','primary','secondary','tertiary','unclassified','residential') for s in ('', '_link')} | {'living_street'}
def mph(x):
    m = re.fullmatch(r'(\d{1,2}) ?mph', x or '')
    return int(m[1]) if m else None
def simplify(p, tol=2.5):
    """Drop points that are within a few metres of a straight line."""
    if len(p) < 3: return p
    k = 111320 * math.cos(math.radians(p[0][0])); keep = {0, len(p) - 1}; todo = [(0, len(p) - 1)]
    while todo:
        a, b = todo.pop(); far, at = 0, None
        dx, dy = (p[b][1] - p[a][1]) * k, (p[b][0] - p[a][0]) * 111320; n = dx * dx + dy * dy
        for i in range(a + 1, b):
            x, y = (p[i][1] - p[a][1]) * k, (p[i][0] - p[a][0]) * 111320
            t = max(0, min(1, (x * dx + y * dy) / n)) if n else 0
            d = math.hypot(x - t * dx, y - t * dy)
            if d > far: far, at = d, i
        if far > tol: keep.add(at); todo += [(a, at), (at, b)]
    return [p[i] for i in sorted(keep)]
tiles = collections.defaultdict(list); near = []
class H(osmium.SimpleHandler):
    def way(self, w):
        t = w.tags
        if t.get('highway') not in KINDS: return
        p = [(n.location.lat, n.location.lon) for n in w.nodes if n.location.valid()]
        if len(p) < 2: return
        p = simplify(p); m = mph(t.get('maxspeed'))
        f, b = mph(t.get('maxspeed:forward')), mph(t.get('maxspeed:backward'))
        f, b = m if f is None else f, m if b is None else b
        ow = t.get('oneway')
        o = -1 if ow == '-1' else 1 if ow == 'yes' or t.get('junction') == 'roundabout' or (t['highway'] == 'motorway' and ow != 'no') else 0
        q = [(round(a * 1e5), round(c * 1e5)) for a, c in p]; g = list(q[0])
        for u, v in zip(q, q[1:]): g += [v[0] - u[0], v[1] - u[1]]
        keys = set()
        for u, v in zip(p, p[1:]):
            la, lo = sorted((u[0], v[0])), sorted((u[1], v[1])); e = .0004
            for i in range(math.floor((la[0] - e) * 10), math.floor((la[1] + e) * 10) + 1):
                for j in range(math.floor((lo[0] - e) * 10), math.floor((lo[1] + e) * 10) + 1): keys.add((i, j))
        for k in keys: tiles[k].append([w.id, f, b, o, g])
        if 37.10 < p[0][0] < 37.22 and -113.40 < p[0][1] < -113.22: near.append((t['highway'], t.get('name') or t.get('ref') or '?', f or b))
H().apply_file(sys.argv[1], locations=True)
out = sys.argv[2]; os.makedirs(out, exist_ok=True); size = 0
for (i, j), ways in tiles.items():
    s = json.dumps(ways, separators=(',', ':')); size += len(s); open(f'{out}/{i}_{j}.json', 'w').write(s)
by = collections.defaultdict(lambda: [0, 0]); names = collections.defaultdict(set)
for h, n, l in near:
    by[h][1] += 1
    if l: by[h][0] += 1; names[n].add(l)
info = dict(files=len(tiles), bytes=size, hurricane_with_limit_of_total=by, hurricane_limits={k: sorted(v) for k, v in sorted(names.items())})
json.dump(info, open(f'{out}/info.json', 'w'), indent=1); print(json.dumps(info, indent=1))
