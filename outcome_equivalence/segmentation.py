"""Adapted serial-road grouping from the historical OE13 analysis."""
from collections import defaultdict, Counter

def require(b, msg):
    if not b:
        raise RuntimeError(msg)

def serial_road_groups(arcs, classes, protected, variant):
    """Return road membership and rejection diagnostics."""
    require(variant in ('A', 'B'), 'Unknown variant')
    roads=defaultdict(list); incidence=defaultdict(set); neighbors=defaultdict(set)
    for a in arcs:
        r,u,v=map(int,(a['source_d8_fid'],a['from_node'],a['to_node'])); roads[r].append((u,v)); incidence[u].add(r); incidence[v].add(r); neighbors[u].add(v); neighbors[v].add(u)
    require(set(roads)<=classes.keys(),'Road classification coverage')
    ends={}; direction={}
    for r,edges in roads.items():
        adj=defaultdict(set); directed=set(edges)
        for u,v in edges: adj[u].add(v); adj[v].add(u)
        ep=sorted(n for n,a in adj.items() if len(a)==1)
        if len(ep)!=2 or any(n in a or len(a)>2 for n,a in adj.items()): continue
        path=[ep[0]]
        while path[-1]!=ep[1]:
            nxt=adj[path[-1]]-set(path[-2:]);
            if len(nxt)!=1 or next(iter(nxt)) in path: break
            path.append(next(iter(nxt)))
        if len(path)!=len(adj) or path[-1]!=ep[1]: continue
        ends[r]=set(ep)
        pairs=list(zip(path,path[1:])); f=all(e in directed for e in pairs); b=all((v,u) in directed for u,v in pairs)
        # Only uniform direction patterns; partial reverse paths remain singleton.
        if not (f or b) or any((e in directed)!=f or ((e[1],e[0]) in directed)!=b for e in pairs): continue
        direction[r]={ep[0]:(b,f),ep[1]:(f,b)} # incoming, outgoing
    parent={r:r for r in roads}; joins=[]; rejects=Counter()
    def find(r):
        while parent[r]!=r: r=parent[r]
        return r
    for n,rs in sorted(incidence.items()):
        if len(rs)!=2 or n in protected or len(neighbors[n])!=2 or n in neighbors[n]: continue
        a,b=sorted(rs)
        if n not in ends.get(a,set()) or n not in ends.get(b,set()): continue
        if a not in direction or b not in direction: rejects['nonuniform_direction']+=1; continue
        ai,ao=direction[a][n]; bi,bo=direction[b][n]
        if (ai,ao)!=(bo,bi): rejects['direction_mismatch']+=1; continue
        if variant=='A' and (classes[a]!=classes[b] or classes[a] in ('','unknown','multiple')): rejects['classification']+=1; continue
        joins.append((n,a,b)); x,y=find(a),find(b)
        if x!=y: parent[max(x,y)]=min(x,y)
    groups=defaultdict(list)
    for r in sorted(roads): groups[find(r)].append(r)
    # Cyclic groups are conservatively split back into singleton units.
    counts=Counter(find(a) for n,a,b in joins)
    cyclic=[g for g,rs in groups.items() if counts[g]>=len(rs)]
    for g in cyclic:
        for r in groups.pop(g): groups[r]=[r]
    mapping={r:g for g,rs in groups.items() for r in rs}
    require(set(mapping)==set(roads) and sum(map(len,groups.values()))==len(roads),'Membership conservation')
    require(all(len(groups[mapping[r]])==1 for r in roads if r not in direction),'Ambiguous road merged')
    return mapping, dict(rejects), len(cyclic)
