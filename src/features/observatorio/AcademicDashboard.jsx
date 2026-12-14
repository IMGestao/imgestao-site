import {useEffect,useMemo,useState} from "react";
import {Link} from "react-router-dom";
import SiteHeader from "../../shared/layout/SiteHeader";
import SiteFooter from "../../shared/layout/SiteFooter";
import SeoHead from "../../shared/seo/SeoHead";
import {getObservatorioSeo} from "../../shared/seo/seoConfig";
import summary from "./beta04-summary.json";
import annual from "./openalex-annual.json";
import catalog from "./institution-categories.json";
import InstitutionalRanking from "./InstitutionalRanking";
import institutionIndex from "./institution-filter-index.json";
import "./beta04.css";
import PeriodFilter from "./PeriodFilter";
import {formatMonth} from "./periodFormat";

const fmt=n=>new Intl.NumberFormat("pt-BR").format(n);
const percent=(n,d)=>d?(n/d*100).toLocaleString("pt-BR",{maximumFractionDigits:1})+"%":"—";
const names={exact:"Exatas",human:"Humanas",bio:"Biológicas e Saúde",unknown:"Sem temas",conflict:"Sem predominância"};
const colors={exact:"#438ecb",human:"#c89a52",bio:"#35a889",unknown:"#8594a1",conflict:"#b4c1cc"};
const base="/observatorio/beta04/";
const sum=(arr,first,last)=>arr.slice(first,last+1).reduce((a,b)=>a+b,0);
const normalize=s=>s.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();

// A keyed instance owns the request and state for exactly one topic.
function PublicationReferences({topicId,fieldId,institution,start,end}){
  const [samples,setSamples]=useState(null);
  const [sampleError,setSampleError]=useState("");
  useEffect(()=>{
    const controller=new AbortController();
    fetch(base+(institution?"institution-references/"+institution+"/"+fieldId+".json":"publications/"+topicId+".json"),{signal:controller.signal})
      .then(r=>{if(!r.ok)throw Error("HTTP "+r.status);return r.json()})
       .then(result=>{
        const rows=institution?(result[topicId]||[]):result;
        if(!Array.isArray(rows))throw Error("Referências inválidas");
        if(!controller.signal.aborted)setSamples(rows);
      })
      .catch(e=>{
        if(!controller.signal.aborted&&e.name!=="AbortError")setSampleError("Não foi possível carregar as referências.");
      });
    return()=>controller.abort();
  },[topicId,fieldId,institution]);
  const sampleRows=(samples||[]).filter(r=>r.month>=summary.months[start]&&r.month<=summary.months[end]);
  return <section className="beta04-panel" id="beta-publications"><h2>Referências de publicações</h2><p className="beta04-muted">{institution?"Até uma referência por mês do assunto na instituição selecionada.":"Até duas referências por mês, selecionadas da base auditada."} Não representa a lista integral.</p>{sampleError?<p role="alert">{sampleError}</p>:samples===null?<p role="status">Carregando referências...</p>:sampleRows.length?<ul className="beta04-publications">{sampleRows.map((r,i)=><li key={i}><span>{r.date}</span>{r.url?<a href={r.url} target="_blank" rel="noopener noreferrer">{r.title}</a>:<strong>{r.title}</strong>}</li>)}</ul>:<p>Sem referências no período selecionado.</p>}<a href={"https://openalex.org/"+topicId} target="_blank" rel="noopener noreferrer">Consultar assunto no OpenAlex (catálogo externo)</a></section>;
}

const auditedInstitutions=annual.institutions.map(item=>({...item,category:catalog.institutions.find(row=>row.name===item.name)?.category})).sort((a,b)=>a.name.localeCompare(b.name,"pt-BR"));
const institutionReady=institutionIndex.status==="ready"&&institutionIndex.sourceRevision===summary.sourceRevision&&institutionIndex.institutions?.length===auditedInstitutions.length;

export default function AcademicDashboard(){
  const [institution,setInstitution]=useState("");
  const [category,setCategory]=useState("");
  const [initialPath,setInitialPath]=useState([]);
  const [start,setStart]=useState(0);
  const [end,setEnd]=useState(summary.months.length-1);
  const chooseInstitution=(id,path=[])=>{setInitialPath(path);setInstitution(id)};
  const changeCategory=id=>{
    setCategory(id);
    if(institution&&id&&auditedInstitutions.find(item=>item.id===institution)?.category!==id)chooseInstitution("");
  };
  return <DashboardScope key={institution} institution={institution} chooseInstitution={chooseInstitution} category={category} changeCategory={changeCategory} initialPath={initialPath} start={start} setStart={setStart} end={end} setEnd={setEnd}/>;
}

function DashboardScope({institution,chooseInstitution,category,changeCategory,initialPath,start,setStart,end,setEnd}){
  const [data,setData]=useState(null);
  const [error,setError]=useState("");
  const [retry,setRetry]=useState(0);
  const [path,setPath]=useState(initialPath);
  const [periodReset,setPeriodReset]=useState(0);
  const [search,setSearch]=useState("");
  const [limit,setLimit]=useState(24);
  useEffect(()=>{
    const controller=new AbortController();
    fetch(base+(institution?"institutions/"+institution+".json":"hierarchy.json"),{signal:controller.signal})
      .then(r=>{if(!r.ok)throw Error("HTTP "+r.status);return r.json()})
      .then(d=>{
        if(d.sourceRevision!==summary.sourceRevision||d.taxonomySha256!==summary.taxonomySha256||!Array.isArray(d.nodes)||JSON.stringify(d.months)!==JSON.stringify(summary.months))throw Error("Edição divergente");
        if(institution?(d.institutionId!==institution||d.works!==annual.institutions.find(x=>x.id===institution)?.works):d.topics!==summary.topics)throw Error("Escopo divergente");
        if(!controller.signal.aborted)setData(d);
      })
      .catch(e=>{
        if(!controller.signal.aborted&&e.name!=="AbortError")setError("Não foi possível carregar a hierarquia acadêmica.");
      });
    return()=>controller.abort();
  },[retry,institution]);
  const retryHierarchy=()=>{setError("");setRetry(x=>x+1)};
  const nodeMap=useMemo(()=>new Map((data?.nodes||[]).map(n=>[n.id,n])),[data]);
  const selected=nodeMap.get(path.at(-1));
  const area=path[0];
  const isTopic=selected?.level===4;
  const choose=(id,level)=>{setPath(p=>[...p.slice(0,level-1),id]);setSearch("");setLimit(24)};
  const reset=()=>{setPeriodReset(n=>n+1);changeCategory("");chooseInstitution("");setPath([]);setSearch("");setLimit(24);setStart(0);setEnd(summary.months.length-1)};
  const scoped=institution?data:summary;
  const metrics=scoped||summary;
  const institutionName=auditedInstitutions.find(x=>x.id===institution)?.name;
  const eligibleInstitutions=auditedInstitutions.filter(item=>!category||item.category===category);
  const range=arr=>sum(arr,start,end);
  const rootTotal=range(metrics.monthly);
  const counts=Object.keys(names).map(id=>({id,label:names[id],works:range(metrics.exclusive[id])}));
  const total=selected?range(selected.monthly):rootTotal;
  const series=(selected?.monthly||metrics.monthly).slice(start,end+1);
  const max=Math.max(1,...series);
  const children=(data?.nodes||[]).filter(n=>n.parent===(selected?.id||null)).map(n=>({...n,count:range(n.monthly)})).sort((a,b)=>b.count-a.count||a.label.localeCompare(b.label));
  const filtered=children.filter(n=>normalize(n.label).includes(normalize(search)));
  const visible=filtered.slice(0,limit);
  const topicCount=selected?.topics??metrics.topics;
  const rangeLabel=formatMonth(summary.months[start])+" a "+formatMonth(summary.months[end]);
  const topChildren=path.length?children.slice(0,8):counts;
  const chartMax=Math.max(1,...topChildren.map(n=>n.count??n.works));
  function selectLevel(level){
    const options=(data?.nodes||[]).filter(n=>n.level===level&&n.parent===(level===1?null:path[level-2])).sort((a,b)=>a.label.localeCompare(b.label));
    return <select id={"beta-level-"+level} value={path[level-1]||""} disabled={!data||(level>1&&!path[level-2])} onChange={e=>{if(e.target.value)choose(e.target.value,level);else{setPath(p=>p.slice(0,level-1));setSearch("");setLimit(24)}}}><option value="">Todas</option>{options.map(n=><option key={n.id} value={n.id}>{n.label}</option>)}</select>;
  }
  return <div className="rd-page obs-page"><SeoHead config={getObservatorioSeo()}/><SiteHeader/>
    <main className="obs beta04"><div className="beta04-shell">
      <nav className="obs-crumb" aria-label="Caminho de navegação"><Link to="/">Início</Link><span>/</span><Link to="/insights">Insights</Link><span>/</span><span aria-current="page">Observatório IM</span></nav>
      <div className="beta04-heading"><div><p className="beta04-kicker">IM Knowledge Hub · Beta 0.4</p><h1>Observatório IM</h1><p>Inteligência do conhecimento acadêmico</p></div><nav className="beta04-nav" aria-label="Modos de exploração"><Link to="/observatorio/" aria-current="page">Exploração acadêmica</Link><Link to="/observatorio/?dados=mercado">Informações de mercado</Link><Link to="/observatorio/?dados=piloto">Piloto estratégico</Link></nav></div>
      <div className="beta04-layout">
        <aside className="beta04-filters"><details open><summary>Filtros de exploração</summary><p className="beta04-muted">Conhecimento Acadêmico · OpenAlex</p>
          <div className="beta04-institution-fields">
            <label htmlFor="beta-institution-category">Categoria institucional</label><select id="beta-institution-category" value={category} onChange={e=>changeCategory(e.target.value)}><option value="">Todas as categorias</option>{catalog.categories.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}</select>
            <label htmlFor="beta-institution">Instituição</label><select id="beta-institution" value={institution} disabled={!institutionReady||!eligibleInstitutions.length} onChange={e=>chooseInstitution(e.target.value)}><option value="">Todas as instituições</option>{eligibleInstitutions.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}</select>
            {category&&<p className="beta04-muted" id="beta-category-note">{eligibleInstitutions.length?eligibleInstitutions.length+" instituições com coleta. A categoria restringe a lista e o ranking; selecione uma instituição para recortar os demais indicadores.":"Nenhuma instituição com coleta acadêmica nesta categoria."}</p>}
          </div>
          {!institutionReady&&<p className="beta04-muted">Filtro institucional em validação técnica.</p>}
          <PeriodFilter key={periodReset} months={summary.months} start={start} end={end} onStart={setStart} onEnd={setEnd}/>
          {["Área do conhecimento","Disciplina","Subárea","Assunto"].map((label,i)=><div key={label}><label htmlFor={"beta-level-"+(i+1)}>{label}</label>{selectLevel(i+1)}</div>)}
          <button type="button" className="beta04-reset" onClick={reset}>Limpar filtros</button><p className="beta04-muted">Informações de mercado e os 19 temas estratégicos validados ainda indisponíveis.</p>
        </details></aside>
        <div className="beta04-content">
          {institution&&<p className="beta04-muted" id="beta-institution-scope">Instituição: <strong>{institutionName}</strong>. Obras da coleta institucional auditada. <button type="button" className="beta04-reset beta04-back-rank" onClick={()=>chooseInstitution("",path)}>Voltar ao ranking institucional</button></p>}
          {error&&<p role="alert">{error} <button onClick={retryHierarchy}>Tentar novamente</button></p>}
          {!data&&!error&&<p role="status">Carregando {institution?"dados da instituição":"hierarquia acadêmica"}...</p>}
          {scoped&&<>
          <div className="beta04-kpis" aria-live="polite"><article><span>{selected?"Publicações associadas":"Publicações únicas"}</span><strong id="obs-period-total">{fmt(total)}</strong><small>{rangeLabel}</small></article><article><span>{institution?"Instituição selecionada":"Instituições na edição"}</span><strong>{fmt(metrics.institutions)}</strong><small>Período anual completo</small></article><article><span>Temas no agrupamento</span><strong>{fmt(topicCount)}</strong><small>{institution?"Catálogo anual da instituição":"Catálogo anual"}</small></article><article><span>Palavras-chave distintas</span><strong>{fmt(metrics.keywords)}</strong><small>{institution?"Base anual da instituição":"Base anual completa"}</small></article></div>
          <nav className="beta04-trail" aria-label="Hierarquia selecionada"><button type="button" onClick={()=>{setPath([]);setSearch("");setLimit(24)}}>Todas as áreas</button>{path.map((id,i)=><button type="button" key={id} onClick={()=>choose(id,i+1)}>{nodeMap.get(id)?.label||id}</button>)}</nav>
          <div className="beta04-visuals"><section className="beta04-panel"><h2>{selected?.label||"Mapa do conhecimento"}</h2><p className="beta04-muted">{selected?"Publicações distintas por agrupamento. As categorias podem se sobrepor.":"Distribuição exclusiva por área predominante, derivada dos temas originais."}</p>
            {!path.length?<div className="beta04-map">{counts.map(n=><button key={n.id} data-area={n.id} type="button" disabled={!data||!nodeMap.has(n.id)||n.id==="unknown"||n.id==="conflict"} style={{"--tile":colors[n.id],"--weight":Math.max(n.works,rootTotal*.035)}} onClick={()=>choose(n.id,1)}><span>{n.label}</span><strong>{fmt(n.works)}</strong><small>{percent(n.works,rootTotal)}</small></button>)}</div>:!isTopic?<><label htmlFor="beta-search">Buscar neste nível</label><input id="beta-search" value={search} onChange={e=>{setSearch(e.target.value);setLimit(24)}} placeholder="Pesquisar nome do agrupamento"/><div className="beta04-children">{visible.map(n=><button key={n.id} type="button" onClick={()=>choose(n.id,n.level)}><span>{n.label}</span><strong>{fmt(n.count)}</strong><small>{percent(n.count,total)}</small></button>)}</div>{filtered.length>limit&&<button className="beta04-reset" onClick={()=>setLimit(n=>n+24)}>Mostrar mais ({filtered.length-limit})</button>}{!filtered.length&&<p>Nenhum resultado.</p>}</>:<div className="beta04-topic"><strong>{fmt(total)} publicações associadas</strong><p>Assunto original do OpenAlex. A lista de referências abaixo apresenta uma amostra da coleta, não todas as publicações.</p></div>}
          </section><section className="beta04-panel"><h2>{path.length?"Ranking do nível":"Participação por área"}</h2><div className="beta04-bars">{topChildren.map(n=><button type="button" key={n.id} disabled={!data||!path.length&&(!nodeMap.has(n.id)||["unknown","conflict"].includes(n.id))} onClick={()=>choose(n.id,n.level||1)}><span>{n.label}</span><div><i style={{width:((n.count??n.works)/chartMax*100)+"%",background:colors[n.id]||colors[area]||"#438ecb"}}/></div><strong>{fmt(n.count??n.works)}</strong></button>)}</div>{isTopic&&<p>Este é o último nível temático.</p>}</section></div>
          <section className="beta04-panel"><h2>Evolução mensal</h2><div className="beta04-chart" role="img" aria-label="Publicações por mês">{series.map((n,i)=><div key={summary.months[start+i]}><span>{fmt(n)}</span><i style={{height:Math.max(2,n/max*100)+"%",background:colors[area]||"#438ecb"}}/><small>{summary.months[start+i].slice(5)}/{summary.months[start+i].slice(2,4)}</small></div>)}</div><details><summary>Consultar tabela mensal</summary><table id="obs-monthly-coverage"><thead><tr><th scope="col">Mês</th><th scope="col">Publicações</th></tr></thead><tbody>{series.map((n,i)=><tr key={summary.months[start+i]}><th scope="row">{summary.months[start+i]}</th><td>{fmt(n)}</td></tr>)}</tbody></table></details><p className="beta04-muted">Comparação anual indisponível: edição anterior ainda não consolidada.</p></section>
           {!institution&&institutionReady&&<InstitutionalRanking key={selected?.id||"all"} nodeId={selected?.id||"all"} nodeLabel={selected?.label} start={start} end={end} months={summary.months} sourceRevision={summary.sourceRevision} taxonomySha256={summary.taxonomySha256} institutions={eligibleInstitutions} onSelect={id=>chooseInstitution(id,path)}/>}
           {isTopic&&<PublicationReferences key={selected.id} topicId={selected.id} fieldId={path[1]} institution={institution} start={start} end={end}/>}
          <section className="beta04-panel beta04-method"><h2>Metodologia e cobertura</h2><p>Hierarquia acadêmica: edição de referência do OpenAlex, fixada por hash. As três áreas agregam quatro domínios científicos. As contagens podem diferir da análise anterior, que priorizava os domínios registrados na coleta. A distribuição exclusiva usa unanimidade ou maioria estrita dos temas; as incidências em níveis inferiores podem se sobrepor. {fmt(metrics.withTopics)} publicações possuem temas associados na edição anual. Nomes originais dos assuntos e disciplinas são mantidos para rastreabilidade. Ao entrar em uma área, o indicador passa da classificação exclusiva para a incidência de temas, que inclui obras multidisciplinares.</p><p>Período anual: dezembro de 2025 a novembro de 2026. Nenhum indicador da taxonomia estratégica IM foi publicado como validado. <a href={annual.source}>Consultar relatório da coleta</a>.</p>{institution&&<p>A seleção institucional segue os vínculos de coleta auditados; uma publicação pode integrar mais de uma instituição. Assuntos e palavras-chave dos cartões referem-se ao catálogo anual do escopo selecionado.</p>}</section>
          </>}
        </div>
      </div>
    </div></main><SiteFooter/></div>;
}
