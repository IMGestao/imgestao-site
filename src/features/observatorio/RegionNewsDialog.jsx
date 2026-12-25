import {useEffect,useMemo,useRef,useState} from "react";
import IsolatedContinent from "./IsolatedContinent";
import {unpackRegion,selectRegionNews} from "./marketRegionNews.js";

const fmt=n=>n.toLocaleString("pt-BR");
const pageSize=60;
const normalize=value=>(value||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLocaleLowerCase("pt-BR");
const dateLabel=value=>value.split("-").reverse().join("/");
const host=url=>url?new URL(url).hostname.replace(/^www\./,""):"";
const regionNames=new Intl.DisplayNames(["pt-BR"],{type:"region"});
const methods={reviewed:"Local confirmado na matéria",structured:"Local identificado em metadados",context:"Local estimado pelo contexto",event_location:"Local principal do fato estimado",primary_subject:"País principal estimado pelo sujeito",context_refined:"Local estimado após revisão do contexto",ambiguous:"Região principal ainda indeterminada",insufficient:"Local sem evidência suficiente"};

export default function RegionNewsDialog({code,name,color,expected,filters,cube,edition,geo,onDismiss}){
  const ref=useRef(null),scroll=useRef(null);
  const [result,setResult]=useState({state:"loading",rows:[]});
  const [reload,setReload]=useState(0);
  const [query,setQuery]=useState("");
  const [category,setCategory]=useState("all");
  const [page,setPage]=useState(0);
  useEffect(()=>{
    const dialog=ref.current;
    if(!dialog.open)dialog.showModal();
    return ()=>{if(dialog.open)dialog.close()};
  },[]);
  useEffect(()=>{
    const controller=new AbortController();
    fetch("/observatorio/market/weekly-202611"+(geo.basis==="subject"?"-subject":"")+"/"+code+".json",{signal:controller.signal})
      .then(response=>{
        if(!response.ok)throw Error("Dados da região indisponíveis.");
        return response.json();
      })
      .then(data=>{
        if(!controller.signal.aborted)setResult({state:"ready",rows:unpackRegion(data,code,cube,geo)});
      })
      .catch(()=>{
        if(!controller.signal.aborted)setResult({state:"error",rows:[]});
      });
    return ()=>controller.abort();
  },[code,cube,geo,reload]);
  const labels=useMemo(()=>Object.fromEntries(edition.categories.map(c=>[c.label,c.name])),[edition]);
  const agencies=useMemo(()=>Object.fromEntries(edition.agencies.map(a=>[a.id,a.name])),[edition]);
  const scoped=useMemo(()=>selectRegionNews(result.rows,cube,edition,filters),[result.rows,cube,edition,filters]);
  const totals=useMemo(()=>{
    const counts={};
    for(const row of scoped)counts[row.category]=(counts[row.category]||0)+1;
    return counts;
  },[scoped]);
  const choices=Object.keys(totals).sort((a,b)=>labels[a].localeCompare(labels[b],"pt-BR"));
  const search=normalize(query.trim());
  const matches=useMemo(()=>scoped.filter(row=>(category==="all"||row.category===category)&&
    (!search||normalize([row.title,host(row.url),row.url,labels[row.category],dateLabel(row.date),
      ...row.agencies.map(a=>agencies[a]),...row.countries.map(country=>regionNames.of(country)),...row.secondary.map(country=>regionNames.of(country))].join(" ")).includes(search)))
    .sort((a,b)=>labels[a.category].localeCompare(labels[b.category],"pt-BR")||b.date.localeCompare(a.date)||
      (a.title||a.url||"").localeCompare(b.title||b.url||"","pt-BR")||a.ordinal-b.ordinal),
    [scoped,category,search,labels,agencies]);
  const pageCount=Math.max(1,Math.ceil(matches.length/pageSize));
  const visiblePage=Math.min(page,pageCount-1);
  const rows=matches.slice(visiblePage*pageSize,(visiblePage+1)*pageSize);
  const linked=scoped.filter(row=>row.url).length;
  const valid=result.state==="ready"&&scoped.length===expected;
  const move=next=>{setPage(next);scroll.current?.scrollTo({top:0})};
  return <dialog ref={ref} className="region-news-dialog" style={{"--region-color":color}}
    aria-labelledby="region-dialog-title" onCancel={event=>{event.preventDefault();onDismiss()}}
    onClick={event=>{if(event.target===event.currentTarget)onDismiss()}}>
    <div className="region-dialog-shell">
      <header className="region-dialog-header">
        <div>
          <span className="region-eyebrow">Publicações monitoradas · {edition.period}</span>
          <h2 id="region-dialog-title">{name}</h2>
          <p>{geo.basis==="subject"?"Foco geográfico da notícia":"Origem editorial do veículo"}</p>
        </div>
        <button className="region-close" type="button" onClick={onDismiss} aria-label="Fechar notícias da região" autoFocus>×</button>
      </header>
      <div className="region-dialog-body">
        <aside className="region-focus">
          <div className="region-isolated"><IsolatedContinent code={code} name={name} subject={geo.basis==="subject"}/></div>
          <div className="region-quantity"><strong>{fmt(expected)}</strong><span>{expected===1?"notícia no recorte":"notícias no recorte"}</span></div>
          {valid&&<p className="region-coverage">{fmt(linked)} com link disponível{linked!==expected?" · "+fmt(expected-linked)+" sem link seguro":""}</p>}
          <p className="region-method">Assuntos IPTC · classificação preliminar</p>
        </aside>
        <section className="region-news-pane" aria-labelledby="region-list-title">
          <h3 id="region-list-title">Notícias da região</h3>
          {result.state==="loading"?<p role="status" className="region-message">Carregando notícias…</p>:
          !valid?<div role="alert" className="region-message"><p>Não foi possível carregar uma lista conciliada com o mapa.</p><button type="button" className="beta04-reset" onClick={()=>{setResult({state:"loading",rows:[]});setReload(n=>n+1)}}>Tentar novamente</button></div>:
          <>
            <div className="region-controls">
              <label>Buscar notícias<input type="search" placeholder="Título, veículo ou assunto" value={query} onChange={e=>{setQuery(e.target.value);move(0)}}/></label>
              <label>Assunto IPTC<select value={category} onChange={e=>{setCategory(e.target.value);move(0)}}>
                <option value="all">Todos ({fmt(scoped.length)})</option>
                {choices.map(key=><option key={key} value={key}>{labels[key]} ({fmt(totals[key])})</option>)}
              </select></label>
            </div>
            <p className="region-results" role="status">{fmt(matches.length)} {matches.length===1?"notícia encontrada":"notícias encontradas"}{matches.length>0?" · "+fmt(visiblePage*pageSize+1)+"–"+fmt(visiblePage*pageSize+rows.length):""}</p>
            <div className="region-list-scroll" ref={scroll} tabIndex={0} aria-label="Lista de notícias com rolagem">
              {rows.length===0?<p className="region-message">{expected===0?"Nenhuma notícia neste recorte.":"Nenhuma notícia corresponde à busca."}</p>:
              <ul className="region-news-list">{rows.map((row,i)=><li key={row.ordinal}>
                {(i===0||rows[i-1].category!==row.category)&&<h4 className="region-category-heading">{labels[row.category]} <span>{fmt(totals[row.category])}</span></h4>}
                <article className="region-news-item">
                  {row.url?<a href={row.url} target="_blank" rel="noopener noreferrer" className="region-news-link">{row.title||"Abrir notícia · "+host(row.url)} <span aria-hidden="true">↗</span></a>:
                    <span className="region-news-unavailable">Notícia contabilizada · link não disponível</span>}
                  <div className="region-news-meta"><time dateTime={row.date}>{dateLabel(row.date)}</time>{row.url&&<span>{host(row.url)}</span>}<span>{row.agencies.map(a=>agencies[a]).join(" · ")}</span></div>
                  {row.method&&<p className="region-news-location">{row.countries.length?row.countries.map(country=>regionNames.of(country)).join(" · ")+" · ":""}{methods[row.method]}</p>}
                  {row.secondary.length>0&&<p className="region-news-location region-news-secondary">{row.countries.length?"Outros países citados":"Países citados"} · {row.secondary.map(country=>regionNames.of(country)).join(" · ")}</p>}
                  {!row.title&&row.url&&<small className="region-url" title={row.url}>Título não recuperado · {row.url}</small>}
                </article>
              </li>)}</ul>}
            </div>
            {pageCount>1&&<nav className="region-pagination" aria-label="Paginação de notícias">
              <button type="button" disabled={visiblePage===0} onClick={()=>move(visiblePage-1)}>Anterior</button>
              <span>Página {fmt(visiblePage+1)} de {fmt(pageCount)}</span>
              <button type="button" disabled={visiblePage+1>=pageCount} onClick={()=>move(visiblePage+1)}>Próxima</button>
            </nav>}
          </>}
        </section>
      </div>
    </div>
  </dialog>;
}
