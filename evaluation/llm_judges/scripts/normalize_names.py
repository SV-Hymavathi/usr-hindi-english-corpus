# -*- coding: utf-8 -*-
"""ACL 2027 version of P3: name-normalisation condition. For every Study 2 output, each capitalised word that the reference does not
contain is replaced by the most similar capitalised word of the reference (character similarity >= 0.75, difflib; lower values also "correct" genuinely different names such as Chittagong for Chittari), i.e. the name is
respelled as in the reference; everything else is unchanged. Output: names_normalized.json {key: normalised output} and a report of
the replacements (names_normalized_report.tsv) for checking. No model is called."""
import os, re, json, difflib, sys, collections
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
S = [r for r in json.load(open(os.path.join(HERE, '..', 'lre_metrics', 'segments.json'), encoding='utf-8')) if r['study'] == 'S2']
CAP = re.compile(r"\b[A-Z][a-zA-Z'’-]+\b")
STOP = {'The', 'A', 'An', 'This', 'These', 'That', 'Those', 'It', 'In', 'On', 'At', 'Of', 'For', 'And', 'But', 'Or', 'If', 'When', 'There', 'Here', 'He', 'She',
        'They', 'We', 'You', 'I', 'His', 'Her', 'Its', 'Their', 'Our', 'Your', 'As', 'By', 'From', 'With', 'To', 'After', 'Before', 'Also', 'So', 'Then', 'Thus', 'However'}
out, rep, n_changed = {}, [], 0
for r in S:
    key = '%s|%s|%s' % (r['sys'], r['dom'], r['sid'])
    refcaps = [w for w in CAP.findall(r['ref']) if w not in STOP]
    reflow = {w.lower() for w in re.findall(r"[A-Za-z'’-]+", r['ref'])}
    new = r['out']; changes = []
    for w in sorted(set(CAP.findall(r['out'])), key=len, reverse=True):
        if w in STOP or w.lower() in reflow or not refcaps: continue
        best = max(refcaps, key=lambda c: difflib.SequenceMatcher(None, w.lower(), c.lower()).ratio())
        sim = difflib.SequenceMatcher(None, w.lower(), best.lower()).ratio()
        if w.lower() in best.lower() and len(best) > len(w) + 2: continue     # part of a longer reference name (Shodhan / Nadishodhan)
        if sim >= 0.75:
            new = re.sub(r'\b%s\b' % re.escape(w), best, new); changes.append('%s->%s (%.2f)' % (w, best, sim))
    out[key] = new; n_changed += new != r['out']
    if changes: rep.append((key, r['out'], new, '; '.join(changes)))
json.dump(out, open(os.path.join(HERE, 'names_normalized.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
with open(os.path.join(HERE, 'names_normalized_report.tsv'), 'w', encoding='utf-8') as f:
    f.write('key\toriginal\tnormalised\tchanges\n')
    for x in rep: f.write('\t'.join(x) + '\n')
by = collections.Counter(k.split('|')[0].split(':')[0] for k, *_ in rep)
print('outputs', len(S), 'changed', n_changed, 'by route', dict(by))
for x in rep[:12]: print(' ', x[3], '|', x[1][:90])
