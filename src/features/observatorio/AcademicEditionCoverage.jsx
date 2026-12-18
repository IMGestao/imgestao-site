import {Link} from "react-router-dom";
import summary from "./beta04-summary.json";
import edition from "./strategic-academic-edition.json";
import {topics} from "./topics";
import {validateStrategic} from "./strategicMetrics";
const format=n=>n.toLocaleString("pt-BR");
const valid=validateStrategic(edition,summary,topics);
export default function AcademicEditionCoverage({strategic=false}){
 const c=edition.classification;
 const groups=valid?[["Candidatas aos 19 temas",c.statusCounts.candidato,"#91c7fa"],["Sem correspondência automática",c.statusCounts.sem_correspondencia,"#7795aa"],["Em revisão documental",c.statusCounts.revisao_documental,"#d2b078"]]:[];
 return <section className="beta04-panel obs-academic-coverage" aria-label="Cobertura da edição acadêmica anual">
  <div className="obs-academic-coverage-heading"><div><h2>Cobertura da edição acadêmica</h2><p>Dez/2025 a Nov/2026 · Escopo anual global, independente dos filtros locais</p></div><Link to={strategic?"/observatorio/":"/observatorio/temas/"}>{strategic?"Explorar base acadêmica":"Explorar temas estratégicos"}</Link></div>
  {valid?<><div className="obs-coverage-total"><strong id={strategic?"strategy-academic-base":"academic-edition-base"}>{format(summary.works)}</strong><span>publicações únicas · {format(summary.institutions)} instituições</span></div>
   <div className="obs-coverage-track" aria-hidden="true">{groups.map(([name,n,color])=><span key={name} style={{width:(n/summary.works*100)+"%",background:color}}/>)}</div>
   <div className="obs-coverage-groups">{groups.map(([name,n,color],i)=><div key={name}><span><i style={{background:color}}/>{name}</span><strong data-coverage-status={i}>{format(n)}</strong><small>{(n/summary.works*100).toLocaleString("pt-BR",{minimumFractionDigits:1,maximumFractionDigits:1})}% da edição</small></div>)}</div>
   <p className="beta04-muted">As {format(c.candidateWorks)} publicações candidatas geram {format(c.incidences)} incidências temáticas. A classificação é experimental; ausência de correspondência não prova irrelevância. Nenhuma publicação foi removida da exploração acadêmica.</p></>:<p role="alert">Classificação estratégica indisponível: edição divergente.</p>}
 </section>;
}
