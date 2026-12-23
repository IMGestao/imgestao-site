import {useEffect,useState} from "react";
import {Link} from "react-router-dom";
import PublisherMap from "./PublisherMap";
import {calendarRoot,validateCalendar,calendarCounts,calendarAgencyLabel,calendarDateLabel} from "./calendarMarket";
import {formatMonth} from "./periodFormat";
import "./calendar-market.css";

const fmt=value=>value.toLocaleString("pt-BR");

export default function CalendarMarket(){
  const [resource,setResource]=useState({status:"loading",data:null});
  const [attempt,setAttempt]=useState(0);
  const [month,setMonth]=useState("all"),[agency,setAgency]=useState("all"),[region,setRegion]=useState(null);
  useEffect(()=>{
    const controller=new AbortController();
    fetch(calendarRoot+"manifest.json",{signal:controller.signal})
      .then(response=>{if(!response.ok)throw Error("Edição indisponível");return response.json();})
      .then(data=>{if(!validateCalendar(data))throw Error("Totais divergentes");if(!controller.signal.aborted)setResource({status:"ready",data});})
      .catch(()=>{if(!controller.signal.aborted)setResource({status:"error",data:null});});
    return ()=>controller.abort();
  },[attempt]);
  if(resource.status==="loading")return <p role="status">Carregando notícias de 2026…</p>;
  if(resource.status!=="ready")return <section className="beta04-panel" role="alert"><p>A visão de 2026 está temporariamente indisponível.</p><button type="button" onClick={()=>{setResource({status:"loading",data:null});setAttempt(n=>n+1)}}>Tentar novamente</button></section>;
  const data=resource.data;
  const counts=calendarCounts(data,month,agency);
  const scoped=Object.values(counts).reduce((sum,n)=>sum+n,0);
  const selected=region?counts[region]:scoped;
  const period=month==="all"?calendarDateLabel(data.periodStart)+" a "+calendarDateLabel(data.periodEnd):formatMonth(data.months[+month]);
  const selectedAgency=data.agencies.find(item=>item.id===agency);
  const reset=()=>{setMonth("all");setAgency("all");setRegion(null)};
  return <div className="calendar-market afp beta04-layout" id="calendar-market">
    <aside className="beta04-filters" aria-labelledby="calendar-filter-title">
      <details open>
        <summary id="calendar-filter-title">Filtros de exploração</summary>
        <div className="market-filter-fields">
          <label htmlFor="calendar-month">Período</label>
          <select id="calendar-month" value={month} onChange={event=>{setMonth(event.target.value);setRegion(null)}}>
            <option value="all">Até {calendarDateLabel(data.periodEnd)}</option>
            {data.months.map((value,index)=><option key={value} value={index}>{formatMonth(value)}</option>)}
          </select>
          <label htmlFor="calendar-agency">Agência</label>
          <select id="calendar-agency" value={agency} onChange={event=>{setAgency(event.target.value);setRegion(null)}}>
            <option value="all">Todas</option>
            {[...data.agencies].sort((a,b)=>a.name.localeCompare(b.name,"pt-BR")).map(a=><option key={a.id} value={a.id} disabled={a.enabled===false}>{calendarAgencyLabel(a)}</option>)}
          </select>
        </div>
        {selectedAgency?.coverage==="pilot"&&<p className="beta04-muted">Cobertura piloto · {fmt(selectedAgency.validatedCount)} URLs tecnicamente aptas. O período considera a publicação quando disponível e a observação nos demais registros.</p>}
        <button type="button" className="beta04-reset" onClick={reset}>Limpar filtros</button>
      </details>
      <Link className="history-shortcut" to="/observatorio/?dados=mercado">Consultar edição semanal classificada</Link>
    </aside>
    <div className="beta04-content">
      <section className="beta04-panel calendar-summary" aria-labelledby="calendar-heading">
        <div><h2 id="calendar-heading">Notícias de mercado · 2026</h2><p>{period}</p></div>
        <div className="calendar-totals">
          <article><span>URLs únicas coletadas</span><strong id="calendar-universe">{fmt(data.total)}</strong></article>
          <article><span>No recorte selecionado</span><strong id="calendar-selected-total">{fmt(selected)}</strong></article>
        </div>
        {data.pilotTotal>0&&<p className="beta04-muted" id="calendar-pilot-note">Inclui {fmt(data.pilotTotal)} URLs de {data.pilot.validatedAgencies} novas agências em cobertura piloto.</p>}
        <p className="beta04-muted">Classificação por assunto IPTC pendente. A localização usa os títulos disponíveis.</p>
      </section>
      <PublisherMap counts={counts} region={region} onSelect={setRegion} period={period}
        evidence={data.evidence} geo={data} mode="subject"
        dialogProps={{data,selectedMonth:month,agency}}
      />
    </div>
  </div>;
}
