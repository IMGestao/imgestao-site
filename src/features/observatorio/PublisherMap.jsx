import {useRef,useState} from "react";
import RegionNewsDialog from "./RegionNewsDialog";
import {regionCodes} from "./marketWeeklyMetrics";

const areas={
  NA:["América do Norte","#ff9e30",18.8,35],
  CA:["América Central e Caribe","#ef4059",9,64],
  SA:["América do Sul","#bf5ab1",29.5,75.5],
  EU:["Europa","#55bf52",50,22],
  AF:["África","#36a8fc",48,61],
  AS:["Ásia","#f35991",73.8,43.5],
  OC:["Oceania","#13bea3",83,81.5],
  AN:["Antártida","#9ebbd5",51,89],
  XX:["Sem origem identificada","#a0adbc"]
};
const fmt=n=>n.toLocaleString("pt-BR");

export default function PublisherMap({counts,region,onSelect,period,evidence,audit,filters,cube,edition,geo}){
  const [hover,setHover]=useState(null);
  const [inspect,setInspect]=useState(null);
  const trigger=useRef(null);
  const close=()=>{setInspect(null);requestAnimationFrame(()=>trigger.current?.focus())};
  const total=Object.values(counts).reduce((sum,n)=>sum+n,0);
  const located=total-counts.XX;
  const active=hover||region;
  function control(code){
    const [name,color]=areas[code];
    return {
      type:"button","aria-pressed":region===code,
      "aria-label":name+", "+fmt(counts[code])+" notícias",
      "data-highlight":active===code,
      style:{"--area":color},
      onMouseEnter:()=>setHover(code),onMouseLeave:()=>setHover(null),
      onFocus:()=>setHover(code),onBlur:()=>setHover(null),
      "aria-haspopup":"dialog",
      onClick:event=>{trigger.current=event.currentTarget;onSelect(code);setInspect(code)}
    };
  }
  return <section id="market-geography" className="beta04-panel publisher-map" aria-labelledby="origin-title">
    <div className="origin-heading">
      <div>
        <h2 id="origin-title">Origem das publicações por continente</h2>
        <p>Localização do veículo que publicou a notícia · {period}</p>
      </div>
      <div className="origin-total" aria-live="polite">
        <strong>{fmt(located)}</strong> de {fmt(total)} notícias localizadas
      </div>
    </div>
    <div className="origin-grid">
      <div className="origin-world">
        <img src="/observatorio/market/mundo.jpg" width="1672" height="941"
          alt="Mapa-múndi com as Américas divididas em Norte, Central e Caribe, e Sul. Contagens por região na legenda." />
        {regionCodes.filter(code=>code!=="XX").map(code=>{
          const [name,,x,y]=areas[code];
          const props=control(code);
          return <button key={code} {...props} className="origin-pin" tabIndex={-1}
            title={props["aria-label"]} style={{...props.style,left:x+"%",top:y+"%"}}>
            <span>{fmt(counts[code])}</span><span className="origin-tooltip">{name}</span>
          </button>;
        })}
      </div>
      <div className="origin-key" role="group" aria-label="Explorar notícias por região de publicação">
        {regionCodes.map(code=><button key={code} {...control(code)} data-region={code}>
          <span>{areas[code][0]}</span><strong>{fmt(counts[code])}</strong>
        </button>)}
      </div>
    </div>
    <div className="origin-foot">
      {region?<button type="button" className="beta04-reset" onClick={()=>onSelect(null)}>
        {areas[region][0]} · {fmt(counts[region])} · Limpar região
      </button>:<span>Selecione uma região para explorar suas notícias.</span>}
      {audit&&<details id="market-geography-review"><summary>Revisão da localização editorial</summary>
        <p>Semana completa, de 1 a 7 de novembro de 2026. A investigação abrangeu {fmt(audit.investigation.news)} notícias de {fmt(audit.investigation.domains)} domínios sem origem identificada.</p>
        <p>Novas localizações identificadas: {fmt(audit.investigation.newLocations)}. Permaneceram {fmt(audit.investigation.unknown)} notícias sem evidência suficiente e {fmt(audit.investigation.accessUnavailable)} com acesso indisponível.</p>
        <p>Na edição completa, {fmt(audit.baseline.verified)} notícias têm origem verificada, {fmt(audit.baseline.directory)} têm origem estimada e {fmt(audit.baseline.unknown)} seguem sem localização. Os filtros do mapa não alteram os números desta revisão.</p>
        <p><a href={"https://github.com/IMGestao/imgestao-site/actions/runs/"+audit.source.runId} target="_blank" rel="noopener noreferrer">Consultar execução da investigação</a></p>
      </details>}
      <details><summary>Como localizamos as notícias</summary>
        <p>Usamos o domínio da URL de publicação. A região indica a origem editorial do veículo e pode diferir do local do fato ou da sede da agência creditada.</p>
        <p>O catálogo verificado da IM tem prioridade. As demais atribuições são estimativas baseadas em diretórios de veículos. Sem evidência suficiente ou com regiões conflitantes, a notícia fica em “Sem origem identificada”. Zero indica que nenhuma publicação foi atribuída à região neste recorte.</p>
        <p>Na semana completa, {fmt(evidence.verified)} notícias foram associadas ao catálogo verificado, {fmt(evidence.directory)} aos diretórios e {fmt(evidence.unknown)} ficaram sem origem identificada.</p>
        <p>Fontes de dados agregados por região · Wikidata, Media Cloud, <a href="https://crosswire.online/">Crosswire</a> e <a href="https://huggingface.co/datasets/ahmdjlt/available_world_outlets">Available World Outlets, de ahmdjlt</a>. Os dois últimos estão sob <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</p>
        <p>O mapa considera os quatro filtros laterais. Ao selecionar uma região, a lista mostra as notícias do recorte e as demais regiões ficam visíveis para comparação.</p>
      </details>
    </div>
    {inspect&&<RegionNewsDialog key={inspect} code={inspect} name={areas[inspect][0]} color={areas[inspect][1]} expected={counts[inspect]}
      filters={filters} cube={cube} edition={edition} geo={geo} onDismiss={close}/>}
  </section>;
}
