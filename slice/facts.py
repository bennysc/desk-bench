"""Turn drawing entities into order-free facts, and grade with no model judge."""
import json
R=lambda v:round(v,4)+0.0
def facts(ents):
    o=[]
    for e in ents:
        g=e['geometry']
        if g['type']=='circle': o.append(('circle',R(g['center']['x']),R(g['center']['y']),R(g['radius'])))
        elif g['type']=='lwPolyline' and g['closed']:
            v=[(R(p['p']['x']),R(p['p']['y'])) for p in g['vertices']]; w=v[::-1]   # any start corner, either direction
            o.append(('poly',)+min(tuple(q[i:]+q[:i]) for q in(v,w) for i in range(len(v))))
        else: o.append((g['type'],json.dumps(g,sort_keys=True)))
    return sorted(o,key=str)
def grade(got,want):
    left=list(got); hit=0
    for f in want:
        if f in left: left.remove(f); hit+=1
    return {'passed':hit==len(want) and not left,'facts':f'{hit}/{len(want)}','unexpected':len(left)}
