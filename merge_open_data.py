#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Merge the TX + CA open-data feed candidates into the ledgers — the reusable successor to the
one-off append_tx_ca_2026_10.py. Run by refresh_open_data.sh; idempotent (keyed by tracking #).

Inputs: tx_filings_new.json + ca_filings_new.json (fetch_tx_filings.py / fetch_ca_filings.py
--write). The feeds already drop withdrawn/rejected filings, commercial, RV/specialty and
renters/condo programs, and unmapped (non-roster) companies.

  MERGED   every remaining candidate -> serff_filings.json (auto) / serff_home_filings.json (home),
           recorded_date = today; auto rows also -> rate_changes.json (the auto tracker's source).
  HELD     a candidate the feed flags `possible_duplicate_of` (same state/carrier/line/pct/date as a
           ledger row under a sibling tracking #): printed, never merged. Confirm by hand, then add
           it to open_data_rejects.json (or merge it by hand if it is genuinely separate).
  REJECTED anything in open_data_rejects.json {tracking: reason} — the permanent memory of
           filings a human has ruled out, so they are not re-proposed every month.

Drift: CA rows carry no effective date (never drift). TX drift is record-only by owner decision
(2026-10-13). So merging here changes the ledger, trackers and findings — never a tool price.

    python3 merge_open_data.py            # dry run
    python3 merge_open_data.py --apply
"""
import argparse, json, datetime, pathlib, sys

ROOT = pathlib.Path(__file__).parent
TODAY = datetime.date.today().isoformat()
AUTO, HOME, CHANGES = ROOT / "serff_filings.json", ROOT / "serff_home_filings.json", ROOT / "rate_changes.json"
REJECTS = ROOT / "open_data_rejects.json"
FEEDS = {"TX": ROOT / "tx_filings_new.json", "CA": ROOT / "ca_filings_new.json"}
SOURCE = {
    "TX": ("TX TDI rate filing {t} (data.texas.gov)", "https://data.texas.gov/d/iubg-btfs"),
    "CA": ("CA Dept. of Insurance approved filing {t} (CDI approvals list)",
           "https://www.insurance.ca.gov/0250-insurers/0800-rate-filings/0100-rate-filing-lists/"
           "rate-filing-approvals/"),
}


def load(p):
    return json.load(open(p, encoding="utf-8"))


def dump(p, blob):
    # The three ledgers do not share an escaping convention (see append_tx_ca_2026_10.py):
    # match whatever each file already does, or a small merge becomes a huge cosmetic diff.
    escaped = "\\u" in p.read_text(encoding="utf-8")
    json.dump(blob, open(p, "w", encoding="utf-8"), indent=1, ensure_ascii=escaped)


def tracker_entry(r):
    pct = r["overall_pct"]
    eff = r.get("effective_new") or (f"approved {r['disposition_date'][:7]}" if r.get("disposition_date") else "")
    src, url = SOURCE[r["state"]]
    bits = [f"{r.get('entity') or r['carrier']}", f"{'+' if pct > 0 else ''}{pct:g}%"]
    if r.get("effective_new"):
        bits.append(f"effective {r['effective_new']}")
    if r.get("indicated_pct") is not None and r["indicated_pct"] != pct:
        bits.append(f"requested {'+' if r['indicated_pct'] > 0 else ''}{r['indicated_pct']:g}%")
    return {"carrier": r["carrier"], "state": r["state"], "pct": abs(pct),
            "dir": "increase" if pct > 0 else "decrease", "effective": eff,
            "source": src.format(t=r["tracking"]), "url": url,
            "note": ", ".join(bits) + f" ({r.get('product') or 'program n/a'})."}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    rejects = load(REJECTS) if REJECTS.exists() else {}
    cands = []
    for st, p in FEEDS.items():
        if not p.exists():
            sys.exit(f"{p.name} missing — run the fetch scripts with --write first")
        cands += load(p)["filings"]

    auto, home, changes = load(AUTO), load(HOME), load(CHANGES)
    have = {r["tracking"] for r in auto["filings"]} | {r["tracking"] for r in home["filings"]}
    have_src = {c.get("source", "") for c in changes["changes"]}
    merged, held, rejected = [], [], []
    for c in cands:
        t = c["tracking"]
        if t in rejects:
            rejected.append((t, rejects[t])); continue
        if c.get("possible_duplicate_of"):
            held.append((t, c["possible_duplicate_of"], c)); continue
        if t in have:
            continue
        row = {k: v for k, v in c.items() if k not in ("subtype", "possible_duplicate_of")}
        row["recorded_date"] = TODAY
        if c["line"] == "auto":
            row = {k: v for k, v in row.items() if k not in ("line", "status")}  # auto ledger has neither
            auto["filings"].append(row)
            if not c.get("drift_exclude") and c.get("overall_pct"):
                e = tracker_entry(c)
                if e["source"] not in have_src:
                    changes["changes"].append(e)
        else:
            home["filings"].append(row)
        merged.append(c)

    for c in merged:
        print(f"  + {c['state']} {c['line']:4} {c['carrier']:18} {c['overall_pct']:+6.1f}%  {c['tracking']}  "
              f"{c.get('product') or ''}")
    for t, d, c in held:
        print(f"  ? HELD {t} ({c['carrier']} {c['state']} {c['line']} {c['overall_pct']:+.1f}%) "
              f"looks like ledger row {d} — confirm, then add to {REJECTS.name}")
    for t, why in rejected:
        print(f"  - rejected {t}: {why}")
    print(f"merge: {len(merged)} new, {len(held)} held, {len(rejected)} on reject list")
    if not args.apply or not merged:
        print("dry run — pass --apply to write" if not args.apply else "nothing to write")
        return
    pull = {"state": "TX+CA", "date_pulled": TODAY, "method": "open data (TDI Socrata + CDI YTD xlsx)",
            "scanned": len(cands), "kept": len(merged), "note": "merge_open_data.py"}
    for blob in (auto, home):
        blob.setdefault("_meta", {}).setdefault("pulls", []).append(dict(pull))
        blob["_meta"]["last_updated"] = TODAY
    for p, blob in ((AUTO, auto), (HOME, home), (CHANGES, changes)):
        dump(p, blob)
    print("wrote ledgers")


if __name__ == "__main__":
    main()
