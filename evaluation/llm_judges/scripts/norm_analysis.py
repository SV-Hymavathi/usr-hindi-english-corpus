# -*- coding: utf-8 -*-
"""Name-normalised condition (Study 2, 29 Nov 2026; copy of names_analysis.py): judges see the outputs with names respelled as in the reference (normalize_names.py). Does this remove the judges' bias against the USR route?
Compares each judge with and without the note (qwen vs qwen_names, gptoss vs gptoss_names) on the same 1,200 Study 2 outputs.
Writes names_analysis.json and prints a summary."""
import json, os, re, math, random, statistics as st, sys
from scipy.stats import wilcoxon
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
SEG = [r for r in json.load(open(os.path.join(HERE, '..', 'lre_metrics', 'segments.json'), encoding='utf-8')) if r['study'] == 'S2']
PAIRS = [('qwen', 'qwen_norm'), ('gptoss', 'gptoss_norm')]


def load(j):
    f = os.path.join(HERE, 'judge_%s.jsonl' % j)
    if not os.path.exists(f): return None
    return {d['key']: d for d in map(json.loads, open(f, encoding='utf-8'))}


def sysname(s):
    for k, v in (('google', 'Google Translate'), ('indictrans', 'IndicTrans2'), ('gpt-oss', 'gpt-oss-120b'), ('ollama', 'Gemma 3 4B'), ('gemma', 'Gemma 3 4B'), ('mistral', 'Ministral 14B')):
        if k in s: return v
    raise ValueError(s)


def kendall_b(x, y):
    c = d = tx = ty = 0; n = len(x)
    for i in range(n):
        for k in range(i + 1, n):
            a = (x[i] > x[k]) - (x[i] < x[k]); b = (y[i] > y[k]) - (y[i] < y[k])
            if a == 0 and b == 0: continue
            if a == 0: tx += 1
            elif b == 0: ty += 1
            elif a == b: c += 1
            else: d += 1
    return (c - d) / math.sqrt((c + d + tx) * (c + d + ty))


low = lambda s: set(w.lower() for w in re.findall(r"[A-Za-z]+", s))
name_off = lambda r: any(w.lower() not in low(r['ref']) for w in re.findall(r"\b[A-Z][a-z]+\b", r['out'])[1:])
rows = []
for r in SEG:
    d = dict(r); d['key'] = '%s|%s|%s' % (r['sys'], r['dom'], r['sid']); d['system'] = sysname(r['sys'])
    d['route'] = 'Hindi' if r['sys'].startswith('exp1:') else 'USR'; rows.append(d)
OUT = {}
for base, new in PAIRS:
    A, B = load(base), load(new)
    if not A or not B: print('skip', base, new, '(file missing)'); continue
    R = [r for r in rows if r['key'] in A and r['key'] in B]
    for r in R: r['a'] = A[r['key']]['adequacy']; r['b'] = B[r['key']]['adequacy']
    res = {'n_outputs': len(R), 'missing': len(rows) - len(R)}
    res['tau_with_humans'] = {base: round(kendall_b([r['a'] for r in R], [r['ad'] for r in R]), 3), new: round(kendall_b([r['b'] for r in R], [r['ad'] for r in R]), 3)}
    by = {}
    for r in R:
        if r['system'] in ('Google Translate', 'IndicTrans2'): continue
        by.setdefault((r['system'], r['dom'], r['sid']), {})[r['route']] = r
    P = [(v['Hindi'], v['USR']) for v in by.values() if 'Hindi' in v and 'USR' in v]
    res['n_pairs'] = len(P)
    per = {}
    for m in ('gpt-oss-120b', 'Gemma 3 4B', 'Ministral 14B'):
        Pm = [(h, u) for h, u in P if h['system'] == m]
        per[m] = {'human': round(st.mean(u['ad'] - h['ad'] for h, u in Pm), 3), base: round(st.mean(u['a'] - h['a'] for h, u in Pm), 3), new: round(st.mean(u['b'] - h['b'] for h, u in Pm), 3)}
    res['usr_minus_hindi'] = per
    sg = lambda x: (x > 0) - (x < 0)
    for nm, cond in (('usr_better', lambda h, u: u['ad'] > h['ad']), ('hindi_better', lambda h, u: h['ad'] > u['ad'])):
        sel = [(h, u) for h, u in P if cond(h, u)]
        res['pairs_' + nm] = {'n': len(sel), base: round(100 * st.mean(sg(u['a'] - h['a']) == sg(u['ad'] - h['ad']) for h, u in sel), 1),
                              new: round(100 * st.mean(sg(u['b'] - h['b']) == sg(u['ad'] - h['ad']) for h, u in sel), 1)}
    # gap = judge difference minus human difference, per pair; with and without the note
    ga = [(u['a'] - h['a']) - (u['ad'] - h['ad']) for h, u in P]; gb = [(u['b'] - h['b']) - (u['ad'] - h['ad']) for h, u in P]
    random.seed(1)
    def ci(v):
        bs = sorted(st.mean(random.choices(v, k=len(v))) for _ in range(10000)); return [round(bs[249], 2), round(bs[9749], 2)]
    res['gap'] = {base: [round(st.mean(ga), 2)] + ci(ga), new: [round(st.mean(gb), 2)] + ci(gb),
                  'gap_' + new + '_vs_zero_p': float('%.2g' % wilcoxon(gb).pvalue) if any(gb) else 1.0,
                  'change_p': float('%.2g' % wilcoxon([b - a for a, b in zip(ga, gb)]).pvalue) if any(b - a for a, b in zip(ga, gb)) else 1.0}
    # outputs rated 5 by both annotators, by route and name spelling
    anc = {}
    for rt in ('Hindi', 'USR'):
        for off in (False, True):
            v = [r for r in R if r['ad1'] == 5 and r['ad2'] == 5 and r['route'] == rt and name_off(r) == off]
            if v: anc['%s|name_differs=%s' % (rt, off)] = {'n': len(v), base: round(st.mean(r['a'] for r in v), 2), new: round(st.mean(r['b'] for r in v), 2),
                                                            base + '_le3': round(100 * st.mean(r['a'] <= 3 for r in v), 1), new + '_le3': round(100 * st.mean(r['b'] <= 3 for r in v), 1)}
    res['rated5'] = anc
    # does the note make the judge miss real name errors? outputs the annotators rate 3 or lower
    bad = [r for r in R if r['ad'] <= 3]
    res['inadequate_outputs'] = {'n': len(bad), base + '_scored_4or5': round(100 * st.mean(r['a'] >= 4 for r in bad), 1), new + '_scored_4or5': round(100 * st.mean(r['b'] >= 4 for r in bad), 1)}
    OUT[new] = res
json.dump(OUT, open(os.path.join(HERE, 'norm_analysis.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(json.dumps(OUT, indent=1, ensure_ascii=False))
