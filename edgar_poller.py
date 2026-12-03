#!/usr/bin/env python3
import json, os, time, urllib.request
import xml.etree.ElementTree as ET

EDGAR_8K_FEED = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&CIK=&type=8-K&company=&dateb=&owner=include&start=0&count=100&output=atom"
FIXTURE_PATH = "fixtures/market_signals.json"
HEADERS = {"User-Agent": "ChronoScouts-Telemetry admin@chronoscouts.io"}

DISTRESS_SIGNALS = {
    "1.03": ("Item 1.03: bankruptcy / receivership", 0.98, "CRITICAL"),
    "2.04": ("Item 2.04: debt acceleration / covenant default", 0.94, "CRITICAL"),
    "4.02": ("Item 4.02: non-reliance / financial restatement", 0.92, "CRITICAL"),
    "3.01": ("Item 3.01: exchange delisting notice", 0.89, "CRITICAL"),
    "2.06": ("Item 2.06: material asset impairment", 0.82, "WARNING"),
    "1.02": ("Item 1.02: termination of material agreement", 0.78, "WARNING"),
    "5.02": ("Item 5.02: executive / director departure", 0.75, "WARNING"),
    "covenant": ("covenant breach", 0.90, "CRITICAL"),
    "default": ("default notice", 0.94, "CRITICAL"),
    "bankruptcy": ("chapter 11 / restructuring", 0.98, "CRITICAL"),
    "liquidity": ("liquidity strain", 0.85, "CRITICAL"),
    "impairment": ("asset impairment", 0.76, "WARNING"),
    "probe": ("regulatory inquiry", 0.72, "WARNING"),
    "restatement": ("financial restatement", 0.88, "CRITICAL"),
}

def poll_live_edgar():
    os.makedirs("fixtures", exist_ok=True)
    req = urllib.request.Request(EDGAR_8K_FEED, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_data = resp.read()
    except Exception as e:
        print(f"[!] SEC EDGAR fetch failed: {e}")
        return

    root = ET.fromstring(xml_data)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    live_signals = []

    for entry in root.findall("atom:entry", ns):
        title = entry.find("atom:title", ns).text or ""
        summary_el = entry.find("atom:summary", ns)
        summary_text = (summary_el.text if summary_el is not None else "").lower()
        updated = entry.find("atom:updated", ns).text or time.strftime("%Y-%m-%dT%H:%M:%SZ")
        link_el = entry.find("atom:link", ns)
        filing_url = link_el.attrib.get("href", "") if link_el is not None else ""
        entity = title.replace("8-K - ", "").split("(")[0].strip()[:36]

        matched_flags = []
        max_conf = 0.60
        severity = "INFO"

        for key, (flag_label, conf, sev) in DISTRESS_SIGNALS.items():
            if key in summary_text or key in title.lower():
                matched_flags.append(flag_label)
                if conf > max_conf:
                    max_conf = conf
                    severity = sev

        if matched_flags:
            live_signals.append({
                "ticker": entity.upper(),
                "scout_type": "distress",
                "severity": severity,
                "summary": f"Form 8-K flagged: {', '.join(matched_flags)}" + (f" ({filing_url})" if filing_url else ""),
                "signals": matched_flags,
                "confidence": max_conf,
                "timestamp": updated,
            })

    if live_signals:
        with open(FIXTURE_PATH, "w", encoding="utf-8") as f:
            json.dump(live_signals, f, indent=2)
        print(f"[+] Saved {len(live_signals)} live SEC 8-K distress signals to {FIXTURE_PATH}")
    else:
        print("[*] Polled SEC 8-K feed; 0 distress items matched in latest 100 filings.")

if __name__ == "__main__":
    poll_live_edgar()
