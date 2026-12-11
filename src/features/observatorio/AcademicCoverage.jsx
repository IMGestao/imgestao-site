import {useState} from "react";
import {Link} from "react-router-dom";
import SiteHeader from "../../shared/layout/SiteHeader";
import SiteFooter from "../../shared/layout/SiteFooter";
import SeoHead from "../../shared/seo/SeoHead";
import {getObservatorioSeo} from "../../shared/seo/seoConfig";
import data from "./academic-coverage.json";
const fmt=n=>n.toLocaleString("pt-BR");
export default function AcademicCoverage(){
  const [start,setStart]=useState(data.monthly[0].month);
  const [end,setEnd]=useState(data.monthly.at(-1).month);
  const rows=data.monthly.filter(x=>x.month>=start&&x.month<=end);
  return <div className="rd-page obs-page"><SeoHead config={getObservatorioSeo()}/><SiteHeader/><main className="obs"><section className="obs-dark"><div className="rd-shell"><div className="obs-hero"><h1>Observatório IM</h1><p>Beta 0.3 — Conhecimento Acadêmico auditado</p></div><nav className="obs-editions"><Link to="/observatorio/?dados=instituicoes">Publicações por instituição</Link></nav><p className="obs-data-disclosure">Cobertura anual: {fmt(data.uniqueWorks)} publicações únicas, {data.institutionCount} instituições. Classificação temática e informações de mercado ainda indisponíveis.</p><label>Início <select value={start} onChange={e=>{setStart(e.target.value);if(e.target.value>end)setEnd(e.target.value)}}>{data.monthly.map(x=><option key={x.month}>{x.month}</option>)}</select></label> <label>Fim <select value={end} onChange={e=>{setEnd(e.target.value);if(e.target.value<start)setStart(e.target.value)}}>{data.monthly.map(x=><option key={x.month}>{x.month}</option>)}</select></label><h2>Publicações no período: {fmt(rows.reduce((s,x)=>s+x.works,0))}</h2><table><thead><tr><th>Mês</th><th>Publicações únicas</th></tr></thead><tbody>{rows.map(x=><tr key={x.month}><td>{x.month}</td><td>{fmt(x.works)}</td></tr>)}</tbody></table><p>Comparação anual indisponível.</p></div></section></main><SiteFooter/></div>;
}
