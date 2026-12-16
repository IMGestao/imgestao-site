import {useEffect,useState} from "react";
import {formatMonth} from "./periodFormat";

const fmt=new Intl.NumberFormat("pt-BR");

export default function InstitutionalRanking({nodeId,nodeLabel,start,end,months,sourceRevision,taxonomySha256,institutions,onSelect}){
  const [rows,setRows]=useState(null);
  const [error,setError]=useState("");
  const [retry,setRetry]=useState(0);
  const [expanded,setExpanded]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    fetch("/observatorio/beta04/ranking/"+nodeId+".json",{signal:controller.signal})
      .then(r=>{if(!r.ok)throw Error("HTTP "+r.status);return r.json()})
      .then(d=>{
        if(d.nodeId!==nodeId||d.sourceRevision!==sourceRevision||d.taxonomySha256!==taxonomySha256||JSON.stringify(d.months)!==JSON.stringify(months)||!d.rows||typeof d.rows!=="object")throw Error("Ranking divergente");
        if(!controller.signal.aborted)setRows(d.rows);
      })
      .catch(e=>{if(!controller.signal.aborted&&e.name!=="AbortError")setError("Não foi possível carregar o ranking institucional.")});
    return()=>controller.abort();
  },[nodeId,sourceRevision,taxonomySha256,months,retry]);
  const ranked=rows?institutions.map(item=>({...item,works:(rows[item.id]||[]).slice(start,end+1).reduce((a,b)=>a+b,0)})).sort((a,b)=>b.works-a.works||a.name.localeCompare(b.name,"pt-BR")):[];
  const max=Math.max(1,...ranked.map(item=>item.works));
  const links=ranked.reduce((a,b)=>a+b.works,0);
  return <section className="beta04-panel beta04-institution-ranking" id="ranking-institucional" aria-labelledby="beta04-rank-title">
    <h2 id="beta04-rank-title">Ranking de instituições</h2>
    <p className="beta04-muted">{nodeLabel||"Todas as áreas"} | {formatMonth(months[start])} a {formatMonth(months[end])}</p>
    <p className="beta04-muted">Publicações por vínculo institucional. Selecione uma instituição para explorar suas publicações no tema e período atuais. Uma obra pode aparecer em mais de uma instituição.</p>
    {error&&<p role="alert">{error} <button type="button" className="beta04-reset" onClick={()=>{setError("");setRetry(n=>n+1)}}>Tentar novamente</button></p>}
    {!rows&&!error&&<p role="status">Carregando ranking institucional...</p>}
    {rows&&(!ranked.length?<p role="status" id="beta-ranking-empty">Nenhuma instituição com coleta acadêmica nesta categoria.</p>:<>
      <div className="beta04-rank-summary" aria-live="polite"><span><strong id="beta-rank-count">{ranked.length}</strong> instituições com coleta na edição</span><span><strong id="beta-rank-links">{fmt.format(links)}</strong> vínculos no recorte</span></div>
      <ol className="beta04-rank-list" aria-label="Instituições ordenadas por publicações">
        {ranked.slice(0,expanded?ranked.length:10).map((item,i)=><li key={item.id}>
          <button type="button" data-rank-institution={item.id} disabled={item.works===0&&!!nodeLabel} onClick={()=>onSelect(item.id)}>
            <span className="beta04-rank-position">{i+1}</span><span className="beta04-rank-name">{item.name}</span><strong data-rank-count>{fmt.format(item.works)}</strong>
            <span className="beta04-rank-track" aria-hidden="true"><i style={{width:(item.works/max*100)+"%"}}/></span>
          </button>
        </li>)}
      </ol>
      {ranked.length>10&&<button type="button" className="beta04-reset" aria-expanded={expanded} onClick={()=>setExpanded(x=>!x)}>{expanded?"Mostrar 10 primeiras":"Visualizar todas as instituições ("+ranked.length+")"}</button>}
    </>)}
  </section>;
}
