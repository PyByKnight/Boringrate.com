#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dated, quotable findings for AI search (2026-12-03). Idempotent; runs in rebuild.sh after
the generators.

1. Rate trackers (article/rate-changes/*, home/rate-changes/*):
   - kicker "Updated November 2026" -> "Updated November 18, 2026", where the date is the
     newest `recorded_date` in the ledger for that state + product (the day we last added a
     filing), NOT the day the rebuild ran - so the date only moves when the data does.
   - a marked Article JSON-LD block carrying that dateModified (search engines read this).
2. /rate-filings/ ledger:
   - kicker + Dataset dateModified pinned to the newest recorded_date (same rule).
   - a "Latest rate filings" block above the filters: dated, sourced one-sentence findings
     plus one line per state linking to its trackers.

Pages without ledger rows for their state/product are left alone.

    python3 patch_freshness.py            # dry run
    python3 patch_freshness.py --apply
"""
import html as H, json, pathlib, re, sys
from datetime import date

ROOT = pathlib.Path(__file__).parent
sys.path.insert(0, str(ROOT))
from gen_rate_filings_rollup import STATE, anchor, fdate  # noqa: E402

FRESH_RX = re.compile(r"<!-- br-fresh -->.*?<!-- /br-fresh -->\n?", re.S)
FIND_RX = re.compile(r"<!-- br-findings -->.*?<!-- /br-findings -->\n?", re.S)
KICKER_RX = re.compile(r'(<div class="article-kicker">.*?Updated )[A-Z][a-z]+(?: \d{1,2},)? \d{4}(</div>)')
BIG = 10000  # "largest move" findings only count filings touching at least this many policyholders


def rows():
    out = []
    for f, prod in (("serff_filings.json", "Auto"), ("serff_home_filings.json", "Home")):
        for r in json.load(open(ROOT / f))["filings"]:
            if r.get("overall_pct") is None:
                continue
            eff = r.get("effective_new") or r.get("effective_renewal") or r.get("disposition_date") or ""
            aff = r.get("affected")
            out.append({"state": r["state"], "product": prod, "carrier": r["carrier"],
                        "tracking": r.get("tracking") or "", "pct": float(r["overall_pct"]), "eff": eff,
                        "rec": r.get("recorded_date") or "",
                        "aff": aff if isinstance(aff, (int, float)) else None})
    return out


def long_date(iso):
    """2026-11-18 -> November 18, 2026 (kicker style; fdate() abbreviates months)."""
    return date.fromisoformat(iso).strftime("%B %-d, %Y")


def moved(r):
    """Findings skip filings with no real rate move (form/rule filings at +/-0.0%)."""
    return abs(r["pct"]) >= 0.05


def pct(v):
    return ("+" if v > 0 else "−" if v < 0 else "±") + f"{abs(v):.1f}%"


def fact(r, with_state=True):
    where = f"{STATE[r['state']][0]} {r['product'].lower()}" if with_state else r["product"].lower()
    src = f" (SERFF #{H.escape(r['tracking'])})" if r["tracking"] else ""
    eff = f", effective {fdate(r['eff'])}" if r["eff"] else ""
    aff = f", {int(r['aff']):,} policyholders" if r["aff"] else ""
    return (f'<a href="#{anchor(r)}"><strong>{H.escape(r["carrier"])}</strong></a> '
            f'{where} {pct(r["pct"])}{eff}{aff}{src}')


def fresh_block(url, headline, d):
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": headline,
          "dateModified": d, "mainEntityOfPage": url,
          "author": {"@type": "Organization", "name": "BoringRate"},
          "publisher": {"@type": "Organization", "name": "BoringRate", "url": "https://boringrate.com/"}}
    return ('<!-- br-fresh --><script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False)
            + "</script><!-- /br-fresh -->\n")


def set_kicker(s, d):
    return KICKER_RX.sub(lambda m: m.group(1) + long_date(d) + m.group(2), s, count=1)


def tracker_pages(data):
    by = {}
    for r in data:
        for key in ((r["state"], r["product"]), (None, r["product"])):
            by[key] = max(by.get(key, ""), r["rec"])
    slug2code = {v[1]: k for k, v in STATE.items()}
    for d, prod in (("article/rate-changes", "Auto"), ("home/rate-changes", "Home")):
        for p in sorted((ROOT / d).glob("*.html")):
            code = None if p.stem == "index" else slug2code.get(p.stem)
            if p.stem != "index" and not code:
                continue
            rec = by.get((code, prod))
            if not rec:
                continue
            url = f"https://boringrate.com/{d}/" + ("" if p.stem == "index" else p.name)
            yield p, url, rec


def ledger_block(data):
    newest = max(r["rec"] for r in data)
    n_inc = sum(r["pct"] > 0 for r in data)
    n_dec = sum(r["pct"] < 0 for r in data)
    states = sorted({r["state"] for r in data}, key=lambda c: STATE[c][0])
    added, seen = [], set()
    for r in sorted(filter(moved, data), key=lambda r: (r["rec"], r["aff"] or 0), reverse=True):
        if (r["carrier"], r["state"]) not in seen:   # one line per carrier (sub-filings share a tracking #)
            seen.add((r["carrier"], r["state"])); added.append(r)
        if len(added) == 3:
            break
    big = [r for r in data if r["aff"] and r["aff"] >= BIG]
    up = max((r for r in big if r["pct"] > 0), key=lambda r: r["pct"], default=None)
    down = min((r for r in big if r["pct"] < 0), key=lambda r: r["pct"], default=None)
    widest = max(big, key=lambda r: r["aff"], default=None)
    li = [f"<li>Most recently added ({long_date(added[0]['rec'])}): " + "; ".join(fact(r) for r in added) + ".</li>"] if added else []
    if up:
        li.append(f"<li>Largest increase reaching {BIG:,}+ policyholders: {fact(up)}.</li>")
    if down:
        li.append(f"<li>Largest cut reaching {BIG:,}+ policyholders: {fact(down)}.</li>")
    if widest:
        li.append(f"<li>Change reaching the most policyholders: {fact(widest)}.</li>")
    per = []
    for c in states:
        name, slug, _ = STATE[c]
        parts, links = [], []
        for prod, d in (("Auto", "article/rate-changes"), ("Home", "home/rate-changes")):
            rs = [r for r in data if r["state"] == c and r["product"] == prod]
            if not rs:
                continue
            up_n, dn_n = sum(r["pct"] > 0 for r in rs), sum(r["pct"] < 0 for r in rs)
            parts.append(f"{prod.lower()} {up_n} up, {dn_n} down")
            if (ROOT / d / f"{slug}.html").exists():
                links.append(f'<a href="/{d}/{slug}.html">{prod.lower()} tracker</a>')
        last = max((r for r in data if r["state"] == c and moved(r)), key=lambda r: (r["eff"], r["rec"]), default=None)
        latest = f" Latest effective: {fact(last, with_state=False)}." if last else ""
        tail = f" ({' · '.join(links)})" if links else ""
        per.append(f"<li><strong>{name}</strong>: {'; '.join(parts)}.{latest}{tail}</li>")
    blk = (
        '<!-- br-findings --><section class="rf-findings">\n'
        '<h2>Latest rate filings</h2>\n'
        f'<p>As of {long_date(newest)}, this ledger holds {len(data)} approved filings across {len(states)} '
        f'states: {n_inc} increases and {n_dec} cuts.</p>\n'
        f'<ul>{"".join(li)}</ul>\n'
        '<h2>Rate filings by state</h2>\n'
        f'<ul>{"".join(per)}</ul>\n'
        '</section><!-- /br-findings -->\n')
    return blk, newest


def main():
    apply = "--apply" in sys.argv
    data = rows()
    changed = []
    for p, url, rec in tracker_pages(data):
        s0 = p.read_text(encoding="utf-8")
        h1 = re.search(r'<h1 class="article-title">(.*?)</h1>', s0, re.S)
        headline = H.unescape(re.sub(r"<[^>]+>", "", h1.group(1))).strip() if h1 else p.stem
        s = FRESH_RX.sub("", s0)
        s = set_kicker(s, rec)
        i = s.index("</head>")
        s = s[:i] + fresh_block(url, headline, rec) + s[i:]
        if s != s0:
            changed.append(p.relative_to(ROOT).as_posix())
            if apply:
                p.write_text(s, encoding="utf-8")
    led = ROOT / "rate-filings" / "index.html"
    s0 = led.read_text(encoding="utf-8")
    blk, newest = ledger_block(data)
    s = FIND_RX.sub("", s0)
    z = s.find('<div class="rf-controls">')
    if z < 0:
        sys.exit("patch_freshness: .rf-controls not found on /rate-filings/ - refusing to place findings")
    z = s.rfind("\n", 0, z) + 1
    s = s[:z] + blk + s[z:]
    s = set_kicker(s, newest)
    s = re.sub(r'("dateModified":")\d{4}-\d{2}-\d{2}(")', rf"\g<1>{newest}\g<2>", s, count=1)
    if s != s0:
        changed.append("rate-filings/index.html")
        if apply:
            led.write_text(s, encoding="utf-8")
    print(f"freshness: {len(changed)} pages {'updated' if apply else 'to update (dry run)'}")


if __name__ == "__main__":
    main()
