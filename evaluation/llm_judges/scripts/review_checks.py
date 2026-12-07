# -*- coding: utf-8 -*-
"""Checks requested by the simulated critical reviewers (read-only; no model is called). Writes review_checks.json.
R1.3  gap CIs with a bootstrap that resamples SENTENCES (clusters), since the three models share each sentence.
R1.4  typicality regression with standard errors clustered by sentence.
R3.1  comprehensibility (rated from the English alone) USR minus Hindi, Study 2.
R1.2  Holm correction over all route-gap tests reported in Table 4 (8 tests)."""
import os, json, random, sys, collections, statistics as st
import numpy as np, pandas as pd, sacrebleu
import statsmodels.formula.api as smf
from scipy.stats import wilcoxon
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(HERE, '..')
SEG = json.load(open(os.path.join(P, '..', 'lre_metrics', 'segments.json'), encoding='utf-8'))
JUD = ['gptoss', 'qwen', 'qwen_noref', 'llama']
J = {j: {json.loads(l)['key']: json.loads(l)['adequacy'] for l in open(os.path.join(P, 'judge_%s.jsonl' % j), encoding='utf-8')} for j in JUD}
LLM = ('groq_gpt-oss-120b', 'mistral_ministral-14b', 'ollama_gemma3-4b')
R = {}
rng = random.Random(7)
pvals = []
for study in ('S1', 'S2'):
    by = collections.defaultdict(dict)
    for r in SEG:
        k = '%s|%s|%s' % (r['sys'], r['dom'], r['sid'])
        if r['study'] != study or not all(k in J[j] for j in JUD): continue
        m = r['sys'].split(':', 1)[1]
        if m not in LLM: continue
        by[(r['dom'], r['sid'], m)]['Hindi' if r['sys'].startswith('exp1:') else 'USR'] = dict(r, key=k)
    pairs = [(v['USR'], v['Hindi']) for v in by.values() if len(v) == 2]
    sent = collections.defaultdict(list)
    for u, h in pairs: sent[(u['dom'], u['sid'])].append((u, h))
    S = list(sent)
    out = {'n_pairs': len(pairs), 'n_sentences': len(S)}
    for j in JUD:
        g = {s: [(u[j] if False else J[j][u['key']] - J[j][h['key']]) - ((u['ad1'] + u['ad2']) / 2 - (h['ad1'] + h['ad2']) / 2) for u, h in sent[s]] for s in S}
        allg = [x for s in S for x in g[s]]
        bs = []
        for _ in range(2000):
            smp = [x for s in (rng.choice(S) for _ in S) for x in g[s]]; bs.append(st.mean(smp))
        p = float(wilcoxon(allg).pvalue); pvals.append(('%s %s' % (study, j), p))
        out[j] = dict(gap=round(st.mean(allg), 3), cluster_ci=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
                      sentence_level_p=float(wilcoxon([st.mean(g[s]) for s in S]).pvalue))
    if study == 'S2':
        out['comprehensibility_usr_minus_hindi'] = {m: round(st.mean(u['comp'] - h['comp'] for u, h in pairs if u['sys'].endswith(m)), 3) for m in LLM}
        out['fluency_usr_minus_hindi'] = {m: round(st.mean(u['fl'] - h['fl'] for u, h in pairs if u['sys'].endswith(m)), 3) for m in LLM}
    R['route_' + study] = out
# Holm over the 8 gap tests
ps = sorted(pvals, key=lambda x: x[1]); m = len(ps)
R['holm_max_adjusted_p'] = float(max(min(1, (m - i) * p) for i, (_, p) in enumerate(ps)))
# typicality regression with sentence-clustered SE
chrf = lambda h, r: sacrebleu.sentence_chrf(h, [r], word_order=2).score
by = collections.defaultdict(dict)
for r in SEG: by[(r['study'], r['dom'], r['sid'])][r['sys']] = r
D = []
for k, d in by.items():
    hl = {m: d['exp1:' + m]['out'] for m in LLM if 'exp1:' + m in d}
    for s, r in d.items():
        own = s.split(':', 1)[1]; others = [o for mm, o in hl.items() if mm != own]
        if len(others) < 2: continue
        key = '%s|%s|%s' % (r['sys'], r['dom'], r['sid'])
        row = dict(sent='%s|%s' % (r['dom'], r['sid']), sys=s, typ=st.mean(chrf(r['out'], o) for o in others), human=r['ad'], to_ref=chrf(r['out'], r['ref']))
        for j in JUD:
            if key in J[j]: row['gap_' + j] = J[j][key] - r['ad']
        D.append(row)
df = pd.DataFrame(D)
R['typ_cluster'] = {}
for j in JUD:
    sub = df.dropna(subset=['gap_' + j]).reset_index(drop=True)
    for ctrl in ('', ' + to_ref'):
        mres = smf.ols('gap_%s ~ typ + C(sys) + human%s' % (j, ctrl), data=sub).fit(cov_type='cluster', cov_kwds={'groups': pd.factorize(sub['sent'])[0]})
        R['typ_cluster'][j + ctrl.replace(' + ', '_ctrl_')] = dict(coef10=round(10 * mres.params['typ'], 3), ci=[round(10 * mres.conf_int().loc['typ', 0], 3), round(10 * mres.conf_int().loc['typ', 1], 3)], p=float('%.2g' % mres.pvalues['typ']))
json.dump(R, open(os.path.join(HERE, 'review_checks.json'), 'w', encoding='utf-8'), indent=1)
print(json.dumps(R, indent=1))
