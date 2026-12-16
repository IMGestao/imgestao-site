import {useState} from "react";
import {Link} from "react-router-dom";
import SiteHeader from "../../shared/layout/SiteHeader";
import SiteFooter from "../../shared/layout/SiteFooter";
import SeoHead from "../../shared/seo/SeoHead";
import {getObservatorioSeo} from "../../shared/seo/seoConfig";
import PeriodFilter from "./PeriodFilter";
import MarketCoverage from "./MarketCoverage";
import {formatMonth} from "./periodFormat";
import {countryName,validateMarket,marketMetrics} from "./marketMetrics";
import snapshot from "./market-edition.json";
import "./beta04.css";

const fmt=n=>new Intl.NumberFormat("pt-BR").format(n);
const approved=validateMarket(snapshot);
const months=approved?snapshot.months:snapshot.plannedMonths;
const countries=[...new Set(snapshot.sources.map(s=>s.country).filter(Boolean))].sort((a,b)=>countryName(a).localeCompare(countryName(b),"pt-BR"));
function Ranking({title,id,items,onSelect,selected}){
  const [expanded,setExpanded]=useState(false);
  const max=Math.max(1,...items.map(i=>i.count??0));
  return <section className="beta04-panel market-ranking" id={id}><h2>{title}</h2>
    {!approved&&<p className="beta04-muted">Catálogo previsto. Incidências aguardam validação.</p>}
    {!items.length?<p>Sem itens no recorte.</p>:<div className="beta04-bars">{items.slice(0,expanded?items.length:8).map(item=><button type="button" key={item.id} aria-pressed={selected===item.id} onClick={()=>onSelect(selected===item.id?"":item.id)}><span>{item.name}</span><div><i style={{width:((item.count??0)/max*100)+"%",background:"#438ecb"}}/></div><strong>{item.count==null?"Sem dados":fmt(item.count)}</strong></button>)}</div>}
    {items.length>8&&<button className="beta04-reset" type="button" aria-expanded={expanded} onClick={()=>setExpanded(v=>!v)}>{expanded?"Mostrar menos":"Visualizar todos ("+items.length+")"}</button>}
  </section>;
}
export default function MarketDashboard(){
  const [country,setCountry]=useState(""),[source,setSource]=useState(""),[theme,setTheme]=useState("");
  const [start,setStart]=useState(0),[end,setEnd]=useState(months.length-1),[reset,setReset]=useState(0);
  const eligible=snapshot.sources.filter(s=>!country||s.country===country);
  const changeCountry=v=>{setCountry(v);if(source&&!snapshot.sources.some(s=>s.id===source&&(!v||s.country===v)))setSource("")};
  const clear=()=>{setCountry("");setSource("");setTheme("");setStart(0);setEnd(months.length-1);setReset(v=>v+1)};
  const result=marketMetrics(snapshot,{country,source,theme,start:months[start],end:months[end]});
  const themeRows=result?result.byTheme:snapshot.themes.filter(t=>!theme||theme===t.id);
  const countryRows=result?result.byCountry:countries.filter(c=>(!country||country===c)&&(!source||eligible.some(s=>s.id===source&&s.country===c))).map(id=>({id,name:countryName(id)}));
  const sourceRows=(result?result.bySource:eligible.filter(s=>!source||s.id===source)).map(s=>({...s,name:s.name+" · "+countryName(s.country)}));
  const max=Math.max(1,...(result?.monthly||[]).map(r=>r.count));
  const hasData=result?.total!=null;
  const cards=[[theme?"Incidências do tema":"Publicações observadas",result?.total],["Países com notícias",hasData?result.byCountry.filter(s=>s.id&&s.count>0).length:null],["Veículos com notícias",hasData?result.bySource.filter(s=>s.count>0).length:null],["Temas com incidência",hasData?result.byTheme.filter(s=>s.count>0).length:null]];
  return <div className="rd-page obs-page"><SeoHead config={getObservatorioSeo()}/><SiteHeader/>
    <main className="obs beta04 market-dashboard"><div className="beta04-shell">
      <nav className="obs-crumb" aria-label="Caminho de navegação"><Link to="/">Início</Link><span>/</span><Link to="/insights">Insights</Link><span>/</span><Link to="/observatorio/">Observatório IM</Link><span>/</span><span aria-current="page">Informações de mercado</span></nav>
      <div className="beta04-heading"><div><p className="beta04-kicker">IM Knowledge Hub · Mercado · Beta experimental</p><h1>Observatório IM</h1><p>Inteligência de mercado e tendências</p></div><nav className="beta04-nav" aria-label="Modos de exploração"><Link to="/observatorio/">Exploração acadêmica</Link><Link to="/observatorio/?dados=mercado" aria-current="page">Informações de mercado</Link><Link to="/observatorio/?dados=piloto">Piloto estratégico</Link></nav></div>
      <div className="beta04-layout"><aside className="beta04-filters"><details open><summary>Filtros de exploração</summary><p className="beta04-muted">Informações de Mercado · Imprensa</p>
          <div><label htmlFor="market-country">País de origem do veículo</label><select id="market-country" value={country} onChange={e=>changeCountry(e.target.value)}><option value="">Todos os países</option>{countries.map(c=><option value={c} key={c}>{countryName(c)}</option>)}</select>
          <label htmlFor="market-source">Veículo de comunicação</label><select id="market-source" value={source} onChange={e=>setSource(e.target.value)}><option value="">Todos os veículos</option>{eligible.map(s=><option value={s.id} key={s.id}>{s.name}</option>)}</select></div>
          <PeriodFilter key={reset} months={months} start={start} end={end} onStart={setStart} onEnd={setEnd}/>
          <div><label htmlFor="market-theme">Tema</label><select id="market-theme" value={theme} onChange={e=>setTheme(e.target.value)}><option value="">Todos os temas</option>{snapshot.themes.map(t=><option value={t.id} key={t.id}>{t.name}</option>)}</select></div>
          <button type="button" className="beta04-reset" onClick={clear}>Limpar filtros</button><p className="beta04-muted">O país representa a origem editorial cadastrada do veículo, não o local do acontecimento.</p>
        </details></aside><div className="beta04-content">
          {!approved&&<section className="beta04-panel market-status" role="status"><h2>Base de mercado em preparação</h2><p>A coleta piloto de 1º de novembro de 2026 confirmou registros de sete dos 15 veículos no GAL. Os indicadores temáticos e mensais aguardam a classificação e a consolidação dos recortes observados. Enquanto isso, permanecem como “Sem dados”.</p><p className="beta04-muted">O catálogo informa o país da editora ou da direção editorial quando há evidência institucional. <a href={snapshot.source}>Consultar diagnóstico técnico</a>.</p></section>}
          {approved&&result&&<section className="beta04-panel market-status" role="status"><h2>Cobertura observada no recorte</h2><p>{result.coverage.observedSourceDays} de {result.coverage.expectedSourceDays} dias-veículo consultados com dados elegíveis; {result.coverage.observedSourceMonths} de {result.coverage.expectedSourceMonths} recortes veículo-mês observados. {snapshot.dateBasis==="gal_index_date"?"Data registrada no GAL (pode ser publicação ou detecção).":"Data de publicação confirmada."} Os indicadores representam somente as fontes observadas.</p></section>}
          <div className="beta04-kpis" aria-live="polite">{cards.map(([label,value],i)=><article key={label}><span>{label}</span><strong id={"market-kpi-"+i}>{value==null?"Sem dados":fmt(value)}</strong><small>{formatMonth(months[start])} a {formatMonth(months[end])}{!approved?" · previsto":""}</small></article>)}</div>
          <nav className="beta04-trail" aria-label="Índice de mercado"><a href="#market-themes">Temas</a><a href="#market-countries">Países</a><a href="#market-sources">Veículos</a><a href="#market-coverage">Cobertura</a><a href="#market-evolution">Evolução mensal</a><a href="#market-references">Notícias</a></nav>
          <div className="beta04-visuals"><Ranking title="Temas em destaque" id="market-themes" items={themeRows} onSelect={setTheme} selected={theme}/><Ranking title="Países dos veículos" id="market-countries" items={countryRows} onSelect={changeCountry} selected={country}/></div>
          <Ranking title="Veículos de comunicação" id="market-sources" items={sourceRows} onSelect={setSource} selected={source}/>
          <MarketCoverage sources={snapshot.sources} validatedMonths={approved ? snapshot.months : []} />
          <section className="beta04-panel" id="market-evolution"><h2>Evolução mensal</h2>{result?<div className="beta04-chart" role="img" aria-label="Notícias por mês">{result.monthly.map(row=><div key={row.month}><span>{row.count==null?"Sem dados":fmt(row.count)}</span><i style={{height:row.count==null?"0%":Math.max(2,row.count/max*100)+"%",background:"#438ecb"}}/><small>{formatMonth(row.month)}</small></div>)}</div>:<p className="beta04-muted">Série temporal indisponível. Não há contagens mensais validadas.</p>}</section>
          <section className="beta04-panel" id="market-references"><h2>Notícias e referências</h2>{result?.references.length?<ul className="beta04-publications">{result.references.slice(0,50).map(ref=><li key={ref.id}><span>{formatMonth(ref.month)} · {snapshot.sources.find(s=>s.id===ref.source)?.name}</span><a href={ref.url} target="_blank" rel="noopener noreferrer">{ref.title}</a></li>)}</ul>:<p className="beta04-muted">{approved?"Sem referências publicáveis no recorte.":"Referências serão disponibilizadas após validação de origem, metadados e direitos."}</p>}</section>
          <section className="beta04-panel beta04-method"><h2>Metodologia e cobertura</h2><p>O Observatório monitora publicações nas fontes indexadas, não acontecimentos únicos nem toda a produção editorial. Cada publicação é contada por veículo, removendo apenas repetições técnicas de URL. Republicações em veículos diferentes contam separadamente. Uma publicação pode gerar uma incidência em cada tema atribuído; a soma das incidências pode superar o total de publicações. Os temas do piloto são exploratórios.</p><p>Período inicial previsto: novembro de 2026. A data registrada pelo GAL pode representar publicação ou detecção. Ausência no índice não comprova ausência de publicações, e falhas de coleta não são zeros. A base acadêmica permanece independente.</p></section>
        </div></div></div></main><SiteFooter/></div>;
}
