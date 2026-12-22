import {useEffect,useState} from "react";
import {Link,useSearchParams} from "react-router-dom";
import edition from "./market-weekly-summary.json";
import cube from "./market-weekly-cube.json";
import historyData from "./afp-display.json";
import {readEdition,seriesFor} from "./afpMetrics";
import {validateCube,projectCube,emptyWeekFilters,relevanceLabels} from "./marketWeeklyMetrics";
import {topics,axes} from "./topics";
import PeriodFilter from "./PeriodFilter";
import AfpReferences from "./AfpReferences";
import OtherMarketNews from "./OtherMarketNews";
import {formatMonth} from "./periodFormat";
import "./beta04.css";
import "./afp.css";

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
  return <section className="beta04-panel" id="market-history">
    <details open={expanded}>
      <summary><strong>Cobertura histórica disponível</strong> · dezembro/2025 a novembro/2026</summary>
      <p className="beta04-muted">Recorte histórico de publicações com crédito ou domínio da Agence France-Presse, uma das agências monitoradas. Os períodos se sobrepõem à edição semanal. A união por URL ainda não foi reconciliada: não somamos estes registros ao total semanal. As demais agências ainda não têm cobertura anual consolidada.</p>
      <div className="afp-reference-filters">
        <label>Canal observado<select id="history-channel" value={channel} onChange={e=>setChannel(e.target.value)}><option value="all">Todos</option><option value="0">Domínios próprios</option><option value="1">Crédito em outros veículos</option></select></label>
        <label>Tema candidato<select id="history-theme" value={topic} onChange={e=>setTopic(e.target.value)}><option value="all">Todos os temas</option>{topics.map(t=><option value={t.id} key={t.id}>{t.name}</option>)}</select></label>
        <button className="afp-more" type="button" onClick={()=>{setStart(0);setEnd(11);setChannel("all");setTopic("all")}}>Limpar filtros históricos</button>
      </div>
      <PeriodFilter months={history.months} start={start} end={end} onStart={setStart} onEnd={setEnd}/>
      <div className="beta04-kpis">
        <article><span>URLs observadas no histórico</span><strong id="history-total">{format(total)}</strong></article>
        <article><span>Correspondências lexicais</span><strong id="history-matches">{format(matches)}</strong><small>Não validadas semanticamente</small></article>
      </div>
      <div className="afp-table"><table><thead><tr><th scope="col">Mês observado</th><th scope="col">URLs</th><th scope="col">Correspondências</th></tr></thead><tbody>{rows.map(r=><tr key={r.month}><th scope="row">{formatMonth(r.month)}</th><td>{format(r.urls)}</td><td>{format(r.matches)}</td></tr>)}</tbody></table></div>
      <AfpReferences key={[start,end,channel,topic].join("|")} id="history-references" title="Referências históricas recuperadas" edition={history} expected={expected} filters={{start:history.months[start],end:history.months[end],channel,topic:topic==="all"?null:topic}}/>
      <OtherMarketNews edition={history} start={start} end={end} channel={channel} id="history-other-news" expanded={expanded}/>
    </details>
  </section>;
}

export default function MarketDashboard(){
  const [filters,setFilters]=useState({...emptyWeekFilters});
  if(!validateCube(cube,edition,topics))return <section className="beta04-panel" role="alert">Edição de mercado indisponível: falha de reconciliação dos indicadores.</section>;
  const selected=projectCube(cube,edition,filters);
  const change=(dimension,key)=>setFilters(old=>({...old,[dimension]:key}));
  const categoryScope=filters.category==="all"?selected:projectCube(cube,edition,{...filters,category:"all"});
  const categoryColors=["#438ecb","#c89a52","#35a889","#8b78bb","#668ea2"];
  const categoryRanking=edition.categories.map((category,index)=>({
    ...category,count:categoryScope.category[category.label],color:categoryColors[index%categoryColors.length],
  })).sort((a,b)=>b.count-a.count||a.name.localeCompare(b.name,"pt-BR"));
  const chartMax=Math.max(1,...categoryRanking.map(category=>category.count));
  const toggleCategory=label=>change("category",filters.category===label?"all":label);
  const rows=(values,dimension,idKey,nameKey)=>values.map(r=>{
    const value=r[idKey],count=selected[dimension][value];
    return <tr key={value}><th scope="row"><button type="button" className="market-drill-button" aria-pressed={filters[dimension]===value} onClick={()=>change(dimension,filters[dimension]===value?"all":value)}>{r[nameKey]}</button></th><td>{format(count)}</td></tr>;
  });
  return <div className="market-dashboard afp">
    <div className="afp-heading"><h2>Notícias monitoradas</h2><p>{edition.period} · GDELT</p></div>
    <div className="beta04-kpis">
      <article><span>Registros observados</span><strong id="market-kpi-0">{format(edition.total)}</strong><small>Edição semanal multiagência</small></article>
      <article><span>Agências</span><strong>{edition.agencies.length}</strong></article>
      <article><span>Assuntos identificados</span><strong>{edition.categories.length}</strong><small>IPTC · classificação preliminar</small></article>
    </div>
    <section className="beta04-panel" id="market-explore">
      <h2>Explorar o universo monitorado</h2>
      <div className="afp-reference-filters">
        <label>Agência<select id="market-agency" value={filters.agency} onChange={e=>change("agency",e.target.value)}><option value="all">Todas</option>{edition.agencies.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}</select></label>
        <label>Assunto IPTC<select id="market-category" value={filters.category} onChange={e=>change("category",e.target.value)}><option value="all">Todos</option>{[...edition.categories].sort((a,b)=>a.name.localeCompare(b.name,"pt-BR")).map(r=><option key={r.label} value={r.label}>{r.name}</option>)}</select></label>
        <label>Dia observado<select id="market-day" value={filters.day} onChange={e=>change("day",e.target.value)}><option value="all">Toda a semana</option>{edition.daily.map(r=><option key={r.date} value={r.date}>{r.date.split("-").reverse().join("/")}</option>)}</select></label>
        <label>Aderência à IM<select id="market-status" value={filters.status} onChange={e=>change("status",e.target.value)}><option value="all">Todas as situações</option>{Object.entries(relevanceLabels).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
        <button className="afp-more" type="button" onClick={()=>setFilters({...emptyWeekFilters})}>Limpar recorte semanal</button>
      </div>
      <div className="market-selection" aria-live="polite">
        <p>Notícias no recorte selecionado</p>
        <strong id="market-selected-total">{format(selected.total)}</strong>
        <span> · {percent(selected.total,edition.total)} do universo semanal</span>
      </div>
      {selected.total===0&&<p className="beta04-muted">Nenhum registro observado para essa combinação.</p>}
      <p className="beta04-muted">Os filtros podem ser combinados. As tabelas refletem o recorte selecionado. O mapa e as barras mantêm visíveis as alternativas de assunto. Uma publicação atribuída a mais de uma agência conta uma única vez no universo. A lista individual semanal aguarda aprovação para exibição.</p>
    </section>
    <section className="beta04-panel" id="market-agencies">
      <h2>Notícias por agência</h2>
      <div className="afp-table"><table><thead><tr><th scope="col">Agência</th><th scope="col">Registros</th></tr></thead><tbody>{rows([...edition.agencies].sort((a,b)=>b.count-a.count),"agency","id","name")}</tbody></table></div>
    </section>
    <div className="beta04-visuals" id="market-categories">
      <section className="beta04-panel" aria-labelledby="market-map-title">
        <h2 id="market-map-title">Mapa de assuntos de mercado</h2>
        <p className="beta04-muted">Distribuição pelo assunto principal na classificação preliminar IPTC. Os percentuais usam as {format(categoryScope.total)} notícias que atendem aos filtros de agência, dia e aderência à IM.</p>
        <div className="beta04-map market-topic-map">
          {categoryRanking.map(category=><button type="button" key={category.label} aria-pressed={filters.category===category.label}
            style={{"--tile":category.color}} onClick={()=>toggleCategory(category.label)}>
            <span>{category.name}</span><strong>{format(category.count)}</strong><small>{percent(category.count,categoryScope.total)}</small>
          </button>)}
        </div>
      </section>
      <section className="beta04-panel market-ranking" aria-labelledby="market-ranking-title">
        <h2 id="market-ranking-title">Participação por assunto</h2>
        <div className="beta04-bars">
          {categoryRanking.map(category=><button type="button" key={category.label} aria-pressed={filters.category===category.label}
            onClick={()=>toggleCategory(category.label)}>
            <span>{category.name}</span><div aria-hidden="true"><i style={{width:(category.count/chartMax*100)+"%",background:category.color}}/></div>
            <strong>{format(category.count)}</strong>
          </button>)}
        </div>
      </section>
    </div>
    <section className="beta04-panel" id="market-days">
      <h2>Evolução diária</h2>
      <div className="afp-table"><table><thead><tr><th scope="col">Dia de observação</th><th scope="col">Registros</th></tr></thead><tbody>{rows(edition.daily.map(r=>({...r,name:r.date.split("-").reverse().join("/")})),"day","date","name")}</tbody></table></div>
    </section>
    <section className="beta04-panel" id="market-references">
      <h2>Relevância para a IM</h2>
      <p className="beta04-muted">Edição semanal completa, independentemente dos filtros acima. Candidaturas estratégicas preliminares. {format(edition.relevance.strategic_candidate)} notícias com {format(Object.values(edition.candidates).reduce((a,b)=>a+b,0))} incidências nos 19 temas.</p>
      <div className="afp-axes">{axes.map((axis,i)=><Link key={axis} to={"/observatorio/temas/?origem=mercado&eixo="+["estrategia-e-execucao","governanca-e-gestao","transformacao-organizacional-e-digital"][i]} className="afp-more">{axis} · {format(topics.filter(t=>t.axis===i).reduce((sum,t)=>sum+edition.candidates[t.id],0))} incidências</Link>)}</div>
      <p><Link to="/observatorio/temas/?origem=mercado">Abrir os 19 temas estratégicos</Link></p>
    </section>
    <section className="beta04-panel" id="market-other-news">
      <details>
        <summary><strong>Outras notícias</strong> · {format(edition.references.residualCount)} registros fora do grupo candidato</summary>
        <p className="beta04-muted">Grupo complementar na edição semanal inteira, não é um quarto eixo nem um vigésimo tema. A tabela abaixo segue o recorte selecionado. Sem candidato não significa irrelevância comprovada; revisão permanece em aberto.</p>
        <div className="afp-table"><table><thead><tr><th scope="col">Situação</th><th scope="col">Registros</th></tr></thead><tbody>{rows(Object.entries(relevanceLabels).map(([id,name])=>({id,name,count:edition.relevance[id]})),"status","id","name")}</tbody></table></div>
        <p className="beta04-muted">A projeção individual de {format(edition.references.residualCount)} referências foi reconciliada e permanece privada. Os links serão liberados após validação para exibição.</p>
      </details>
    </section>
    <a className="history-shortcut" href="/observatorio/?dados=mercado&historico=outras#history-other-news">Explorar as 102.150 outras notícias do histórico anual</a>
    <HistoricalCoverage/>
    <section className="beta04-panel" id="market-editorial-references" aria-labelledby="market-editorial-heading">
      <h2 id="market-editorial-heading">Referências editoriais</h2>
      <p><a href="https://www.estadao.com.br/educacao/blog-fundacao-vanzolini/workflows-o-que-sao-e-como-estruturar-fluxos-de-trabalho/" target="_blank" rel="noopener noreferrer">Workflows: o que são e como estruturar fluxos de trabalho</a></p>
      <p className="beta04-muted">Estadão · Blog Fundação Vanzolini · Governança e gestão · Gestão de Processos</p>
      <p className="beta04-muted">Seleção manual, fora dos indicadores.</p>
    </section>
    <details className="beta04-panel"><summary>Fonte e critérios de contagem</summary><p>GDELT · cobertura observada nas fontes monitoradas, não produção editorial integral. Cada URL observada em um veículo pode representar uma publicação distinta. O consolidado semanal reconcilia URLs distintas nas sete partições diárias; não infere união com o histórico anual.</p><p><a href={edition.source} target="_blank" rel="noopener noreferrer">Execução de consolidação semanal</a> · <a href={edition.references.source} target="_blank" rel="noopener noreferrer">Reconciliação dos grupos residuais</a> · <a href={cube.source} target="_blank" rel="noopener noreferrer">Cruzamentos verificados</a></p></details>
  </div>;
}
