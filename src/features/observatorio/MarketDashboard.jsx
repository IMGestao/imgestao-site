import {Link} from "react-router-dom";
import edition from "./market-weekly-summary.json";
import "./afp.css";

const format = count => count.toLocaleString("pt-BR");

export default function MarketDashboard() {
  return <div className="market-dashboard afp">
    <div className="afp-heading"><h2>Notícias monitoradas</h2><p>{edition.period} · GDELT</p></div>
    <div className="beta04-kpis">
      <article><span>Notícias únicas</span><strong id="market-kpi-0">{format(edition.total)}</strong><small>URLs distintas na edição</small></article>
      <article><span>Agências</span><strong>{edition.agencies.length}</strong></article>
    </div>
    <section className="beta04-panel" id="market-agencies">
      <h2>Notícias por agência</h2>
      <div className="afp-table"><table><thead><tr><th scope="col">Agência</th><th scope="col">Notícias</th></tr></thead><tbody>
        {edition.agencies.map(agency => <tr key={agency.id}><th scope="row">{agency.name}</th><td>{format(agency.count)}</td></tr>)}
      </tbody></table></div>
    </section>
    <section className="beta04-panel" id="market-categories">
      <h2>Assuntos monitorados</h2>
      <p className="beta04-muted">Classificação automática dos assuntos, com categorias de primeiro nível do IPTC Media Topics.</p>
      <div className="afp-table"><table><thead><tr><th scope="col">Assunto</th><th scope="col">Notícias</th></tr></thead><tbody>
        {edition.categories.map(category => <tr key={category.label}><th scope="row">{category.name}</th><td>{format(category.count)}</td></tr>)}
      </tbody></table></div>
    </section>
    <section className="beta04-panel" id="market-references">
      <h2>Relevância para a IM</h2>
      <p className="beta04-muted">As incidências por tema são candidatas. A lista de notícias da edição semanal aguarda validação para exibição.</p>
      <Link to="/observatorio/temas/?origem=mercado">Abrir temas estratégicos</Link>
    </section>
    <section className="beta04-panel" id="market-editorial-references" aria-labelledby="market-editorial-heading">
          <h2 id="market-editorial-heading">Referências editoriais</h2>
          <p><a href="https://www.estadao.com.br/educacao/blog-fundacao-vanzolini/workflows-o-que-sao-e-como-estruturar-fluxos-de-trabalho/" target="_blank" rel="noopener noreferrer">Workflows: o que são e como estruturar fluxos de trabalho</a></p>
          <p className="beta04-muted">Estadão · Blog Fundação Vanzolini · Governança e gestão · Gestão de Processos</p>
          <p className="beta04-muted">Seleção manual, fora dos indicadores da edição semanal.</p>
        </section>
  </div>;
}
