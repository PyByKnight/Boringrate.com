#!/usr/bin/env python3
"""Append a state's parsed personal-AUTO jackets to the ledger + tracker — generic successor to the
per-state append_<st>.py / add_<st>_changes.py pairs (CO, 2026-11-18, is the template).

    python3 parse_ga_jackets.py PA_auto          # -> _serff/PA_auto/_parsed.json
    python3 append_auto_jackets.py PA            # dry run
    python3 append_auto_jackets.py PA --apply

Ledger (serff_filings.json): one row per jacket on the DOMINANT entity (by policyholders, then
WP), siblings as <tracking>-2, -3 ...; zero-book entities (0 PH and $0 WP) dropped; a 0% entity
with no policyholders is labelled rate-neutral. ADD-ONLY: an existing tracking is never touched.
Tracker (rate_changes.json): movers only — flats, rounding-zero, small books (filing_guards) and
drift_exclude rows stay out of the display feed. Per-jacket editorial notes: NOTES below.
"""
import csv, datetime, json, pathlib, sys
import filing_guards as fg

ROOT = pathlib.Path(__file__).parent
FAM = {'SFMA': 'State Farm', 'ALSE': 'Allstate', 'USAA': 'USAA', 'FARM': 'Farmers', 'FAIG': 'Farmers',
       'LBPM': 'Liberty Mutual', 'TRVD': 'Travelers', 'NWPP': 'Nationwide', 'AMFC': 'American Family',
       'PRCA': 'American Family', 'GECC': 'GEICO', 'GMMX': 'National General', 'WSUN': 'CSAA',
       'PERR': 'Safeway', 'BRWS': 'Bristol West', 'SHEL': 'Shelter', 'CLIN': 'Root', 'CFPC': 'Country Financial',
       'AOIC': 'Auto-Owners', 'PRGS': 'Progressive', 'PGAC': 'The General', 'VKNG': 'Dairyland',
       'HART': 'The Hartford', 'UTRN': 'Kemper', 'AMMA': 'Amica', 'ERAP': 'Erie', 'CNNB': 'Cincinnati',
       'PRAC': 'Plymouth Rock', 'ASRN': 'AssuranceAmerica', 'NJMI': 'NJM', 'DNGL': 'Donegal',
       'HNVR': 'Hanover', 'SELC': 'Selective', 'GRAN': 'Grange'}
SAFECO_ENT = 'American Economy'
SOURCE = {'PA': 'Pennsylvania Insurance Department (SERFF)', 'CO': 'Colorado Division of Insurance (SERFF)'}
NOTES = {  # tracking -> (note, drift_exclude[, 'drop_affected' = jacket PH count not relied on -> stored as null])
    'AMMA-135090580': ("Jacket reports 52 policyholders against $28,360,426 written premium - implausible; "
                       "the -15.0% impact and the -$4,254,064 WP change agree (-15.0% of WP), so the rate "
                       "change is recorded as filed and the policyholder count is stored as unknown.", False,
                       'drop_affected'),
}


def iso(d):
    if not d or '/' not in d:
        return None
    m, dd, y = d.split('/')
    return f"{y}-{m}-{dd}"


def main():
    st = sys.argv[1].upper()
    apply = '--apply' in sys.argv
    d = ROOT / '_serff' / f'{st}_auto'
    parsed = json.load(open(d / '_parsed.json'))
    product = {}
    if (d / 'candidates.tsv').exists():
        for r in csv.reader(open(d / 'candidates.tsv'), delimiter='\t'):
            if r and not r[0].startswith('#'):
                product[r[0]] = (r[2], r[3])
    led = json.load(open(ROOT / 'serff_filings.json', encoding='utf-8'))
    rows = led['filings']
    existing = {r['tracking'] for r in rows}
    today = datetime.date.today().isoformat()
    new, skipped = [], []
    for t, j in sorted(parsed.items()):
        if t in existing:
            continue
        cos = [c for c in j['companies'] if c['impact'] is not None and (c['affected'] or c['wp'])]
        if not cos:
            skipped.append((t, 'no usable rate rows')); continue
        cos.sort(key=lambda c: (c['affected'] or 0, c['wp'] or 0), reverse=True)
        fam = FAM[t.split('-')[0]]
        prod, ftype = product.get(t, ('PPA', None))
        for i, c in enumerate(cos):
            ent = c['entity']
            if fam == 'Liberty Mutual' and ent.startswith(SAFECO_ENT):
                ent += ' (Safeco)'
            if i == 0 and len(cos) > 1:
                ent += f' (dominant of {len(cos)} entities)'
            if not c['affected'] and c['impact'] == 0:
                ent += ' (rate-neutral: 0% impact, 0 PH - NOT a rate change)'
            row = {'state': st, 'carrier': fam, 'entity': ent,
                   'tracking': t if i == 0 else f'{t}-{i + 1}',
                   'url': ("https://serff-sfa.naic.org/serff/sfa/search/filingSummary.xhtml?filingId="
                           + t.split('-', 1)[1].lstrip('G')),
                   'product': prod, 'filing_type': ftype, 'disposition_date': iso(j.get('disposition')),
                   'effective_new': iso(j.get('eff_new')), 'effective_renewal': iso(j.get('eff_ren')),
                   'overall_pct': c['impact'], 'indicated_pct': c['indicated'], 'prior_revision_pct': None,
                   'max_pct': c['max_pct'], 'min_pct': c['min_pct'],
                   'written_premium': c['wp'], 'written_premium_change': c['wp_change'],
                   'affected': c['affected'], 'count_basis': 'policyholders',
                   'coverage_changes': None, 'premium_as_of': None, 'recorded_date': today}
            if j.get('eff_requested'):
                row['effective_is_requested'] = True
            if t in NOTES and i == 0:
                row['note'], ex, *flags = NOTES[t]
                if ex:
                    row['drift_exclude'] = True
                if 'drop_affected' in flags:
                    row['affected'] = None
            new.append(row)

    rc = json.load(open(ROOT / 'rate_changes.json', encoding='utf-8'))
    have = {(c['carrier'], c['state'], c.get('url')) for c in rc['changes']}
    movers = []
    for r in new:  # dominant entity first per jacket -> wins the (carrier, state, url) dedupe
        if not r['overall_pct'] or not r.get('effective_new') or round(r['overall_pct'], 2) == 0:
            continue
        if not fg.is_driftable(r) or fg.too_small(r):
            continue
        e = {'carrier': r['carrier'], 'state': st, 'pct': abs(round(r['overall_pct'], 2)),
             'dir': 'decrease' if r['overall_pct'] < 0 else 'increase',
             'effective': r['effective_new'], 'affected': r['affected'],
             'indicated_pct': r.get('indicated_pct'), 'max_pct': r.get('max_pct'), 'min_pct': r.get('min_pct'),
             'source': SOURCE.get(st, f'{st} Department of Insurance (SERFF)'), 'url': r['url']}
        if (e['carrier'], st, e['url']) in have:
            continue
        have.add((e['carrier'], st, e['url'])); movers.append(e)

    for r in new:
        print(f"  + {r['tracking']:19} {r['carrier']:16} {r['overall_pct']:+7.2f}%  PH={r['affected']}  "
              f"eff {r['effective_new']}  {r['entity'][:50]}")
    for t, why in skipped:
        print(f"  - skipped {t}: {why}")
    print(f"tracker movers ({len(movers)}):")
    for e in movers:
        print(f"    {e['carrier']:16} {e['dir']:8} {e['pct']:>6}%  eff {e['effective']}  PH={e['affected']}")
    print(f"{st}: {len(new)} ledger rows from {len({r['url'] for r in new})} jackets, {len(movers)} movers")
    if not apply:
        print('dry run - pass --apply'); return
    rows.extend(new)
    rc['changes'].extend(movers)
    for p, blob in (('serff_filings.json', led), ('rate_changes.json', rc)):
        esc = '\\u' in (ROOT / p).read_text(encoding='utf-8')
        json.dump(blob, open(ROOT / p, 'w', encoding='utf-8'), indent=1, ensure_ascii=esc)
    print('written')


if __name__ == '__main__':
    main()
