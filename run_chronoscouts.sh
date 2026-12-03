#!/data/data/com.termux/files/usr/bin/bash
# run_chronoscouts.sh — End-to-End Autonomous Signal & Digest Pipeline

set -e
cd ~/ChronoScouts

echo "[1/5] Polling live SEC EDGAR Form 8-K filings..."
python3 edgar_poller.py || echo "[!] Poller offline; retaining existing fixtures."

echo "[2/5] Running ChronoScouts RAG ingestion harness..."
python3 harnesses/scout_runner.py

echo "[3/5] Applying temporal decay filter..."
python3 decay_engine.py

echo "[4/5] Regenerating Markdown & HTML deliverables..."
python3 - << 'PY'
import json, os, time

fixture_path = "fixtures/market_signals.json"
md_path = "dist/Executive_Digest_Sample.md"
os.makedirs("dist", exist_ok=True)

if os.path.exists(fixture_path):
    with open(fixture_path, "r", encoding="utf-8") as f:
        signals = json.load(f)

    lines = [
        "# EXECUTIVE MARKET & DISTRESS SIGNAL BRIEFING",
        "**Scope:** National / Multi-Sector Telemetry",
        f"**Generated:** {time.strftime('%b %d, %Y - %H:%M UTC')} | **Source:** ChronoScouts / RootBase SEC Telemetry",
        "",
        "---",
        "",
        "## Live Ingested Signal Telemetry",
        ""
    ]
    for s in signals:
        ticker = s.get("ticker", "UNKNOWN")
        sev = s.get("severity", "INFO")
        conf = s.get("confidence", "N/A")
        summary = s.get("summary", "No details")
        flags = ", ".join(s.get("signals", []))
        lines.append(f"* **{ticker}** [{sev}] | *Confidence: {conf}*")
        lines.append(f"  - Summary: {summary}")
        if flags:
            lines.append(f"  - Flags: {flags}")
        lines.append("")

    lines.append("---")
    lines.append("*Automated crawler telemetry managed via ChronoScouts & Janus Guard Protocol.*")

    with open(md_path, "w", encoding="utf-8") as out:
        out.write("\n".join(lines))
    print(f"[+] Markdown digest updated at {md_path}")
PY

python3 generate_html.py

echo "[5/5] Syncing artifacts to GitHub (BleakNarratives/ChronoScouts)..."
git add fixtures/ dist/ scout_rag_store.db
if ! git diff --cached --quiet; then
    git commit -m "chore(telemetry): automated ChronoScouts digest refresh [$(date -u +'%Y-%m-%dT%H:%MZ')]"
    git push origin main
    echo "[+] Remote repository and Netlify/Vercel edge target updated."
else
    echo "[*] No delta detected in artifacts; skipping empty commit."
fi
