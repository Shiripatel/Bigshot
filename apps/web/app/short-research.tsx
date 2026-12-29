"use client";

import {useEffect, useRef, useState} from "react";
import {ArrowUpRight, FlaskConical, LoaderCircle} from "lucide-react";

type Candidate = {
  symbol: string;
  key: string;
  signal: string;
  as_of: string;
  exchange: "NSE" | "BSE";
  session_date: string;
  deviation: number;
};
type Receipt = {
  session_id: string;
  state: "submitted" | "unconfirmed";
  symbol: string;
  as_of: string;
  session_date: string;
};

const vibeUrl = "http://localhost:8899";

export function ShortResearch({candidate, windowSize, threshold, endpoint}: {
  candidate?: Candidate;
  windowSize: number;
  threshold: number;
  endpoint: string;
}) {
  const [availability, setAvailability] = useState<"checking"|"configured"|"disabled"|"unavailable">("checking");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [receipt, setReceipt] = useState<Receipt|null>(null);
  const sending = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${endpoint}/api/v1/short-research/status`, {cache:"no-store", signal:controller.signal})
      .then(async response => {
        if (!response.ok) throw new Error("Unavailable");
        const result = await response.json();
        setAvailability(result.configured ? "configured" : "disabled");
      })
      .catch(() => { if (!controller.signal.aborted) setAvailability("unavailable"); });
    return () => controller.abort();
  }, [endpoint]);

  const eligible = candidate && ["SHORT_WATCH", "EXTENDED"].includes(candidate.signal);

  async function submit() {
    if (!eligible || !candidate || sending.current || availability !== "configured") return;
    sending.current = true;
    setSubmitting(true);
    setError("");
    setReceipt(null);
    try {
      const response = await fetch(`${endpoint}/api/v1/short-research`, {
        method: "POST",
        headers: {"Content-Type":"application/json"},
        body: JSON.stringify({
          symbol:candidate.key, window:windowSize, threshold,
          as_of:candidate.as_of, signal:candidate.signal,
        }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Research request failed.");
      if (typeof result.session_id !== "string" || !["submitted","unconfirmed"].includes(result.state)) {
        throw new Error("Unexpected response. Check Vibe-Trading history before retrying.");
      }
      setReceipt(result as Receipt);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Research submission could not be confirmed.");
    } finally {
      sending.current = false;
      setSubmitting(false);
    }
  }

  return <section className="panel research-panel" id="short-research">
    <div className="paneltop">
      <div className="research-title"><FlaskConical size={20}/><div>
        <strong>Short thesis review</strong>
        <small>Powered by Vibe-Trading · Indian equity & index F&O only</small>
      </div></div>
      <span className={`pill ${availability === "configured" ? "long_watch" : ""}`}>
        {availability === "configured" ? "BRIDGE ENABLED" : availability === "checking" ? "CHECKING" : availability === "disabled" ? "NOT CONFIGURED" : "UNAVAILABLE"}
      </span>
    </div>
    <div className="research-content">
      <div>
        <h2>{eligible ? `${candidate.symbol} · ${candidate.exchange}` : "Select a short candidate"}</h2>
        <p>{eligible
          ? candidate.signal === "SHORT_WATCH"
            ? "Positive extreme gap is contracting. Check whether the reversal thesis holds."
            : "Positive extreme gap is still expanding. Check continuation and squeeze risk before treating it as a reversal."
          : "Research starts from a positive, statistically extreme gap in the screener."}</p>
        <ul>
          <li>Verify NSE/BSE data, Indian sector context, catalysts, liquidity and squeeze risks.</li>
          <li>Challenge the bearish thesis and verify F&O eligibility, expiry, margin, settlement and liquidity.</li>
          <li>Prepare an F&O-only backtest plan with STT, fees, slippage and actual historical derivative contracts and execution assumptions.</li>
        </ul>
      </div>
      <div className="research-actions">
        {availability === "configured" ? <>
          <button className="research-primary" onClick={() => void submit()} disabled={!eligible || submitting}>
            {submitting ? <LoaderCircle size={16} className="spin"/> : <FlaskConical size={16}/>}
            {submitting ? "Submitting…" : "Start short research"}
          </button>
          <small>One explicit request starts an agent session and may incur model fees. No orders are submitted by Bigshot.</small>
          <a className="research-link" href={`${vibeUrl}/research-lab`} target="_blank" rel="noopener noreferrer">Open Vibe Backtest Lab <ArrowUpRight size={15}/></a>
          <small>The separate Vibe workspace supports other markets; restrict any manual backtest to NSE/BSE equity and index derivatives.</small>
        </> : <small>{availability === "disabled"
          ? "Start Bigshot with docker-compose.vibe.yml and configure the Vibe-Trading model. See the project setup guide."
          : availability === "unavailable" ? "Could not check the research bridge. Verify Bigshot API connectivity and reload."
          : "Checking the research bridge…"}</small>}
        {receipt && <div className="research-receipt" role="status">
          <strong>{receipt.state === "submitted" ? "Research submitted" : "Submission not confirmed"}</strong>
          <p>{receipt.symbol} · {receipt.session_date} IST. {receipt.state === "submitted"
            ? "Follow the agent's progress in Vibe-Trading; this is not a completed result."
            : "Inspect the session before retrying; the agent may already have accepted the request."}</p>
          <a className="research-link" href={`${vibeUrl}/agent?session=${encodeURIComponent(receipt.session_id)}`} target="_blank" rel="noopener noreferrer">Open research session <ArrowUpRight size={15}/></a>
        </div>}
        {error && <div className="research-error" role="alert">{error}</div>}
      </div>
    </div>
  </section>;
}
