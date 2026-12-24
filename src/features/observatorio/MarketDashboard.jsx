import ContextualReview from "./ContextualReview";
import {useEffect,useState} from "react";
import {Link,useLocation,useSearchParams} from "react-router-dom";
import edition from "./market-weekly-summary.json";
import cube from "./market-weekly-cube.json";
import geographyAudit from "./market-geography-audit.json";
import origins from "./market-weekly-origins.json";
import subjectOrigins from "./market-weekly-subject-origins.json";
import PublisherMap from "./PublisherMap";
import CalendarMarket from "./CalendarMarket";
import historyData from "./afp-display.json";
import {readEdition,seriesFor} from "./afpMetrics";
import {validateCube,validateRegions,validateSubjectRegions,validateGeographyAudit,projectCube,emptyWeekFilters,relevanceLabels} from "./marketWeeklyMetrics";
import {topics} from "./topics";
import PeriodFilter from "./PeriodFilter";
import AfpReferences from "./AfpReferences";
import OtherMarketNews from "./OtherMarketNews";
import {formatMonth} from "./periodFormat";
import "./beta04.css";
import "./afp.css";
import "./publisher-map.css";

const format=count=>count.toLocaleString("pt-BR");
const percent=(count,total)=>total?(count/total).toLocaleString("pt-BR",{style:"percent",maximumFractionDigits:2}):"Indisponível";
const history=readEdition(historyData,topics);

function HistoricalCoverage(){
  const [params]=useSearchParams();
  const expanded=params.get("historico")==="outras";
  useEffect(()=>{
    if(!expanded)return;
    const frame=requestAnimationFrame(()=>document.getElementById("history-other-news")?.scrollIntoView({block:"start"}));
    return ()=>cancelAnimationFrame(frame);
  },[expanded]);
  const [start,setStart]=useState(0),[end,setEnd]=useState(11),[channel,setChannel]=useState("all"),[topic,setTopic]=useState("all");
  const rows=seriesFor(history,start,end,channel),sum=key=>rows.reduce((n,r)=>n+r[key],0);
  const total=sum("urls"),matches=sum("matches");
  const expected=topic==="all"?matches:rows.reduce((n,r)=>n+r.counts[topics.findIndex(t=>t.id===topic)],0);
  return <section className="beta04-panel" id="market-history" aria-labelledby="market-history-title">
      <Link to="/observatorio/?dados=mercado">Voltar à edição semanal</Link>
      <h2 id="market-history-title">Histórico de notícias da AFP</h2>
      <p className="beta04-muted">De dezembro de 2025 a novembro de 2026</p>
      <p className="beta04-muted">Recorte histórico de publicações com crédito ou domínio da Agence France-Presse, uma das agências monitoradas. Os períodos se sobrepõem à edição semanal. A união por URL ainda não foi reconciliada: não somamos estes registros ao total semanal. As demais agências ainda não têm cobertura anual consolidada.</p>
      <div className="afp-reference-filters">
        <label>Canal observado<select id="history-channel" value={channel} onChange={e=>setChannel(e.target.value)}><option value="all">Todos</option><option value="0">Domínios próprios</option><option value="1">Crédito em outros veículos</option></select></label>
        <label>Tema candidato<select id="history-theme" value={topic} onChange={e=>setTopic(e.target.value)}><option value="all">Todos os temas</option>{topics.map(t=><option value={t.id} key={t.id}>{t.name}</option>)}</select></label>
        <button className="afp-more" type="button" onClick={()=>{setStart(0);setEnd(11);setChannel("all");setTopic("all")}}>Limpar filtros históricos</button>
      </div>
      <PeriodFilter showPresets={false} months={history.months} start={start} end={end} onStart={setStart} onEnd={setEnd}/>
      <div className="beta04-kpis">
        <article><span>URLs observadas no histórico</span><strong id="history-total">{format(total)}</strong></article>
        <article><span>Correspondências lexicais</span><strong id="history-matches">{format(matches)}</strong><small>Não validadas semanticamente</small></article>
      </div>
      <div className="afp-table"><table><thead><tr><th scope="col">Mês observado</th><th scope="col">URLs</th><th scope="col">Correspondências</th></tr></thead><tbody>{rows.map(r=><tr key={r.month}><th scope="row">{formatMonth(r.month)}</th><td>{format(r.urls)}</td><td>{format(r.matches)}</td></tr>)}</tbody></table></div>
      <AfpReferences key={[start,end,channel,topic].join("|")} id="history-references" title="Referências históricas recuperadas" edition={history} expected={expected} filters={{start:history.months[start],end:history.months[end],channel,topic:topic==="all"?null:topic}}/>
      <OtherMarketNews edition={history} start={start} end={end} channel={channel} id="history-other-news" expanded={expanded}/>
  </section>;
}

export default function MarketDashboard(){
  const [filters,setFilters]=useState({...emptyWeekFilters});
  const [geographyMode,setGeographyMode]=useState("subject");
  const [params]=useSearchParams();
  const {hash}=useLocation();
  if(params.get("revisao")==="1")return <ContextualReview/>;
  if(params.get("edicao")==="2026")return <CalendarMarket/>;
  if(params.has("historico")||["#market-history","#history-references","#history-other-news"].includes(hash)){
    return <div className="afp"><HistoricalCoverage/></div>;
  }
  if(!validateCube(cube,edition,topics))return <section className="beta04-panel" role="alert">Edição de mercado indisponível: falha de reconciliação dos indicadores.</section>;
  const editorial=validateRegions(origins,cube)?origins:null;
  const geo=geographyMode==="subject"?(validateSubjectRegions(subjectOrigins,cube)?subjectOrigins:null):editorial;
  const selected=projectCube(cube,edition,filters,geo);
  const agencyOptions=[...edition.agencies].sort((a,b)=>a.name.localeCompare(b.name,"pt-BR",{sensitivity:"base"}));
  const change=(dimension,key)=>setFilters(old=>({...old,[dimension]:key}));
  const categoryScope=filters.category==="all"?selected:projectCube(cube,edition,{...filters,category:"all"},geo);
  const categoryColors=["#438ecb","#c89a52","#35a889","#8b78bb","#668ea2"];
  const categoryRanking=edition.categories.map((category,index)=>({
    ...category,count:categoryScope.category[category.label],color:categoryColors[index%categoryColors.length],
  })).sort((a,b)=>b.count-a.count||a.name.localeCompare(b.name,"pt-BR"));
  const toggleCategory=label=>change("category",filters.category===label?"all":label);
  return <div className="market-dashboard afp beta04-layout">
    <aside className="beta04-filters" id="market-explore" aria-labelledby="market-filters-title">
      <details open>
        <summary id="market-filters-title">Filtros de exploração</summary>
        <div className="market-filter-fields">
          <div>
            <label htmlFor="market-agency">Agência</label>
            <select id="market-agency" value={filters.agency} onChange={e=>change("agency",e.target.value)}>
              <button type="button"><selectedcontent /></button>
              <option value="all">Todas</option>
              {agencyOptions.map(({id,name})=><option key={id} value={id}>
                {id==="dpa"?<span>dpa (<em>Deutsche Presse-Agentur</em>)</span>:name}
              </option>)}
            </select>
          </div>
          <div>
            <label htmlFor="market-category">Assunto IPTC</label>
            <select id="market-category" value={filters.category} onChange={e=>change("category",e.target.value)}><option value="all">Todos</option>{[...edition.categories].sort((a,b)=>a.name.localeCompare(b.name,"pt-BR")).map(r=><option key={r.label} value={r.label}>{r.name}</option>)}</select>
          </div>
          <div>
            <label htmlFor="market-day">Dia observado</label>
            <select id="market-day" value={filters.day} onChange={e=>change("day",e.target.value)}><option value="all">Toda a semana</option>{edition.daily.map(r=><option key={r.date} value={r.date}>{r.date.split("-").reverse().join("/")}</option>)}</select>
          </div>
          <div>
            <label htmlFor="market-status">Aderência à IM</label>
            <select id="market-status" value={filters.status} onChange={e=>change("status",e.target.value)}><option value="all">Todas as situações</option>{Object.entries(relevanceLabels).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select>
          </div>
        </div>
        <button className="beta04-reset" type="button" onClick={()=>setFilters({...emptyWeekFilters})}>Limpar filtros</button>
      </details>
      <Link className="history-shortcut" to="/observatorio/?dados=mercado&revisao=1">Consultar revisão das classificações</Link>
      <Link className="history-shortcut" to="/observatorio/?dados=mercado&edicao=2026">Explorar notícias de 2026</Link>
      <Link className="history-shortcut" to="/observatorio/?dados=mercado&historico=afp">Consultar histórico da AFP</Link>
    </aside>
    <div className="beta04-content">
      {geo?<PublisherMap key={geographyMode} mode={geographyMode} onMode={mode=>{setGeographyMode(mode);setFilters(old=>({...old,region:null}))}} evidence={geo.evidence} audit={validateGeographyAudit(geographyAudit,editorial,cube)?geographyAudit:null} counts={selected.regions} period={edition.period} region={filters.region}
        filters={filters} cube={cube} edition={edition} geo={geo} onSelect={code=>change("region",code)}/>:<p role="alert">Origem geográfica indisponível para esta edição.</p>}
      {selected.total===0&&<p className="beta04-muted" role="status">Nenhum registro observado para essa combinação.</p>}
      <section id="market-categories" className="beta04-panel" aria-labelledby="market-map-title">
        <h2 id="market-map-title">Mapa de assuntos de mercado</h2>
        <p className="beta04-muted">Distribuição pelo assunto principal na classificação preliminar IPTC. Base de comparação de {format(categoryScope.total)} notícias após os filtros de agência, região, dia e aderência à IM.</p>
        <div className="beta04-map market-topic-map">
          {categoryRanking.map(category=><button type="button" key={category.label} aria-pressed={filters.category===category.label}
            style={{"--tile":category.color}} onClick={()=>toggleCategory(category.label)}>
            <span>{category.name}</span><strong>{format(category.count)}</strong><small>{percent(category.count,categoryScope.total)}</small>
          </button>)}
        </div>
      </section>
    </div>
  </div>;
}
