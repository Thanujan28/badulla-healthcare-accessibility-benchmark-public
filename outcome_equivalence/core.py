"""Reusable functions extracted from the historical OE1 audit."""
import csv
import codecs
import hashlib
import io
import math
import tempfile
from pathlib import Path
from collections import Counter, defaultdict
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

def require(ok, msg):
    if not ok:
        raise RuntimeError(str(msg))

def csv_matrix(data):
    # Compare complete parsed field values, including quoted embedded newlines.
    with io.StringIO(data.decode('utf-8-sig'), newline='') as f:
        return list(csv.reader(f, strict=True))

def recover_csv_identity(raw, expected_sha256, expected_bytes=None):
    """Verify exact identity or recover the historical bytes IN MEMORY only."""
    current = hashlib.sha256(raw).hexdigest()
    provenance = {
        'current_sha256': current, 'current_bytes': len(raw),
        'historical_sha256': expected_sha256, 'historical_bytes': expected_bytes,
        'matching_transformations': [], 'tested_sha256': {}
    }
    if current == expected_sha256 and (expected_bytes is None or len(raw)==expected_bytes):
        provenance['status'] = 'EXACT_HISTORICAL_MATCH'
        provenance['matching_transformations'] = ['ORIGINAL_BYTES']
        return raw, provenance
    try:
        raw.decode('utf-8-sig', errors='strict')
    except UnicodeDecodeError:
        provenance['status'] = 'UNRESOLVED_NOT_UTF8'
        return None, provenance
    payload = raw.removeprefix(codecs.BOM_UTF8)
    lf = payload.replace(b'\r\n',b'\n').replace(b'\r',b'\n')
    candidates = {}
    for label, ending in [('LF',b'\n'),('CRLF',b'\r\n'),('CR',b'\r')]:
        data = lf.replace(b'\n',ending)
        for name, body in [('UNCHANGED_END',data),
                           ('NO_FINAL_NEWLINE',data.rstrip(b'\r\n')),
                           ('ONE_FINAL_NEWLINE',data.rstrip(b'\r\n')+ending)]:
            for bomname,bom in [('NO_BOM',b''),('WITH_BOM',codecs.BOM_UTF8)]:
                candidates[f'{label}_{name}_{bomname}'] = bom+body
    matched = []
    for label, data in candidates.items():
        digest = hashlib.sha256(data).hexdigest()
        provenance['tested_sha256'][label] = digest
        if digest == expected_sha256 and (expected_bytes is None or len(data)==expected_bytes):
            matched.append((label,data))
    provenance['matching_transformations'] = [name for name,_ in matched]
    if not matched:
        provenance['status'] = 'UNRESOLVED_HISTORICAL_DIGEST_MISMATCH'
        return None, provenance
    historical = matched[0][1]
    require(all(data==historical for _,data in matched),'Historical byte candidate disagreement')
    # Even if original bytes are recovered, reject any difference in parsed fields.
    # A terminal blank CSV record is not a field value; ignore empty records only.
    try:
        identical = ([r for r in csv_matrix(raw) if r] ==
                     [r for r in csv_matrix(historical) if r])
    except (csv.Error,UnicodeError):
        identical = False
    provenance['parsed_fields_identical'] = identical
    if not identical:
        provenance['status'] = 'HISTORICAL_BYTES_RECOVERABLE_BUT_PARSED_FIELDS_DIFFER'
        return None, provenance
    provenance['status'] = 'HISTORICAL_BYTES_RECOVERABLE_BY_NORMALIZATION'
    return historical, provenance

def reach_value(v):
    if v is None:
        raise RuntimeError('Null reachability status')
    if isinstance(v, (bool, int, float)) and v in (0, 1):
        return int(v)
    x = str(v).strip().upper()
    if x in ('1', 'TRUE', 'REACHABLE', 'YES'):
        return 1
    if x in ('0', 'FALSE', 'UNREACHABLE', 'NO'):
        return 0
    raise RuntimeError(f'Unknown reachability status {v!r}')

def replay(path, config_keys, origin_keys, columns, progress=True):
    """Stream facts into arrays ordered by exact keys; reject duplicates/missing pairs."""
    pf = pq.ParquetFile(path)
    require(pf.metadata.num_rows == len(config_keys)*len(origin_keys), 'Unexpected parquet row count')
    n, k = len(config_keys), len(origin_keys)
    cidx = {x:i for i,x in enumerate(config_keys)}
    oidx = {x:i for i,x in enumerate(origin_keys)}
    require(len(cidx)==n and len(oidx)==k, 'Duplicate reference keys')
    seen = np.zeros(n*k, dtype=np.bool_)
    reach = np.zeros(n*k, dtype=np.uint8)
    times = np.zeros(n*k, dtype='<f8')
    dest = np.zeros(n*k, dtype='<i4')
    facility_codes = {}
    total = 0
    next_update = 1_000_000
    cfg, org, reachable, seconds, facility = columns
    st = pf.schema_arrow.field(seconds).type
    require(pa.types.is_floating(st) or pa.types.is_integer(st),
            f'Time column is not a numeric float or integer: {st}; verify original serialization')
    for batch in pf.iter_batches(batch_size=100_000, columns=list(columns)):
        cols = {name:batch.column(batch.schema.get_field_index(name)) for name in columns}
        cc = np.fromiter((cidx[str(v)] for v in cols[cfg].to_pylist()), dtype=np.int64, count=batch.num_rows)
        oo = np.fromiter((oidx[str(v)] for v in cols[org].to_pylist()), dtype=np.int64, count=batch.num_rows)
        flat = cc*k+oo
        require(len(np.unique(flat))==len(flat) and not seen[flat].any(), 'Duplicate configuration-origin pair')
        rr = np.fromiter((reach_value(v) for v in cols[reachable].to_pylist()), dtype=np.uint8, count=batch.num_rows)
        mask = rr.astype(bool)
        original = cols[seconds].to_numpy(zero_copy_only=False)
        if pa.types.is_integer(st):
            require(not np.any(np.abs(original[mask])>2**53), 'Unsafe integer-to-float time conversion')
        tt = np.asarray(original, dtype='<f8').copy()
        require(np.all(np.isfinite(tt[mask])) and np.all(tt[mask]>=0), 'Reachable origin with invalid travel time')
        require(not np.isfinite(tt[~mask]).any(), 'Unreachable origin contains finite time; inspect original missing-value encoding')
        tt[~mask] = 0
        tt[tt==0] = 0  # numerical equality treats -0 and +0 identically
        ff = np.zeros(batch.num_rows, dtype='<i4')
        for j,v in enumerate(cols[facility].to_pylist()):
            if mask[j]:
                require(v is not None and str(v).strip() != '', 'Reachable origin missing destination')
                # Exact string/number value; never use fuzzy names or spatial matching.
                key = (type(v).__name__, v)
                if key not in facility_codes:
                    facility_codes[key] = len(facility_codes)+1
                ff[j] = facility_codes[key]
            else:
                # Unreachable destinations are not part of the documented outcome tuple.
                # Reject nonempty non-sentinel destination identifiers rather than ignore them.
                require(v is None or str(v).strip().upper() in ('', 'UNREACHABLE','NONE','NULL','NAN','-1'),
                        f'Unreachable origin has destination value {v!r}')
        seen[flat] = True
        reach[flat] = rr
        times[flat] = tt
        dest[flat] = ff
        total += batch.num_rows
        if progress and total >= next_update:
            print(f'Origin replay: {total:,}/{n*k:,}', flush=True)
            next_update += 1_000_000
    require(total==n*k and seen.all(), 'Missing configuration-origin pairs')
    return reach.reshape(n,k), times.reshape(n,k), dest.reshape(n,k), len(facility_codes)

def group_vectors(reach, times, dest, rounding=None):
    """Hash numerically equal stored vectors, checking every same-hash vector exactly."""
    result = []
    representative = {}
    for i in range(reach.shape[0]):
        t = times[i] if rounding is None else np.round(times[i], decimals=rounding)
        h = hashlib.sha256()
        h.update(reach[i].tobytes())
        h.update(t.tobytes())
        h.update(dest[i].tobytes())
        d = h.hexdigest()
        if d in representative:
            j = representative[d]
            other = times[j] if rounding is None else np.round(times[j], decimals=rounding)
            require(np.array_equal(reach[i], reach[j]) and np.array_equal(t, other) and np.array_equal(dest[i],dest[j]), 'Hash collision / unequal vectors')
        else:
            representative[d] = i
        result.append(d)
    return result

def partition_diagnostics(keys, historical, replayed):
    h2r, r2h = defaultdict(set), defaultdict(set)
    for k,r in zip(keys,replayed,strict=True):
        h = historical[k]
        h2r[h].add(r)
        r2h[r].add(h)
    return {'historical_classes':len(h2r), 'replayed_classes':len(r2h),
            'historical_classes_split':sum(len(v)>1 for v in h2r.values()),
            'replayed_classes_merge':sum(len(v)>1 for v in r2h.values()),
            'partition_bijection':all(len(v)==1 for v in h2r.values()) and all(len(v)==1 for v in r2h.values())}

def grouping(configs, mapping, baseline, global_counts):
    c = Counter(mapping[x] for x in configs)
    changed = {x:n for x,n in c.items() if x!=baseline}
    n = sum(changed.values())
    repeating = sum(v for v in changed.values() if v>1)
    global_repeating = sum(v for h,v in changed.items() if global_counts[h]>1)
    return {'physical_configurations':len(configs), 'distinct_outcomes':len(c),
            'baseline_equivalent_configurations':c.get(baseline,0),
            'changed_configurations':n, 'distinct_changed_outcomes':len(changed),
            'changed_singleton_outcomes':sum(v==1 for v in changed.values()),
            'changed_repeated_outcomes':sum(v>1 for v in changed.values()),
            'changed_configurations_in_repeated_outcomes_within_scope':repeating,
            'changed_configurations_in_repeated_outcomes_global':global_repeating,
            'changed_repeat_pct_within_scope':100*repeating/n if n else None,
            'changed_repeat_pct_global':100*global_repeating/n if n else None,
            'changed_excess_configurations':n-len(changed),
            'changed_count_reduction_pct':100*(n-len(changed))/n if n else None}

def summarize(labels, configs, mapping, baseline, global_counts, scope, **extra):
    return {'scope':scope, **extra, 'scenario_labels':len(labels), **grouping(configs,mapping,baseline,global_counts)}

def weighted_rows(labels, configs, mapping, baseline, metric, scope):
    out = []
    for filter_name in ('ALL', 'CHANGED_ONLY'):
        chosen = configs if filter_name=='ALL' else {c for c in configs if mapping[c]!=baseline}
        selected_labels = [x['configuration_key'] for x in labels if x['configuration_key'] in chosen]
        reps = {}
        for c in sorted(chosen):
            reps.setdefault(mapping[c],c)
        for mode, seq in [('SCENARIO_LABEL',selected_labels),('PHYSICAL_CONFIGURATION',sorted(chosen)),('DISTINCT_OUTCOME',list(reps.values()))]:
            if not seq:
                continue
            lost = [metric[c]['lost'] for c in seq]
            cover = [metric[c]['coverage_loss_15'] for c in seq]
            out.append({'scope':scope,'filter':filter_name,'weighting':mode,'units':len(seq),
                        'units_with_disconnection':sum(x>0 for x in lost),
                        'disconnection_share_pct':100*sum(x>0 for x in lost)/len(seq),
                        'mean_disconnected_population':math.fsum(lost)/len(seq),
                        'mean_15min_coverage_loss_population':math.fsum(cover)/len(seq)})
    return out

def self_test():
    # Exact match, reversible UTF-8 BOM/line ending changes, wrong contents,
    # wrong size, and altered embedded newline values.
    historical=codecs.BOM_UTF8+b'a,b\r\n1,2\r\n'
    current=b'a,b\n1,2\n'
    pin=hashlib.sha256(historical).hexdigest()
    r,m=recover_csv_identity(historical,pin,len(historical))
    require(r==historical and m['status']=='EXACT_HISTORICAL_MATCH','Exact provenance gate')
    r,m=recover_csv_identity(current,pin,len(historical))
    require(r==historical and m['status']=='HISTORICAL_BYTES_RECOVERABLE_BY_NORMALIZATION','Normalisation provenance gate')
    require(recover_csv_identity(b'a,b\n1,3\n',pin,len(historical))[0] is None,'Changed content accepted')
    require(recover_csv_identity(current,pin,len(historical)+1)[0] is None,'Wrong byte count accepted')
    embedded=b'a,b\r\n1,"x\r\ny"\r\n'
    converted=embedded.replace(b'\r\n',b'\n')
    require(recover_csv_identity(converted,hashlib.sha256(embedded).hexdigest())[0] is None,'Changed quoted field accepted')
    print('Synthetic historical digest recovery and source-content guards: PASS',flush=True)
    # Includes shuffled rows, shared non-baseline vector, equal aggregate loss but
    # distinct vector, signed zero, one unreachable origin, and duplicate rejection.
    keys=['B','A','C','D']; origin=['g1','g2','g3']
    r=[]
    for k in keys:
        for j,o in enumerate(origin):
            alive=not(k in ('A','C') and j==1) and not(k=='D' and j==2)
            r.append(dict(configuration_key=k,origin_id=o,disrupted_reachable=alive,
                          disrupted_travel_sec=(float(j) if alive else None),
                          disrupted_facility_id=('f1' if alive else None)))
    r[0]['disrupted_travel_sec']=-0.0
    cols=('configuration_key','origin_id','disrupted_reachable','disrupted_travel_sec','disrupted_facility_id')
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'test.parquet';pq.write_table(pa.Table.from_pylist(r[::-1]),path,row_group_size=5)
        re,ti,de,nf=replay(path,keys,origin,cols,False)
        hh=group_vectors(re,ti,de)
        require(len(set(hh))==3 and hh[1]==hh[2] and hh[1]!=hh[3] and nf==1,'Synthetic grouping error')
        mapping={'B':'O0','A':'O1','C':'O1','D':'O2'}
        require(partition_diagnostics(keys,mapping,hh)['partition_bijection'],'Synthetic bijection error')
        require(not partition_diagnostics(keys,{'B':'0','A':'1','C':'2','D':'3'},hh)['partition_bijection'],'Merge gate failed')
        require(not partition_diagnostics(keys,{'B':'0','A':'1','C':'1','D':'1'},hh)['partition_bijection'],'Split gate failed')
        g=grouping(set(keys),mapping,'O0',Counter(mapping.values()))
        require(g['changed_configurations']==3 and g['distinct_changed_outcomes']==2 and g['changed_configurations_in_repeated_outcomes_within_scope']==2,'Synthetic multiplicity')
        ll=[{'configuration_key':k} for k in keys]+[{'configuration_key':'A'}]
        metric={k:{'lost':int(k!='B')*10,'coverage_loss_15':0} for k in keys}
        ww=weighted_rows(ll,set(keys),mapping,'O0',metric,'SYNTH')
        require([x['units'] for x in ww]==[5,4,3,4,3,2],'Synthetic estimand denominators')
        require(ww[0]['disconnection_share_pct']==80 and ww[1]['disconnection_share_pct']==75 and abs(ww[2]['disconnection_share_pct']-100*2/3)<1e-8,'Synthetic weight calculation')
        bad=r.copy();bad[-1]=bad[0];pq.write_table(pa.Table.from_pylist(bad),path)
        try:replay(path,keys,origin,cols,False)
        except RuntimeError as e:require('Duplicate' in str(e),'Wrong duplicate failure')
        else:raise RuntimeError('Duplicate rejection failed')
    print('Synthetic exact replay, merge/split, weighting and duplicate tests: PASS',flush=True)
