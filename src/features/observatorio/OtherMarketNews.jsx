import {useState,useEffect} from "react";
import AfpReferences from "./AfpReferences";
import {residualCount} from "./marketResidual";
import {formatMonth} from "./periodFormat";
import {unpackMonth} from "./historyMonth";
import candidates from "./afp-references.json";
const fmt=n=>n.toLocaleString("pt-BR");

function NewsMonth({month,edition,channel,id,expected}){
  const [data,setData]=useState(null),[attempt,retry]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    fetch("/observatorio/market/history-v1/"+month+".json",{signal:controller.signal})
      .then(response=>{if(!response.ok)throw Error("Mês indisponível");return response.json();})
      .then(rows=>unpackMonth(rows,month,edition,candidates))
      .then(result=>{if(!controller.signal.aborted)setData(result);})
      .catch(()=>{if(!controller.signal.aborted)setData(false);});
    return ()=>controller.abort();
  },[month,edition,attempt]);
  if(data===false)return <div role="alert">Não foi possível validar os links deste mês. <button className="afp-more" onClick={()=>{setData(null);retry(n=>n+1);}}>Tentar novamente</button></div>;
  if(!data)return <p role="status">Carregando notícias de {formatMonth(month)}…</p>;
  return <AfpReferences id={id+"-references"} title={"Notícias de "+formatMonth(month)} edition={edition} expected={expected} filters={{start:month,end:month,channel}} residual monthly={data}/>;
}
export default function OtherMarketNews({edition,start,end,channel="all",id,expanded=false}){
  const [open,setOpen]=useState(expanded),[selected,setSelected]=useState("");
  const months=edition.months.slice(start,end+1).reverse();
  const count=m=>residualCount(edition,{start:m,end:m,channel});
  const expected=months.reduce((n,m)=>n+count(m),0);
  const month=months.includes(selected)&&count(selected)?selected:months.find(m=>count(m)>0);
  return <section className="beta04-panel" id={id}>
    <details open={open} onToggle={e=>setOpen(e.currentTarget.open)}>
      <summary><strong>Outras notícias</strong> · {fmt(expected)} URLs sem correspondência lexical</summary>
      <p className="beta04-muted">O título destas notícias não contém os termos pesquisados nos 19 temas. Selecione um mês e clique no título para abrir a publicação original.</p>
      <div className="history-months">{months.map(m=><button type="button" key={m} disabled={!count(m)} aria-pressed={m===month} onClick={()=>setSelected(m)}>{formatMonth(m)} <strong>{fmt(count(m))}</strong></button>)}</div>
      {open&&(month?<NewsMonth key={month+channel} month={month} edition={edition} channel={channel} id={id} expected={count(month)}/>:<p>Nenhum registro neste período e canal.</p>)}
    </details>
  </section>;
}
