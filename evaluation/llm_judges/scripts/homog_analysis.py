# -*- coding: utf-8 -*-
"""ACL 2027 theme analysis (homogenization): (1) how similar the outputs of the three LLMs are to each other and to the human reference,
when translating the Hindi and when writing from the USR; (2) 'typicality' of each output = its mean chrF++ to the outputs of the OTHER
LLMs translating the same Hindi sentence (how much it resembles typical LLM translation); (3) do the judges reward typicality beyond
what the annotators see? Regression of the judge-minus-annotator gap on typicality, with system fixed effects and a paired bootstrap.
Output: homog_results.json. No model is called."""
import os, json, random, statistics as st, sys, collections, math
import sacrebleu, numpy as np, pandas as pd
import statsmodels.formula.api as smf
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(HERE, '..', 'lre_metrics', 'segments.json'), encoding='utf-8'))
chrf = lambda h, r: sacrebleu.sentence_chrf(h, [r], word_order=2).score
LLM = ('groq_gpt-oss-120b', 'mistral_ministral-14b', 'ollama_gemma3-4b')
by = collections.defaultdict(dict)
for r in S: by[(r['study'], r['dom'], r['sid'])][r['sys']] = r
R = {}
# (1) inter-LLM similarity and similarity to the reference, per route
for study in ('S1', 'S2'):
    usr_pref = 'exp3:' if study == 'S1' else 'final:'
    rows = collections.defaultdict(list)
    for k, d in by.items():
        if k[0] != study: continue
        for route, pref in (('Hindi', 'exp1:'), ('USR', usr_pref)):
            outs = [d[pref + m]['out'] for m in LLM if pref + m in d]
            if len(outs) < 3: continue
            ref = next(iter(d.values()))['ref']
            pair = st.mean(chrf(a, b) for i, a in enumerate(outs) for j, b in enumerate(outs) if i != j)
            rows[route + '_inter_llm'].append(pair); rows[route + '_to_ref'].append(st.mean(chrf(o, ref) for o in outs))
            rows[route + '_distinct_types'].append(len(set(w.lower() for o in outs for w in o.split())) / max(1, sum(len(o.split()) for o in outs)))
    R['similarity_' + study] = {k: round(st.mean(v), 2) for k, v in rows.items()}
    R['similarity_' + study]['n_sentences'] = len(rows['Hindi_inter_llm'])
# (2)-(3) typicality and judge gap
judges = {}
for j in ('gptoss', 'qwen', 'qwen_noref', 'llama'):
    f = os.path.join(HERE, 'judge_%s.jsonl' % j)
    if os.path.exists(f): judges[j] = {json.loads(l)['key']: json.loads(l)['adequacy'] for l in open(f, encoding='utf-8')}
D = []
for k, d in by.items():
    hindi_llm = {m: d['exp1:' + m]['out'] for m in LLM if 'exp1:' + m in d}
    for s, r in d.items():
        own = s.split(':', 1)[1]
        others = [o for m, o in hindi_llm.items() if m != own]
        if len(others) < 2: continue
        typ = st.mean(chrf(r['out'], o) for o in others)
        key = '%s|%s|%s' % (r['sys'], r['dom'], r['sid'])
        row = dict(study=k[0], sys=s, route='USR' if not s.startswith('exp1:') else 'Hindi', typ=typ, human=r['ad'], to_ref=chrf(r['out'], r['ref']))
        for j, J in judges.items():
            if key in J: row['gap_' + j] = J[key] - r['ad']
        D.append(row)
df = pd.DataFrame(D)
R['typicality_by_route'] = df.groupby(['study', 'route']).typ.mean().round(2).to_dict().__repr__()
R['regression'] = {}
for j in judges:
    sub = df.dropna(subset=['gap_' + j])
    for ctrl in ('', ' + to_ref'):
        m = smf.ols('gap_%s ~ typ + C(sys) + human%s' % (j, ctrl), data=sub).fit(cov_type='HC3')
        R['regression']['%s%s' % (j, ctrl.replace(' + ', '_ctrl_'))] = dict(coef_per_10_chrf=round(10 * m.params['typ'], 3), ci=[round(10 * m.conf_int().loc['typ', 0], 3), round(10 * m.conf_int().loc['typ', 1], 3)],
                                                                         p=float('%.2g' % m.pvalues['typ']), n=int(m.nobs))
json.dump(R, open(os.path.join(HERE, 'homog_results.json'), 'w', encoding='utf-8'), indent=1)
print(json.dumps(R, indent=1))
