import {useEffect,useState} from "react";
import {Link} from "react-router-dom";
import {topics} from "./topics";
import edition from "./market-weekly-summary.json";
import "./beta04.css";
import "./contextual-review.css";

const statusNames={confirmed:"Confirmado na revisão assistida",rejected:"Sem aderência estratégica identificada",inconclusive:"Evidência insuficiente"};
const modelNames={strategic_candidate:"Candidato",review:"Em revisão",no_candidate:"Fora dos candidatos",not_classified:"Ainda não classificado"};
const topicName=id=>topics.find(t=>t.id===id)?.name||id;
const categoryName=id=>edition.categories.find(t=>t.label===id)?.name||id||"Indeterminado";
const listNames=ids=>ids?.length?ids.map(topicName).join(", "):"Nenhum tema indicado";
const fmt=n=>n.toLocaleString("pt-BR");

export default function ContextualReview(){
  const [resource,setResource]=useState({status:"loading",data:null});
  const [attempt,setAttempt]=useState(0);
  const [decision,setDecision]=useState("all"),[agency,setAgency]=useState("all"),[round,setRound]=useState("all"),[page,setPage]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    Promise.all([
      fetch("/observatorio/market/review-v1/review.json",{signal:controller.signal}).then(r=>{if(!r.ok)throw Error("Revisão indisponível");return r.json()}),
      fetch("/observatorio/market/calendar-2026/manifest.json",{signal:controller.signal}).then(r=>{if(!r.ok)throw Error("Catálogo indisponível");return r.json()})
    ]).then(([review,catalog])=>{
        const data={...review,agencyNames:Object.fromEntries(catalog.agencies.map(a=>[a.id,a.name]))};
        if(data.version!=="contextual-review-v1"||data.humanValidated!==false||data.indicatorsChanged!==false||
          !Array.isArray(data.cases)||data.cases.length>300||new Set(data.cases.map(c=>c.case)).size!==data.cases.length)throw Error("Revisão incompatível");
        if(!controller.signal.aborted)setResource({status:"ready",data});
      }).catch(()=>{if(!controller.signal.aborted)setResource({status:"error",data:null})});
    return ()=>controller.abort();
  },[attempt]);
  if(resource.status==="loading")return <p role="status">Carregando revisão contextual…</p>;
  if(resource.status==="error")return <section className="beta04-panel" role="alert"><p>A revisão está temporariamente indisponível.</p><button type="button" onClick={()=>{setResource({status:"loading",data:null});setAttempt(n=>n+1)}}>Tentar novamente</button></section>;
  const data=resource.data;
  const experimentalCounts=data.shadowExperiment?["development","holdout"].reduce((sum,key)=>{
    const m=data.shadowExperiment.contextualMetrics[key].confusion;
    return {tp:sum.tp+(m.tp||0),fp:sum.fp+(m.fp||0),fn:sum.fn+(m.fn||0)};
  },{tp:0,fp:0,fn:0}):null;
  const agencies=[...new Set(data.cases.flatMap(c=>c.agencies))].sort();
  const agencyName=id=>data.agencyNames?.[id]||edition.agencies.find(a=>a.id===id)?.name||id;
  const rows=data.cases.filter(c=>(decision==="all"||c.review?.strategicDecision===decision)&&(agency==="all"||c.agencies.includes(agency))&&(round==="all"||String(c.round||1)===round));
  const visible=rows.slice(page*15,(page+1)*15);
  const totalPages=Math.max(1,Math.ceil(rows.length/15));
  return <div className="contextual-review" id="contextual-review">
    <p><Link to="/observatorio/?dados=mercado&edicao=2026">Voltar às notícias de mercado</Link></p>
    <section className="beta04-panel">
      <h2>Revisão contextual das classificações</h2>
      <p>Semana de 1 a 7 de novembro de 2026 e amostra das novas agências. A análise considera os títulos já disponíveis no Observatório.</p>
      <p id="review-acceptance"><strong>Validação humana independente pendente.</strong> As decisões assistidas são preliminares. Os indicadores publicados permanecem preservados.</p>
      <div className="beta04-kpis">
        <article><span>Notícias na amostra</span><strong id="review-total">{fmt(data.cases.length)}</strong></article>
        {Object.entries(statusNames).map(([key,name])=><article key={key}><span>{name}</span><strong data-review-count={key}>{fmt(data.counts?.[key]||0)}</strong></article>)}
      </div>
      <p className="beta04-muted">A amostra combina candidatos, casos duvidosos e notícias fora dos candidatos, com diferentes agências e assuntos. Inclui sondas de possíveis omissões e exemplos das novas agências. A seleção não permite estimar a precisão de toda a base. Idiomas ausentes na origem permanecem sem identificação.</p>
      {data.rounds&&<div className="review-rounds">{data.rounds.map(r=><p key={r.round}><strong>Rodada {r.round}:</strong> {r.total} notícias, {r.counts.confirmed||0} com tema identificado, {r.counts.rejected||0} sem aderência identificada e {r.counts.inconclusive||0} inconclusivas.</p>)}</div>}
      {data.nextQueue&&<p>Próxima rodada preparada: {data.nextQueue.records} notícias aguardam revisão, sem repetir URLs ou títulos normalizados idênticos já analisados.</p>}
      {data.previousCandidates&&<p>Dos {data.previousCandidates.total} candidatos anteriores, {data.previousCandidates.decisions.confirmed||0} têm algum tema identificado nesta revisão, {data.previousCandidates.decisions.rejected||0} ficaram sem aderência e {data.previousCandidates.decisions.inconclusive||0} permanecem inconclusivos. O tema identificado pode diferir da sugestão anterior; {data.previousCandidates.exactThemeAgreement} preservaram exatamente os temas sugeridos.</p>}
      {data.shadowExperiment&&<details id="review-shadow"><summary>Teste das regras contextuais na segunda rodada</summary>
        <p>Regras fixadas antes da revisão dos 120 títulos. São sugestões experimentais, comparadas à revisão assistida. Os indicadores do Observatório permanecem preservados.</p>
        <p>Sugestões de tema na amostra: {data.shadowExperiment.baseline.candidateAssignments} na classificação anterior e {data.shadowExperiment.contextual.candidateAssignments} nas regras em teste. Esses números contam associações a temas, não notícias únicas.</p>
        <p>Na comparação com a revisão assistida, as regras sugeriram {experimentalCounts.tp} associações concordantes e {experimentalCounts.fp} discordantes. Outras {experimentalCounts.fn} associações identificadas na revisão não foram sugeridas.</p>
        <p>O teste utilizou {fmt(data.shadowExperiment.processedExistingMetadata)} registros existentes com metadados públicos elegíveis. A avaliação contextual cobre somente a amostra revisada.</p>
      </details>}
      <details><summary>Critérios e avaliação</summary>
        <p>O assunto IPTC é avaliado separadamente da aderência aos 19 temas da IM. Cada decisão registra justificativa e um trecho do título. Localização geográfica e origem da agência não determinam a aderência estratégica.</p>
        <p>Desenvolvimento e avaliação reservada foram separados antes da revisão. O mesmo evento pode aparecer em ambas as partições quando publicado em URLs diferentes. Os números abaixo medem concordância com esta revisão assistida, sem equivaler a validação humana ou acurácia da população.</p>
        {data.metrics&&Object.entries(data.metrics).filter(([key])=>["development","holdout"].includes(key)).map(([key,m])=><div key={key}><h3>{key==="holdout"?"Avaliação reservada":"Desenvolvimento"} · {m.records} notícias semanais</h3>
          <p>Associações corretas: {m.confusion.tp||0}. Associações indevidas: {m.confusion.fp||0}. Associações não sugeridas: {m.confusion.fn||0}. Pares com decisão inconclusiva: {m.confusion.abstained||0}.</p>
        </div>)}
        <p>A mudança de política depende de referência humana independente e da avaliação de precisão, omissões e rejeições. As notícias das novas agências sem classificação anterior são apresentadas como revisão inicial.</p>
      </details>
    </section>
    <section className="beta04-panel" aria-labelledby="review-cases-title">
      <h2 id="review-cases-title">Notícias analisadas</h2>
      <div className="review-filters">
        {data.rounds&&<label>Rodada<select id="review-round" value={round} onChange={e=>{setRound(e.target.value);setPage(0)}}><option value="all">Todas</option>{data.rounds.map(r=><option key={r.round} value={String(r.round)}>Rodada {r.round}</option>)}</select></label>}
        <label>Decisão<select id="review-decision" value={decision} onChange={e=>{setDecision(e.target.value);setPage(0)}}><option value="all">Todas</option>{Object.entries(statusNames).map(([key,name])=><option key={key} value={key}>{name}</option>)}</select></label>
        <label>Agência<select id="review-agency" value={agency} onChange={e=>{setAgency(e.target.value);setPage(0)}}><option value="all">Todas</option>{agencies.map(id=><option key={id} value={id}>{agencyName(id)}</option>)}</select></label>
      </div>
      <p role="status" id="review-selected">{fmt(rows.length)} notícias neste recorte</p>
      {visible.map(c=><article className="review-case" key={c.case} data-review-case={c.case}>
        <h3><a href={c.url} target="_blank" rel="noopener noreferrer">{c.title}</a></h3>
        <p className="beta04-muted">{c.case} · Rodada {c.round||1} · {c.agencies.map(agencyName).join(", ")} · {c.date} · {c.cohort==="weekly"?"Edição semanal":"Nova agência"}</p>
        {c.review?<><p><strong>{statusNames[c.review.strategicDecision]}</strong></p>
          <dl>
            <dt>Assunto sugerido anteriormente</dt><dd>{categoryName(c.proposedIptc)}</dd>
            <dt>Assunto após revisão assistida</dt><dd>{categoryName(c.review.iptc)}</dd>
            <dt>Temas sugeridos anteriormente</dt><dd>{listNames(c.proposedThemes)} · {modelNames[c.modelStatus]}</dd>
            {c.experimentalThemes&&<><dt>Temas nas regras em teste</dt><dd>{listNames(c.experimentalThemes)}</dd></>}
            <dt>Temas na revisão assistida</dt><dd>{listNames(c.review.themes)}</dd>
          </dl>
          <p>{c.review.reason}</p><p>Evidência no título: <q>{c.review.evidence}</q></p>
        </>:<p>Aguardando revisão contextual.</p>}
      </article>)}
      {rows.length===0&&<p>Nenhuma notícia para essa combinação.</p>}
      <div className="review-pagination"><button type="button" disabled={page===0} onClick={()=>setPage(n=>n-1)}>Anterior</button><span>Página {page+1} de {totalPages}</span><button type="button" disabled={page+1>=totalPages} onClick={()=>setPage(n=>n+1)}>Próxima</button></div>
    </section>
  </div>;
}
