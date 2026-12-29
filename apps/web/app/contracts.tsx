"use client";
import {useEffect,useState} from "react";
import {RefreshCw} from "lucide-react";

type Underlying={key:string;symbol:string;exchange:string;expiry_dates:string[];price:number;session_date:string};
type Contract={key:string;trading_symbol:string;kind:"FUT"|"CE"|"PE";expiry:string;strike:number|null;lot_size:number;
 last_price:number|null;oi:number|null;volume:number|null;bid:number|null;ask:number|null;spread_pct:number|null;
 quote_timestamp:string|number|null;last_trade_time:string|number|null;iv:number|null;delta:number|null;theta:number|null;gamma:number|null;vega:number|null};
type Snapshot={contracts:Contract[];warnings:string[];expiry:string;reference_price:number;reference_session:string;generated_at:string};
const fmt=(v:number|null|undefined, digits=2)=>v==null?"—":v.toLocaleString("en-IN",{maximumFractionDigits:digits});
const dateFmt=(v:string|number|null)=>{if(!v)return "—";const d=new Date(/^\d+$/.test(String(v))?Number(v):v);return Number.isNaN(d.getTime())?"—":d.toLocaleString("en-IN",{timeZone:"Asia/Kolkata"})};
export function Contracts({candidate,endpoint}:{candidate?:Underlying;endpoint:string}){
 const [expiry,setExpiry]=useState(""),[result,setResult]=useState<Snapshot|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(""),[kind,setKind]=useState("ALL");
 const [refresh,setRefresh]=useState(0);
 const key=candidate?.key;
 const available=candidate?.expiry_dates||[];
 const selectedExpiry=available.includes(expiry)?expiry:available[0]||"";
 useEffect(()=>{setExpiry("");setResult(null);setError("")},[key]);
 useEffect(()=>{
  setResult(null);setError("");setBusy(false);
  if(!key||!selectedExpiry)return;
  const controller=new AbortController();setBusy(true);
  fetch(`${endpoint}/api/v1/contracts?key=${encodeURIComponent(key)}&expiry=${selectedExpiry}`,{cache:"no-store",signal:controller.signal})
  .then(async r=>{const d=await r.json();if(!r.ok)throw Error(typeof d.detail==="string"?d.detail:"Contract data unavailable");if(!controller.signal.aborted)setResult(d)})
  .catch(e=>{if(!controller.signal.aborted)setError(e.message)})
  .finally(()=>{if(!controller.signal.aborted)setBusy(false)});
  return()=>controller.abort()
 },[key,selectedExpiry,endpoint,refresh]);
 const rows=result?.contracts.filter(c=>kind==="ALL"||c.kind===kind)||[];
 return <section className="panel contract-panel" id="contracts">
  <div className="paneltop"><div><strong>Futures &amp; options</strong><small>{candidate?`${candidate.symbol} · ${candidate.exchange} · listed contract snapshots`:"Select an F&O underlying above"}</small></div>
  <button disabled={!candidate||busy} onClick={()=>setRefresh(x=>x+1)}><RefreshCw size={15} className={busy?"spin":""}/> Refresh quotes</button></div>
  {candidate?<div className="contract-content">
   <div className="contract-controls"><label>Expiry<select value={selectedExpiry} onChange={e=>setExpiry(e.target.value)}>{available.map(e=><option key={e}>{e}</option>)}</select></label><label>Contract type<select value={kind} onChange={e=>setKind(e.target.value)}><option value="ALL">All</option><option value="FUT">Futures</option><option value="PE">Puts</option><option value="CE">Calls</option></select></label></div>
   <p className="contract-note">Up to seven strikes nearest the prior daily underlying mark, not live ATM. Futures and options are different instruments. Quote times and liquidity must be verified; uncovered short calls carry potentially unlimited losses.</p>
   {result&&<p className="contract-note">Reference ₹{fmt(result.reference_price)} · underlying session {result.reference_session} IST · quote request {dateFmt(result.generated_at)} IST. This is a snapshot, not a streaming feed.</p>}
   {error&&<div className="error" role="alert">{error}</div>}
   {result?.warnings.map(w=><p className="contract-note amber" key={w}>{w}</p>)}
   <div className="tablewrap"><table><thead><tr><th>CONTRACT</th><th>LOT</th><th>LTP ₹</th><th>OI</th><th>VOLUME</th><th>BID ₹</th><th>ASK ₹</th><th>SPREAD %</th><th>IV*</th><th>DELTA</th><th>THETA</th><th>QUOTE TIME (IST)</th><th>LAST TRADE (IST)</th></tr></thead><tbody>{rows.map(c=><tr key={c.key}><td className="symbol">{c.trading_symbol}</td><td>{fmt(c.lot_size,0)}</td><td>{fmt(c.last_price)}</td><td>{fmt(c.oi,0)}</td><td>{fmt(c.volume,0)}</td><td>{fmt(c.bid)}</td><td>{fmt(c.ask)}</td><td>{fmt(c.spread_pct)}</td><td>{fmt(c.iv,4)}</td><td>{fmt(c.delta,4)}</td><td>{fmt(c.theta,4)}</td><td>{dateFmt(c.quote_timestamp)}</td><td>{dateFmt(c.last_trade_time)}</td></tr>)}</tbody></table>
   {!rows.length&&<div className="empty">{busy?"Loading actual contract snapshots…":"No matching contract data returned"}</div>}</div>
   <small className="contract-note">* IV shown in provider units. OI and volume are provider-reported fields; missing values are not assumed to be zero. Verify quote age, settlement and margin independently.</small>
  </div>:<div className="empty">Select a screened stock or index to inspect its listed contracts.</div>}
 </section>
}
