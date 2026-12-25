import {useMemo,useState} from "react";
import {topics} from "./topics";
import referenceData from "./afp-references.json";
import publisherCatalog from "./publisher-geography.json";
import {filterAfpReferences,validateAfpReferences} from "./afpReferences";
import {buildPublisherIndex,publisherFor,publisherOptions,filterPublisherRefs} from "./publisherGeo";
import "./afp.css";
const fmt=n=>n.toLocaleString("pt-BR");
const formatDate=date=>date.split("-").reverse().join("/");
const publisherIndex=buildPublisherIndex(publisherCatalog);
export default function AfpReferences({id,title,edition,filters,expected,residual=false,monthly=null}){
  const [page,changePage]=useState(0);
  function setPage(n){
    changePage(n);
    if(n!==page)document.getElementById(id)?.querySelector("ul")?.scrollIntoView({block:"start"});
  }
  const [region,setRegion]=useState("all");
  const [country,setCountry]=useState("all");
  const [publisher,setPublisher]=useState("all");
  const [search,setSearch]=useState("");
  const verified=residual?!!monthly:validateAfpReferences(referenceData,edition,topics);
  const base=useMemo(()=>verified?filterAfpReferences(residual?monthly:referenceData,filters,topics):[],[verified,residual,monthly,filters]);
  const references=filterPublisherRefs(base,publisherIndex,{region,country,publisher,search});
  const regionOptions=publisherOptions(base,publisherIndex,"region");
  const countryOptions=publisherOptions(filterPublisherRefs(base,publisherIndex,{region}),publisherIndex,"country");
  const publisherChoices=publisherOptions(filterPublisherRefs(base,publisherIndex,{region,country}),publisherIndex,"host");
  const titles=references.filter(r=>r.title!==null).length;
  const verifiedGeo=references.filter(r=>publisherFor(r.url,publisherIndex).status==="verified").length;
  const reset=()=>{setRegion("all");setCountry("all");setPublisher("all");setSearch("");setPage(0);};
  const options=(items,selected)=>items.some(o=>o.value===selected)||selected==="all"?items:[...items,{value:selected,label:"Sem referências neste recorte",count:0}];
  return <section className="beta04-panel afp-reference-panel" id={id}>
    <h2>{title}</h2>
    {!verified?<p className="beta04-muted">{residual?"Os links deste grupo ainda não estão disponíveis na edição AFP. A projeção individual precisa ser recuperada, reconciliada e autorizada para exibição.":"As referências individuais aguardam recuperação e reconciliação. Os indicadores agregados permanecem disponíveis."}</p>:<>
      <p className="beta04-muted">{fmt(base.length)} de {fmt(expected)} referências reconciliadas no recorte {residual?"residual e temporal":"temático e temporal"}. {base.length<expected?"Recuperação parcial.":""}</p>
      <div className="afp-reference-filters">
        <label>Buscar por chamada ou veículo<input type="search" value={search} onChange={e=>{setSearch(e.target.value);setPage(0);}} placeholder="Título ou nome do veículo"/></label>
        <label>Região do veículo<select value={region} onChange={e=>{setRegion(e.target.value);setCountry("all");setPublisher("all");setPage(0);}}><option value="all">Todas</option>{options(regionOptions,region).map(o=><option key={o.value} value={o.value}>{o.label} ({fmt(o.count)})</option>)}</select></label>
        <label>País ou território do veículo<select value={country} onChange={e=>{setCountry(e.target.value);setPublisher("all");setPage(0);}}><option value="all">Todos</option>{options(countryOptions,country).map(o=><option key={o.value} value={o.value}>{o.label} ({fmt(o.count)})</option>)}</select></label>
        <label>Veículo publicador<select value={publisher} onChange={e=>{setPublisher(e.target.value);setPage(0);}}><option value="all">Todos</option>{options(publisherChoices,publisher).map(o=><option key={o.value} value={o.value}>{o.label} ({fmt(o.count)})</option>)}</select></label>
        <button type="button" className="afp-more" onClick={reset}>Limpar filtros de referências</button>
      </div>
      <p aria-live="polite" className="beta04-muted">{fmt(references.length)} referências selecionadas · {fmt(titles)} com título · {fmt(verifiedGeo)} com origem editorial verificada.</p>
      <p className="beta04-muted">O país ou região é do veículo publicador, não da agência ou do fato noticiado. Os filtros desta lista não alteram os totais globais. Data de primeira observação no GDELT; {residual?"sem correspondência lexical aos 19 temas, não uma rejeição semântica validada.":"classificação temática candidata."}</p>
      {!references.length?<p>Nenhuma referência disponível neste filtro.</p>:<ul className="afp-reference-list">
        {references.slice(page*25,page*25+25).map(r=>{
          const p=publisherFor(r.url,publisherIndex);
          return <li key={r.id}><a href={r.url} target="_blank" rel="noopener noreferrer">{r.title||"Abrir matéria (título não recuperado)"}</a>
            <small>{p.name} · {p.countryName}{p.status==="verified"?" · "+p.region:""} · {formatDate(r.date)} · {r.channel===0?"Domínio AFP":"Crédito AFP em outro veículo"}</small></li>;
        })}
      </ul>}
      {references.length>25&&<nav className="history-pages" aria-label="Paginação das referências">
        <button type="button" className="afp-more" disabled={page===0} onClick={()=>setPage(page-1)}>Anterior</button>
        <label>Página <select aria-label="Página de referências" value={page} onChange={e=>setPage(+e.target.value)}>{Array.from({length:Math.ceil(references.length/25)},(_,n)=><option key={n} value={n}>{n+1}</option>)}</select> de {fmt(Math.ceil(references.length/25))}</label>
        <button type="button" className="afp-more" disabled={(page+1)*25>=references.length} onClick={()=>setPage(page+1)}>Próxima</button>
      </nav>}
    </>}
  </section>;
}
