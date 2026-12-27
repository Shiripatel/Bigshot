"use client";
import {useCallback,useEffect,useMemo,useState} from "react";
import {ShortResearch} from "./short-research";
import {Activity,BarChart3,RefreshCw,Search,ShieldAlert,TrendingDown,TrendingUp,WifiOff} from "lucide-react";
type Point={date:string;deviation:number};
type Stock={symbol:string;exchange:"NSE"|"BSE";currency:"INR";session_date:string;price:number;ma:number;deviation:number;zscore:number;percentile:number;relative_volume:number|null;trend:string;signal:string;as_of:string;history:Point[]};
type Response={market:"IN";timezone:string;currency:"INR";window:number;threshold:number;results:Stock[];errors:{symbol:string;error:string}[];generated_at:string;provider:string;feed_type:string;live:boolean};
const initial="ETERNAL.NS,TRENT.NS,BEL.NS,RELIANCE.NS,TCS.NS,INFY.NS,HAL.NS,HDFCBANK.NS";
const endpoint=process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
function chart(points:Point[]){
 if(!points.length)return <div className="empty">No chart data</div>;
 const min=Math.min(-5,...points.map(p=>p.deviation)),max=Math.max(5,...points.map(p=>p.deviation)),range=max-min||1;
 const x=(i:number)=>40+i*720/Math.max(1,points.length-1),y=(v:number)=>200-(v-min)/range*170;
 const path=points.map((p,i)=>`${i?"L":"M"}${x(i).toFixed(1)},${y(p.deviation).toFixed(1)}`).join(" ");
 const baseline=y(0);
 return <svg className="chart" viewBox="0 0 800 250" role="img" aria-label="Deviation over historical daily sessions">
  <defs><linearGradient id="mount" x1="0" y1="0" x2="0" y2="1"><stop stopColor="#00c9a7" stopOpacity=".4"/><stop offset="1" stopColor="#00c9a7" stopOpacity=".02"/></linearGradient></defs>
  {[min,(min+max)/2,max].map((v,i)=><g key={i}><line x1="40" x2="760" y1={y(v)} y2={y(v)} stroke="#293447" strokeDasharray="4 5"/><text x="32" y={y(v)+3} textAnchor="end" fill="#8c9caf" fontSize="11">{v.toFixed(1)}%</text></g>)}
  <line x1="40" x2="760" y1={baseline} y2={baseline} stroke="#d0a65c" strokeDasharray="5 5"/>
  <path d={`${path} L760,${baseline} L40,${baseline} Z`} fill="url(#mount)"/>
  <path d={path} fill="none" stroke="#00c9a7" strokeWidth="2.5" strokeLinejoin="round"/>
  <circle cx={x(points.length-1)} cy={y(points[points.length-1].deviation)} r="4" fill="#00c9a7"/>
  <text x="40" y="240" fill="#8292a6" fontSize="11">{points[0].date}</text>
  <text x="760" y="240" textAnchor="end" fill="#8292a6" fontSize="11">{points[points.length-1].date}</text>
 </svg>;
}
export default function Page(){
 const [symbols,setSymbols]=useState(initial),[windowSize,setWindowSize]=useState(20),[threshold,setThreshold]=useState(95);
 const [data,setData]=useState<Response|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState(""),[selected,setSelected]=useState("ETERNAL.NS"),[filter,setFilter]=useState("SHORT"),[auto,setAuto]=useState(true);
 const load=useCallback(async()=>{setBusy(true);try{const url=`${endpoint}/api/v1/screener?symbols=${encodeURIComponent(symbols)}&window=${windowSize}&threshold=${threshold}`;const response=await fetch(url,{cache:"no-store"});if(!response.ok){const body=await response.json().catch(()=>null);throw Error(typeof body?.detail==="string"?body.detail:`API error ${response.status}`);}const result=await response.json() as Response;setData(result);setError("");}catch(e){setError(e instanceof Error?e.message:"Provider unavailable");}finally{setBusy(false)}},[symbols,windowSize,threshold]);
 useEffect(()=>{void load();if(!auto)return;const timer=setInterval(()=>{void load()},120000);return()=>clearInterval(timer)},[load,auto]);
 const items=data?.results||[];
 const shown=useMemo(()=>items.filter(s=>filter==="ALL"||(filter==="SHORT"&&["EXTENDED","SHORT_WATCH"].includes(s.signal))||(filter==="LONG"&&["OVERSOLD","LONG_WATCH"].includes(s.signal))),[items,filter]);
 const active=shown.find(s=>s.symbol===selected)||shown[0];
 return <main className="shell">
 <header className="top"><div className="brand"><div className="logo"><Activity size={22}/></div><div><strong>BIGSHOT<span className="accent">.</span></strong><small>QUANT INTELLIGENCE TERMINAL</small></div></div><div className="status"><span className="dot"/> RESEARCH FEED · DELAYED / EOD</div></header>
 <nav><span className="navactive">Short Screener</span><a href="#short-research">Short Research &amp; Backtesting</a></nav>
 <section className="heading"><div><div className="eyebrow">INDIAN EQUITY MARKET / NSE &amp; BSE</div><h1>Short Opportunity Screener</h1><p>Screen INR-listed Indian equities for overextension and potential bearish reversals.</p></div><button onClick={()=>void load()} disabled={busy}><RefreshCw size={16} className={busy?"spin":""}/> Refresh</button></section>
 <div className="notice"><ShieldAlert size={17}/><span>Not exchange live. Yahoo Finance may be delayed or end-of-day. Short-watch flags do not establish short-sale eligibility. Confirm exchange, broker and settlement constraints before any trade.</span></div>
 <section className="metrics"><div className="metric"><small>TRACKED STOCKS</small><strong>{items.length}</strong></div><div className="metric"><small>SHORT CANDIDATES</small><strong className="amber">{items.filter(s=>["EXTENDED","SHORT_WATCH"].includes(s.signal)).length}</strong></div><div className="metric"><small>CONTRACTING</small><strong className="red">{items.filter(s=>s.signal==="SHORT_WATCH").length}</strong></div><div className="metric"><small>STILL EXPANDING</small><strong className="amber">{items.filter(s=>s.signal==="EXTENDED").length}</strong></div></section>
 <section className="controls"><label>NSE (.NS) / BSE (.BO) tickers<input placeholder="RELIANCE.NS, 500325.BO" aria-label="Comma-separated Indian equity tickers" value={symbols} onChange={e=>setSymbols(e.target.value)}/></label><label>MA period<select value={windowSize} onChange={e=>setWindowSize(Number(e.target.value))}>{[10,20,50,200].map(n=><option key={n} value={n}>{n} sessions</option>)}</select></label><label>Extreme threshold<select value={threshold} onChange={e=>setThreshold(Number(e.target.value))}>{[90,95,97,99].map(n=><option key={n} value={n}>{n}th percentile</option>)}</select></label><label className="toggle"><input type="checkbox" checked={auto} onChange={e=>setAuto(e.target.checked)}/> Auto refresh (2 min)</label></section>
 {error&&<div className="error"><WifiOff size={17}/>{error} — Retaining last successfully loaded results, if any.</div>}
 {data?.errors.length? <div className="error">Unavailable symbols: {data.errors.map(e=>`${e.symbol}: ${e.error}`).join(" | ")}</div>:null}
 <section className="columns"><div className="panel tablepanel"><div className="paneltop"><div><strong>Opportunity scanner</strong><small>Contracting short candidates first, then overextension and Z-score</small></div><div className="tabs">{["SHORT","ALL","LONG"].map(f=><button key={f} className={filter===f?"chosen":""} onClick={()=>setFilter(f)}>{f}</button>)}</div></div><div className="tablewrap"><table><thead><tr><th>SYMBOL</th><th>PRICE</th><th>MA GAP</th><th>Z-SCORE</th><th>PERCENTILE</th><th>STATUS</th></tr></thead><tbody>{shown.map(s=><tr key={s.symbol} onClick={()=>setSelected(s.symbol)} className={active?.symbol===s.symbol?"selected":""}><td className="symbol">{s.symbol.replace(/\.(NS|BO)$/,"")}<small className="exchange-label">{s.exchange}</small></td><td>₹{s.price.toLocaleString("en-IN")}</td><td className={s.deviation>=0?"green":"red"}>{s.deviation>0?"+":""}{s.deviation.toFixed(2)}%</td><td>{s.zscore.toFixed(2)}</td><td>{s.percentile.toFixed(1)}%</td><td><span className={`pill ${s.signal.toLowerCase()}`}>{s.signal.replace("_"," ")}</span></td></tr>)}</tbody></table>{!shown.length&&<div className="empty">{busy?"Loading market history…":"No qualifying stocks"}</div>}</div></div>
 <div className="panel detail"><div className="paneltop"><div><strong>{active?active.symbol+" · "+active.exchange:"Select a stock"}</strong><small>Distance from {data?.window??windowSize}-session simple moving average</small></div>{active&&<span className={`pill ${active.signal.toLowerCase()}`}>{active.signal.replace("_"," ")}</span>}</div>{active?<><div className="quote"><strong>₹{active.price.toLocaleString("en-IN")}</strong><span className={active.deviation>=0?"green":"red"}>{active.deviation>0?"+":""}{active.deviation.toFixed(2)}%</span></div>{chart(active.history)}<div className="detailgrid">{[["MA",`₹${active.ma.toLocaleString("en-IN")}`],["Z-SCORE",active.zscore.toFixed(2)],["PERCENTILE",active.percentile.toFixed(1)+"%"],["REL VOLUME",active.relative_volume===null?"N/A":active.relative_volume+"x"],["GAP TREND",active.trend.toUpperCase()],["SESSION (IST)",active.session_date]].map(([a,b])=><div key={a}><small>{a}</small><strong>{b}</strong></div>)}</div></>:<div className="empty">No matching candidate</div>}</div></section>
 <ShortResearch candidate={active} windowSize={data?.window??windowSize} threshold={data?.threshold??threshold} endpoint={endpoint}/>
 <footer><span>DATA: {data?.provider||"Not loaded"} · As of: {data?.generated_at?new Date(data.generated_at).toLocaleString("en-IN",{timeZone:"Asia/Kolkata",timeZoneName:"short"}):"—"}</span><span>Bigshot · Research-only · No order execution</span></footer>
 </main>
}
