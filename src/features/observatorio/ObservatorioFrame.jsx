import {Link} from "react-router-dom";
import SiteHeader from "../../shared/layout/SiteHeader";
import SiteFooter from "../../shared/layout/SiteFooter";
import SeoHead from "../../shared/seo/SeoHead";
import {getObservatorioSeo} from "../../shared/seo/seoConfig";
import "./beta04.css";
export default function ObservatorioFrame({strategic=false,market=false,children}){
  return <div className={"rd-page obs-page"+(strategic?" obs-dashboard-v4":"")}><SeoHead config={getObservatorioSeo(strategic)}/><SiteHeader/>
    <main className="obs beta04"><div className="beta04-shell">
      <nav className="obs-crumb" aria-label="Caminho de navegação"><Link to="/">Início</Link><span>/</span><Link to="/insights">Insights</Link><span>/</span><Link to="/observatorio/">Observatório IM</Link><span>/</span><span aria-current="page">{strategic?"Temas estratégicos":"Inteligência do conhecimento"}</span></nav>
      <div className="beta04-heading obs-workspace-heading"><div><p className="beta04-kicker">IM Knowledge Hub · Beta 0.4</p><h1>Observatório IM</h1><p className="obs-workspace-title">{strategic?"Temas estratégicos":"Inteligência do conhecimento"}</p></div><nav className="beta04-nav obs-workspace-nav" aria-label="Páginas do Observatório"><Link to="/observatorio/temas/" aria-current={strategic?"page":undefined}>Temas estratégicos</Link><Link to="/observatorio/" aria-current={!strategic?"page":undefined}>Inteligência do conhecimento</Link></nav></div>
      {!strategic&&<div className="obs-source-switch"><div><span className="obs-source-caption">Origem do conhecimento</span><p>Escolha a visão para explorar publicações e tendências.</p></div><nav className="beta04-nav obs-source-nav" aria-label="Modos de exploração"><Link to="/observatorio/" preventScrollReset aria-current={!market?"page":undefined}>Exploração acadêmica</Link><Link to="/observatorio/?dados=mercado" preventScrollReset aria-current={market?"page":undefined}>Informações de mercado</Link></nav></div>}
      {children}
    </div></main><SiteFooter/></div>;
}
