# -*- coding: utf-8 -*-
"""AGH Computer Science version of P3: extra statistics (no model is called). Writes agh_stats.json.
- every judge incl. Llama 3.1 8B (local): Kendall tau_b with the annotators' mean (bootstrap CI), QWK with each annotator
- Study 2 route: USR minus Hindi per model (annotators, each annotator separately, each judge), Wilcoxon on the annotators' own
  difference (is the human preference itself significant?), pair agreement, gap judge-minus-annotators (bootstrap CI, Wilcoxon)
- fluency USR minus Hindi (annotators) to show the USR output is not judged disfluent by people
- name-normalised condition summary (from norm_analysis.json)"""
import os, json, random, sys, collections, statistics as st
import numpy as np
from scipy.stats import kendalltau, wilcoxon
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(HERE, '..')
SEG = json.load(open(os.path.join(P, '..', 'lre_metrics', 'segments.json'), encoding='utf-8'))
JUD = ['gptoss', 'qwen', 'qwen_noref', 'llama']
J = {j: {json.loads(l)['key']: json.loads(l) for l in open(os.path.join(P, 'judge_%s.jsonl' % j), encoding='utf-8')} for j in JUD}
def sysname(s):
    for k, v in (('google', 'Google Translate'), ('indictrans', 'IndicTrans2'), ('gpt-oss', 'gpt-oss-120b'), ('ollama', 'Gemma 3 4B'), ('gemma', 'Gemma 3 4B'), ('mistral', 'Ministral 14B')):
        if k in s: return v
rows = []
for r in SEG:
    k = '%s|%s|%s' % (r['sys'], r['dom'], r['sid'])
    if not all(k in J[j] for j in JUD): continue
    d = dict(r, key=k, system=sysname(r['sys']), route='Hindi' if r['sys'].startswith('exp1:') else 'USR')
    for j in JUD: d[j] = J[j][k]['adequacy']
    rows.append(d)
R = {'n_rows': len(rows)}
rng = random.Random(1)
def qwk(a, b, k=5):
    a = np.array(a) - 1; b = np.array(b) - 1
    O = np.zeros((k, k))
    for x, y in zip(a, b): O[x, y] += 1
    W = np.array([[(i - j) ** 2 for j in range(k)] for i in range(k)]) / (k - 1) ** 2
    E = np.outer(O.sum(1), O.sum(0)) / O.sum()
    return 1 - (W * O).sum() / (W * E).sum()
hm = [(r['ad1'] + r['ad2']) / 2 for r in rows]
R['agreement'] = {}
for j in JUD:
    x = [r[j] for r in rows]; t = kendalltau(x, hm, variant='b')[0]
    bs = []
    idx = list(range(len(rows)))
    for _ in range(1000):
        s = [rng.choice(idx) for _ in idx]; bs.append(kendalltau([x[i] for i in s], [hm[i] for i in s], variant='b')[0])
    R['agreement'][j] = dict(tau=round(t, 3), ci=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
                             qwk1=round(qwk(x, [r['ad1'] for r in rows]), 3), qwk2=round(qwk(x, [r['ad2'] for r in rows]), 3))
R['agreement']['annotators'] = dict(tau=round(kendalltau([r['ad1'] for r in rows], [r['ad2'] for r in rows], variant='b')[0], 3),
                                    qwk=round(qwk([r['ad1'] for r in rows], [r['ad2'] for r in rows]), 3))
# route analysis, both studies
for study in ('S1', 'S2'):
    by = collections.defaultdict(dict)
    for r in rows:
        if r['study'] == study and r['system'] in ('gpt-oss-120b', 'Gemma 3 4B', 'Ministral 14B'): by[(r['dom'], r['sid'], r['system'])][r['route']] = r
    pairs = [(v['USR'], v['Hindi']) for v in by.values() if len(v) == 2]
    out = {'n_pairs': len(pairs), 'per_model': {}}
    for m in ('gpt-oss-120b', 'Gemma 3 4B', 'Ministral 14B'):
        pp = [(u, h) for u, h in pairs if u['system'] == m]
        dh = [(u['ad1'] + u['ad2']) / 2 - (h['ad1'] + h['ad2']) / 2 for u, h in pp]
        e = dict(n=len(pp), human=round(st.mean(dh), 3), ann1=round(st.mean(u['ad1'] - h['ad1'] for u, h in pp), 3), ann2=round(st.mean(u['ad2'] - h['ad2'] for u, h in pp), 3),
                 human_p=float(wilcoxon(dh).pvalue) if any(dh) else 1.0,
                 fluency=round(st.mean((u['fl1'] + u['fl2']) / 2 - (h['fl1'] + h['fl2']) / 2 for u, h in pp), 3))
        for j in JUD: e[j] = round(st.mean(u[j] - h[j] for u, h in pp), 3)
        out['per_model'][m] = e
    dh_all = [(u['ad1'] + u['ad2']) / 2 - (h['ad1'] + h['ad2']) / 2 for u, h in pairs]
    out['human_all'] = round(st.mean(dh_all), 3); out['human_all_p'] = float(wilcoxon(dh_all).pvalue)
    ub = [(u, h) for u, h in pairs if u['ad1'] + u['ad2'] > h['ad1'] + h['ad2']]
    hb = [(u, h) for u, h in pairs if u['ad1'] + u['ad2'] < h['ad1'] + h['ad2']]
    out['n_usr_better'] = len(ub); out['n_hindi_better'] = len(hb)
    for j in JUD:
        gap = [(u[j] - h[j]) - ((u['ad1'] + u['ad2']) / 2 - (h['ad1'] + h['ad2']) / 2) for u, h in pairs]
        bs = [st.mean(rng.choice(gap) for _ in gap) for _ in range(2000)]
        out[j] = dict(agree_usr_better=round(100 * sum(u[j] > h[j] for u, h in ub) / len(ub), 1),
                      agree_hindi_better=round(100 * sum(u[j] < h[j] for u, h in hb) / len(hb), 1),
                      gap=round(st.mean(gap), 3), gap_ci=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
                      gap_p=float(wilcoxon(gap).pvalue))
    R['route_' + study] = out
# system level, Study 2, Kendall tau over 8 configurations
cfg = collections.defaultdict(list)
for r in rows:
    if r['study'] == 'S2': cfg[(r['system'], r['route'])].append(r)
keys = sorted(cfg)
hum = [st.mean((r['ad1'] + r['ad2']) / 2 for r in cfg[k]) for k in keys]
R['system_S2'] = {j: round(kendalltau([st.mean(r[j] for r in cfg[k]) for k in keys], hum)[0], 3) for j in JUD}
R['system_S2_means'] = {'%s|%s' % k: dict(human=round(h, 2), **{j: round(st.mean(r[j] for r in cfg[k]), 2) for j in JUD}) for k, h in zip(keys, hum)}
R['norm'] = json.load(open(os.path.join(P, 'norm_analysis.json'), encoding='utf-8'))
R['homog'] = json.load(open(os.path.join(P, 'homog_results.json'), encoding='utf-8'))
json.dump(R, open(os.path.join(HERE, 'agh_stats.json'), 'w', encoding='utf-8'), indent=1)
print(json.dumps({k: R[k] for k in ('n_rows', 'agreement', 'system_S2')}, indent=1))
for s in ('S1', 'S2'):
    o = R['route_' + s]; print(s, o['n_pairs'], 'human_all', o['human_all'], 'p=%.2g' % o['human_all_p'], o['n_usr_better'], o['n_hindi_better'])
    for m, e in o['per_model'].items(): print('  ', m, e)
    for j in JUD: print('  ', j, o[j])
