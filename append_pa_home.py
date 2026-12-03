#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Merge the PA homeowners SERFF refresh (_serff/PA/_parsed.json, pulled 2026-12-03) into
serff_home_filings.json. Run `python3 parse_ga_jackets.py PA` first; roll-up logic is in
append_home_jackets.py. Search: 04.0 Homeowners, disposition 2025-07-01..2026-12-03 (349 filings);
25 roster rate filings listed, 20 downloadable + 1 forms filing grabbed by mistake.
"""
import append_home_jackets

META = {
    "ALSE-134961136": ("Allstate", "Homeowners (Allstate North American)"),
    "ALSE-135132253": ("Allstate", "Homeowners (Allstate North American)"),
    "GMMX-135154401": ("Encompass", "Custom360 Homeowners (Encompass Insurance Co)"),
    "ERPP-134865796": ("Erie", "ErieSecure Home (Erie Insurance Company)"),
    "ERPP-135028108": ("Erie", "ErieSecure Home (Erie Insurance Exchange)"),
    "LBPM-134911811": ("Liberty Mutual", "Homeowners (Liberty Mutual Ins Co / Peerless Indemnity)"),
    "LBPM-135088204": ("Liberty Mutual", "Homeowners (Liberty Mutual Ins Co / Peerless Indemnity)"),
    "LBPM-134975378": ("Safeco", "Homeowners (American Economy)"),
    "LBPM-135087845": ("Safeco", "Homeowners (American Economy)"),
    "FAIG-135174146": ("Farmers", "Homeowners (Economy Fire & Casualty)"),
    "FARM-134908377": ("Farmers", "FLEX Home (Farmers Insurance Exchange)"),
    "HMSS-134940943": ("Homesite", "Homeowners (Homesite Ins Co of the Midwest)"),
    "HNVR-135095331": ("The Hanover", "PL Homeowners 26"),
    "NJMI-134929745": ("NJM Insurance", "NJM Homeowners PA"),
    "PRAC-134824675": ("Palisades", "Fortified Roof & ALE (Palisades P&C / High Point Preferred)"),
    "WSFG-G134887559": ("Westfield Insurance", "PL Home, Boat, Inland Marine (Westfield Insurance Co)"),
}

SKIP = {
    "AOIC-134917446": "Auto-Owners plan of withdrawal/transition: 0.000% overall on 23,879 PH (jacket omits the WP cell).",
    "ALSE-135026909": "Allstate North American HO/LPP rate/rule: no company rate data (0 PH, $0 WP).",
    "GRNX-134976516": "Grinnell rate/rule: no rate impact reported (0 PH, $0 WP).",
    "SELC-134781451": "Selective GLM update: no rate impact reported (0 PH, $0 WP).",
    "WSFG-G134882776": "Westfield forms filing (downloaded by mistake): no rate data.",
}

NOTES = {
    "GMMX-135154401": "Rate-neutral (0.0%); jacket reports 13 policyholders against $37,973,398 WP - count implausible.",
    "ERPP-135028108": "Renewal-only effective date (12/01/2026).",
    "WSFG-G134887559": "Renewal-only effective date (09/03/2026).",
    "PRAC-134824675": "Fortified-roof credit and additional-living-expense revision; 0.0% overall.",
}

if __name__ == "__main__":
    append_home_jackets.merge(
        "PA", META, skip=SKIP, notes=NOTES,
        source_note="PA Insurance Department SERFF Filing Access jacket; Company Rate Information block.",
        pull={"window": "2025-07-01..2026-12-03", "date_pulled": "2026-12-03", "scanned": 349,
              "note": ("Refresh of the July 2026 PA home pull. Not downloadable on PA public access: "
                       "Liberty Mutual LBPM-135148968, Amica AMMA-134913249, Hartford HART-134890350, "
                       "Auto-Owners AOIC-135049712, Nationwide NWPP-G134902196, Westfield WSFG-G135165806.")})
