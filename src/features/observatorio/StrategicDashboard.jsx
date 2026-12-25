import marketEdition from "./market-weekly-summary.json";
import {useState} from "react";
import {Link,useSearchParams} from "react-router-dom";
import {publicacoes} from "../insights/data/publicacoes";
import {axes,topics} from "./topics";
import edition from "./strategic-academic-edition.json";
import summary from "./beta04-summary.json";
import {validateStrategicMonthly,strategicPeriod,total} from "./strategicMetrics";
import {validateWeekly} from "./marketWeeklyMetrics";
import monthly from "./strategic-academic-monthly.json";
import PeriodFilter from "./PeriodFilter";
import AcademicEditionCoverage from "./AcademicEditionCoverage";
import {formatMonth} from "./periodFormat";
const format=n=>n==null?"Sem dados":n.toLocaleString("pt-BR");
const percent=(n,d)=>n!=null&&d?((n/d)*100).toLocaleString("pt-BR",{minimumFractionDigits:1,maximumFractionDigits:1})+"%":"Indisp.";
const axisSlugs=["estrategia-e-execucao","governanca-e-gestao","transformacao-organizacional-e-digital"];
const originLabels={all:"Todas as origens",academic:"Conhecimento Acadêmico",market:"Informações de Mercado"};
const monthlyReady=validateStrategicMonthly(monthly,edition,summary,topics);
const marketReady=validateWeekly(marketEdition,topics);

export default function StrategicDashboard(){
  const [params]=useSearchParams();
  const axis=axisSlugs.indexOf(params.get("eixo"));
  const [origin,setOrigin]=useState(params.get("origem")==="mercado"?"market":"all"),[order,setOrder]=useState("count"),[chosen,setChosen]=useState("TOP-013");
  const [start,setStart]=useState(0),[end,setEnd]=useState(summary.months.length-1);
  const joint=origin==="all";
  const entries=strategicPeriod(edition,summary,topics,monthly,start,end).map(row=>({...row,market:marketReady?marketEdition.candidates[row.topic.id]:null}));
  const periodLabel=formatMonth(summary.months[start])+" a "+formatMonth(summary.months[end]);
  const filtered=entries.filter(r=>axis<0||r.topic.axis===axis);
  const rankOrigin=joint?(order==="market"?"market":"academic"):origin;
  const rows=[...filtered].sort((a,b)=>(order==="name"?0:(b[rankOrigin]??-1)-(a[rankOrigin]??-1))||a.topic.name.localeCompare(b.topic.name,"pt-BR"));
  const selected=rows.find(row=>row.topic.id===chosen)||rows[0],topic=selected.topic;
  const columns=joint?["academic","market"]:[origin];
  const totals=Object.fromEntries(["academic","market"].map(k=>[k,total(entries,k)]));
  const maxima=Object.fromEntries(columns.map(k=>[k,Math.max(1,...rows.map(r=>r[k]??0))]));
  const article=publicacoes.find(a=>a.slug===topic.slug);
  const changeOrigin=value=>{
    setOrigin(value);setOrder("count");
    if(value==="all"||!monthlyReady){setStart(0);setEnd(summary.months.length-1)}
  };
  return <section className="obs-strategic" aria-label="Análise dos temas estratégicos">
    <div className="beta04-kpis obs-strategy-kpis" aria-live="polite">
      <article><span>Temas estratégicos</span><strong>19</strong><small>3 eixos</small></article>
      <article><span>{joint?"Incidências de origens distintas":"Incidências no recorte"}</span><strong id="strategy-total">{joint?"Não somadas":format(total(filtered,origin))}</strong><small>{joint?"Períodos e cobertura diferentes":origin==="academic"?"Classificação candidata":"Edição semanal"}</small></article>
      <article><span>Incidências acadêmicas</span><strong id="strategy-academic-total">{origin==="market"?"—":format(total(filtered,"academic"))}</strong><small>{periodLabel}</small></article>
      <article><span>Incidências de mercado</span><strong id="strategy-market-total">{origin==="academic"?"—":format(total(filtered,"market"))}</strong><small>{marketEdition.period}</small></article>
    </div>
    <nav className="obs-axis-nav" aria-label="Explorar por eixo estratégico">
      {["Todos os eixos",...axes].map((name,position)=>{
        const i=position-1,subset=entries.filter(r=>i<0||r.topic.axis===i);
        return <Link key={name} to={"/observatorio/temas/?"+new URLSearchParams({...(i<0?{}:{eixo:axisSlugs[i]}),...(origin==="market"?{origem:"mercado"}:{})})} aria-current={axis===i?"page":undefined} style={{"--axis-color":i<0?"#d2b078":["#91c7fa","#78d9c3","#cab4f7"][i]}}>
          <small>{i<0?"19 temas":"Eixo 0"+position+" · "+topics.filter(t=>t.axis===i).length+" temas"}</small><strong>{name}</strong>
          {joint?<span className="strategy-axis-origins"><span>Acad. {format(total(subset,"academic"))}</span><span>Mercado {format(total(subset,"market"))}</span></span>:<span>{format(total(subset,origin))} incidências</span>}
        </Link>;
      })}
    </nav>
    <section className="obs-inline-filters" aria-label="Filtros dos temas estratégicos">
      <div className="obs-inline-filter"><span>Origem</span><div className="obs-chip-group" role="group" aria-label="Origem das informações">{Object.entries(originLabels).map(([value,name])=><button type="button" key={value} aria-pressed={origin===value} onClick={()=>changeOrigin(value)}>{name}</button>)}</div></div>
      {(monthlyReady&&origin==="academic")?<div className="obs-strategy-period"><PeriodFilter compact months={summary.months} start={start} end={end} onStart={setStart} onEnd={setEnd}/></div>:<span className="beta04-muted">{origin==="market"?marketEdition.period:joint?"Períodos identificados por origem":periodLabel}</span>}
    </section>
    {joint&&<p id="strategy-periods-warning" className="beta04-muted">A visão conjunta apresenta as origens lado a lado, sem soma, percentual combinado ou comparação de intensidade: a edição acadêmica é anual e a de mercado é semanal.</p>}
    {origin!=="market"&&<><p className="beta04-muted">Classificação acadêmica ampliada — validação semântica pendente</p><AcademicEditionCoverage strategic/></>}
    {origin!=="academic"&&<p className="beta04-muted">Mercado: {marketEdition.period}. {marketReady?format(marketEdition.total)+" registros observados; incidências candidatas, não validadas.":"Edição indisponível."} As referências individuais aguardam validação para exibição.</p>}
    <div className="obs-layout">
      <section className="obs-leaderboard" aria-labelledby="obs-chart-title">
        <div className="obs-board-heading"><h2 id="obs-chart-title">Referências por tema</h2><p>Selecione um tema para explorar suas incidências.</p><div className="obs-subline">{rows.length} de 19 temas · {origin==="market"?"Edição semanal":"Classificação candidata"}</div></div>
        <div className="obs-legend-toolbar"><div className="obs-chart-legend">{columns.map(column=><span key={column}><i className={"obs-legend-dot "+column} aria-hidden="true"/>{originLabels[column]}</span>)}</div><label>Ordenar por: <select aria-label="Ordenar por" value={order} onChange={event=>setOrder(event.target.value)}><option value="count">{joint?"Incidências acadêmicas":"Incidências"}</option>{joint&&<option value="market">Incidências de mercado</option>}<option value="name">Nome do tema</option></select></label></div>
        <div className="obs-leaderboard-table">
          <div className="obs-leaderboard-head" aria-hidden="true"><span>Tema</span><span>{joint?"Acadêmico":"Incidências"}</span><span>{joint?"Mercado":"% do total"}</span><span>Variação em %</span></div>
          <div id="topic-bars" className="obs-leaderboard-rows">{rows.map(row=>{
            return <button key={row.topic.id} type="button" className="obs-leaderboard-row" aria-label={row.topic.name} aria-pressed={topic.id===row.topic.id} onClick={()=>setChosen(row.topic.id)}>
              <span className="obs-leaderboard-topic"><span>{row.topic.name}</span>{!joint&&<span className="obs-bar-track" aria-hidden="true"><span className={"obs-bar-fill "+origin} style={{width:((row[origin]??0)/maxima[origin]*100)+"%"}}/></span>}</span>
              <strong className="obs-leaderboard-number" data-origin={joint?"academic":origin}>{format(row[joint?"academic":origin])}</strong>
              <span className="obs-leaderboard-share" data-origin={joint?"market":undefined}>{joint?format(row.market):percent(row[origin],totals[origin])}</span><span className="obs-trend neutral">Indisp.</span>
            </button>;
          })}</div>
        </div>
        <div className="obs-board-footer"><p>{joint?"Cada coluna corresponde ao seu próprio período; a ordenação escolhe uma origem, e não uma soma.":"% do total: participação nas incidências candidatas dos 19 temas para a origem selecionada."} Uma publicação pode ter múltiplos temas. Variação temporal indisponível.</p></div>
      </section>
      <aside className="obs-detail" id="tema-detalhes" aria-labelledby="theme" aria-live="polite">
        <div className="obs-detail-kicker">TEMA SELECIONADO</div><div className="obs-detail-axis">{axes[topic.axis]}</div><h2 id="theme">{topic.name}</h2><p className="obs-detail-definition">{topic.definition}</p>
        <div className="obs-detail-highlight"><small>INCIDÊNCIAS CANDIDATAS</small>
          {joint?columns.map(k=><div key={k}><span>{originLabels[k]}</span><b>{format(selected[k])} · {percent(selected[k],totals[k])}</b></div>):<><strong>{format(selected[origin])}</strong><div><span>Participação no total</span><b>{percent(selected[origin],totals[origin])}</b></div></>}
        </div>
        {!joint&&<div className="obs-detail-origins">{columns.map(column=><div key={column}><span><i className={"obs-legend-dot "+column} aria-hidden="true"/>{originLabels[column]}</span><b>{format(selected[column])}</b></div>)}</div>}
        {article&&<div className="obs-reading"><small>LEITURA RELACIONADA</small><Link to={"/insights/"+article.slug}>{article.titulo}</Link></div>}
      </aside>
    </div>
    {origin!=="academic"&&<section className="beta04-panel" id="strategy-market-references">
      <h2>Referências de mercado</h2><p className="beta04-muted">Lista semanal pendente de validação para exibição. A exploração reúne também o histórico já disponível.</p>
      <Link to="/observatorio/?dados=mercado">Explorar o universo de mercado</Link>
      <p className="beta04-muted"><Link to="/observatorio/?dados=mercado#market-geography-review">Consultar a revisão da localização dos veículos</Link>. A revisão geográfica preserva as incidências temáticas.</p>
      {marketReady&&<p id="strategy-other-news">Outras notícias: {format(marketEdition.references.residualCount)} registros fora do grupo candidato, no universo semanal. Não se somam aos eixos.</p>}
    </section>}
    {(monthlyReady&&origin==="academic")&&<section className="beta04-panel obs-strategy-series"><h2>Evolução mensal das incidências candidatas</h2><p className="beta04-muted">{topic.name} · {periodLabel}</p><table><thead><tr><th scope="col">Mês</th><th scope="col">Incidências do tema</th><th scope="col">Publicações únicas na edição</th></tr></thead><tbody>{monthly.rows.slice(start,end+1).map(row=><tr key={row.month}><th scope="row">{formatMonth(row.month)}</th><td>{format(row.topics[topic.id])}</td><td>{format(row.works)}</td></tr>)}</tbody></table></section>}
  </section>;
}
