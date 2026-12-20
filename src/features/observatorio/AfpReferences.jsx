import {useState} from "react";
import {topics} from "./topics";
import referenceData from "./afp-references.json";
import {filterAfpReferences,validateAfpReferences} from "./afpReferences";
import "./afp.css";
const fmt=n=>n.toLocaleString("pt-BR");
const formatDate=date=>date.split("-").reverse().join("/");
export default function AfpReferences({id,title,edition,filters,expected}){
  const [limit,setLimit]=useState(25);
  const verified=validateAfpReferences(referenceData,edition,topics);
  const references=verified?filterAfpReferences(referenceData,filters,topics):[];
  return <section className="beta04-panel afp-reference-panel" id={id}>
    <h2>{title}</h2>
    {!verified?<p className="beta04-muted">As referências individuais aguardam recuperação e reconciliação. Os indicadores agregados permanecem disponíveis.</p>:<>
      <p aria-live="polite" className="beta04-muted">{fmt(references.length)} de {fmt(expected)} referências disponíveis no recorte. {references.length<expected?"Recuperação parcial: as demais não passaram na verificação de metadados.":""}</p>
      <p className="beta04-muted">Data de primeira observação no GDELT. Classificação temática candidata; a disponibilidade das páginas externas pode variar.</p>
      {!references.length?<p>Nenhuma referência disponível neste filtro.</p>:<ul className="afp-reference-list">
        {references.slice(0,limit).map(r=>{
          const url=new URL(r.url);
          return <li key={r.id}><a href={r.url} target="_blank" rel="noopener noreferrer">{r.title||url.hostname+url.pathname}</a>
            <small>{url.hostname} · {formatDate(r.date)} · {r.channel===0?"Domínio AFP":"Crédito AFP em outro veículo"}</small></li>;
        })}
      </ul>}
      {references.length>limit&&<button type="button" className="afp-more" onClick={()=>setLimit(n=>n+25)}>Mostrar mais referências ({fmt(references.length-limit)} restantes)</button>}
    </>}
  </section>;
}
