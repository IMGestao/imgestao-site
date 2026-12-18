import afp from "./afp-display.json";
import referenceData from "./afp-references.json";
import {validateAfpReferences,filterAfpReferences} from "./afpReferences";
import {readEdition,seriesFor} from "./afpMetrics";
import {useState} from "react";
import {Link,useSearchParams} from "react-router-dom";
import {publicacoes} from "../insights/data/publicacoes";
import {axes,topics} from "./topics";
import edition from "./strategic-academic-edition.json";
import summary from "./beta04-summary.json";
import {validateStrategic,validateStrategicMonthly,strategicPeriod,amount,total} from "./strategicMetrics";
import monthly from "./strategic-academic-monthly.json";
import AcademicEditionCoverage from "./AcademicEditionCoverage";
import PeriodFilter from "./PeriodFilter";
import {formatMonth} from "./periodFormat";
const format=n=>n==null?"Sem dados":n.toLocaleString("pt-BR");
const percent=(n,d)=>n!=null&&d?((n/d)*100).toLocaleString("pt-BR",{minimumFractionDigits:1,maximumFractionDigits:1})+"%":"Indisp.";
const axisSlugs=["estrategia-e-execucao","governanca-e-gestao","transformacao-organizacional-e-digital"];
const originLabels={all:"Todas as origens",academic:"Conhecimento Acadêmico",market:"Informações de Mercado"};
const valid=validateStrategic(edition,summary,topics);
const marketEdition=readEdition(afp,topics);
const monthlyReady=validateStrategicMonthly(monthly,edition,summary,topics);

export default function StrategicDashboard(){
  const [params]=useSearchParams();
  const axis=axisSlugs.indexOf(params.get("eixo"));
  const [origin,setOrigin]=useState(params.get("origem")==="mercado"?"market":"all"),[order,setOrder]=useState("count"),[chosen,setChosen]=useState("TOP-013");
  const [start,setStart]=useState(0),[end,setEnd]=useState(summary.months.length-1);
  const marketRows=seriesFor(marketEdition,start,end);
  const entries=strategicPeriod(edition,summary,topics,monthly,start,end).map((row,i)=>({...row,market:marketRows.reduce((s,m)=>s+m.counts[i],0)}));
  const periodLabel=formatMonth(summary.months[start])+" a "+formatMonth(summary.months[end]);
  const filtered=entries.filter(r=>axis<0||r.topic.axis===axis);
  const rows=[...filtered].sort((a,b)=>(order==="count"?(amount(b,origin)??-1)-(amount(a,origin)??-1):0)||a.topic.name.localeCompare(b.topic.name,"pt-BR"));
  const selected=rows.find(row=>row.topic.id===chosen)||rows[0],topic=selected.topic;
  const universe=total(entries,origin),selectedCount=amount(selected,origin),maximum=Math.max(1,...rows.map(r=>amount(r,origin)));
  const columns=origin==="all"?["academic","market"]:[origin];
  const hasData=universe!==null;
  const article=publicacoes.find(a=>a.slug===topic.slug);
  const referencesReady=validateAfpReferences(referenceData,marketEdition,topics);
  const topicReferences=referencesReady?filterAfpReferences(referenceData,{start:summary.months[start],end:summary.months[end],topic:topic.id},topics):[];
  return <section className="obs-strategic" aria-label="Análise dos temas estratégicos">
    <div className="obs-strategy-note" role="note"><strong>Classificação acadêmica ampliada — validação semântica pendente</strong><p>{valid?<>Mesma edição anual da Inteligência do conhecimento. Os 19 temas representam incidências candidatas, não o total de publicações únicas.</>:"Edição acadêmica divergente: indicadores estratégicos bloqueados."} O piloto AFP identifica termos nos títulos. As duas origens usam métodos distintos. <Link to="/observatorio/?dados=mercado">Explorar o piloto AFP</Link></p><details><summary>Período, metodologia e evidências</summary><p>Dez/2025 a Nov/2026. Uma publicação pode estar associada a vários temas. A reprodução técnica da classificação foi aprovada; a revisão semântica de {format(edition.classification.reviewSample)} registros permanece pendente. {monthlyReady?"Séries mensais reconciliadas com a edição anual.":"A série temporal estratégica aguarda extração e reconciliação."} <a href={edition.evidence.classificationRun}>Consultar validação técnica</a>.</p><p>Mercado: GDELT, domínios da AFP e créditos explícitos em outros sites. A cobertura é parcial.</p></details></div>
    <AcademicEditionCoverage strategic/>
    <div className="beta04-kpis obs-strategy-kpis" aria-live="polite"><article><span>Temas estratégicos</span><strong>19</strong><small>3 eixos</small></article><article><span>Incidências no recorte</span><strong id="strategy-total">{format(total(filtered,origin))}</strong><small>{origin==="all"?"Acadêmicas e de mercado":origin==="academic"?"Classificação candidata":"Piloto AFP"}</small></article><article><span>Incidências acadêmicas</span><strong id="strategy-academic-total">{origin==="market"?"—":format(total(filtered,"academic"))}</strong><small>{periodLabel}</small></article><article><span>Incidências de mercado</span><strong id="strategy-market-total">{origin==="academic"?"—":format(total(filtered,"market"))}</strong><small>Piloto AFP</small></article></div>
    <nav className="obs-axis-nav" aria-label="Explorar por eixo estratégico">
      {["Todos os eixos",...axes].map((name,position)=>{
        const i=position-1;
        return <Link key={name} to={"/observatorio/temas/?"+new URLSearchParams({...(i<0?{}:{eixo:axisSlugs[i]}),...(origin==="market"?{origem:"mercado"}:{})})} aria-current={axis===i?"page":undefined} style={{"--axis-color":i<0?"#d2b078":["#91c7fa","#78d9c3","#cab4f7"][i]}}><small>{i<0?"19 temas":"Eixo 0"+position+" · "+topics.filter(t=>t.axis===i).length+" temas"}</small><strong>{name}</strong><span>{hasData?format(total(entries.filter(r=>i<0||r.topic.axis===i),origin))+" incidências":"Sem dados"}</span></Link>;
      })}
    </nav>
    <section className="obs-inline-filters" aria-label="Filtros dos temas estratégicos"><div className="obs-inline-filter"><span>Origem</span><div className="obs-chip-group" role="group" aria-label="Origem das informações">{Object.entries(originLabels).map(([value,name])=><button type="button" key={value} aria-pressed={origin===value} onClick={()=>{setOrigin(value);if(!monthlyReady&&value!=="market"){setStart(0);setEnd(summary.months.length-1)}}}>{name}</button>)}</div></div><span className="beta04-muted">{periodLabel}</span></section>
    {(origin==="market"||monthlyReady&&origin==="academic")&&<section className="beta04-panel obs-strategy-period"><PeriodFilter months={summary.months} start={start} end={end} onStart={setStart} onEnd={setEnd}/></section>}
    <div className="obs-layout">
      <section className="obs-leaderboard" aria-labelledby="obs-chart-title"><div className="obs-board-heading"><h2 id="obs-chart-title">Referências por tema</h2><p>Selecione um tema para explorar suas incidências.</p><div className="obs-subline">{rows.length} de 19 temas · {origin==="market"?"Piloto AFP":"Classificação candidata"}</div></div>
        <div className="obs-legend-toolbar"><div className="obs-chart-legend">{columns.map(column=><span key={column}><i className={"obs-legend-dot "+column} aria-hidden="true"/>{originLabels[column]}</span>)}</div><label>Ordenar por: <select aria-label="Ordenar por" value={order} onChange={event=>setOrder(event.target.value)}><option value="count">Incidências</option><option value="name">Nome do tema</option></select></label></div>
        <div className="obs-leaderboard-table"><div className="obs-leaderboard-head" aria-hidden="true"><span>Tema</span><span>Incidências</span><span>% do total</span><span>Variação em %</span></div><div id="topic-bars" className="obs-leaderboard-rows">{rows.map(row=>{
          const count=amount(row,origin);
          return <button key={row.topic.id} type="button" className="obs-leaderboard-row" aria-label={row.topic.name} aria-pressed={topic.id===row.topic.id} onClick={()=>setChosen(row.topic.id)}><span className="obs-leaderboard-topic"><span>{row.topic.name}</span><span className="obs-bar-track" aria-hidden="true">{columns.filter(column=>row[column]!==null).map(column=><span className={"obs-bar-fill "+column} key={column} style={{width:(row[column]/maximum*100)+"%"}}/>)}</span></span><strong className="obs-leaderboard-number">{format(count)}</strong><span className="obs-leaderboard-share">{percent(count,universe)}</span><span className="obs-trend neutral">Indisp.</span></button>;
        })}</div></div>
        <div className="obs-board-footer"><p>% do total: participação nas incidências candidatas dos 19 temas para a origem com dados disponíveis. A visão conjunta soma incidências acadêmicas e de mercado. Uma publicação pode ter múltiplos temas. Variação temporal indisponível.</p></div>
      </section>
      <aside className="obs-detail" id="tema-detalhes" aria-labelledby="theme" aria-live="polite"><div className="obs-detail-kicker">TEMA SELECIONADO</div><div className="obs-detail-axis">{axes[topic.axis]}</div><h2 id="theme">{topic.name}</h2><p className="obs-detail-definition">{topic.definition}</p><div className="obs-detail-highlight"><small>INCIDÊNCIAS CANDIDATAS</small><strong>{format(selectedCount)}</strong><div><span>Participação no total</span><b>{percent(selectedCount,universe)}</b></div></div><div className="obs-detail-origins">{columns.map(column=><div key={column}><span><i className={"obs-legend-dot "+column} aria-hidden="true"/>{originLabels[column]}</span><b>{format(selected[column])}</b></div>)}</div>{article&&<div className="obs-reading"><small>LEITURA RELACIONADA</small><Link to={"/insights/"+article.slug}>{article.titulo}</Link></div>}</aside>
    </div>
    {origin!=="academic"&&<section className="beta04-panel" id="strategy-market-references"><h2>Referências jornalísticas do tema</h2>{!referencesReady?<p className="beta04-muted">Links individuais AFP aguardam recuperação e reconciliação com os indicadores.</p>:<><p className="beta04-muted">{format(topicReferences.length)} referências verificadas{referenceData.complete?".":", recuperação parcial."}</p><ul>{topicReferences.slice(0,100).map(r=><li key={r.id}><a href={r.url} target="_blank" rel="noopener noreferrer">{r.title||r.url}</a> <small>{r.date||r.month}</small></li>)}</ul>{topicReferences.length>100&&<p className="beta04-muted">Exibindo 100 referências. Refine o período.</p>}</>}</section>}
    {(origin==="market"||monthlyReady&&origin==="academic")&&<section className="beta04-panel obs-strategy-series"><h2>Evolução mensal das incidências candidatas</h2><p className="beta04-muted">{topic.name} · {periodLabel}</p><table><thead><tr><th scope="col">Mês</th><th scope="col">Incidências do tema</th><th scope="col">{origin==="market"?"URLs observadas":"Publicações únicas na edição"}</th></tr></thead><tbody>{(origin==="market"?marketRows.map(m=>({month:m.month,works:m.urls,topics:{[topic.id]:m.counts[topics.indexOf(topic)]}})):monthly.rows.slice(start,end+1)).map(row=><tr key={row.month}><th scope="row">{formatMonth(row.month)}</th><td>{format(row.topics[topic.id])}</td><td>{format(row.works)}</td></tr>)}</tbody></table></section>}
  </section>;
}
