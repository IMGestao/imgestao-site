import { useState } from "react";
import { Link } from "react-router-dom";
import SiteHeader from "../../shared/layout/SiteHeader";
import SiteFooter from "../../shared/layout/SiteFooter";
import SeoHead from "../../shared/seo/SeoHead";
import { getObservatorioSeo } from "../../shared/seo/seoConfig";
import data from "./academic-coverage.json";

const number = new Intl.NumberFormat("pt-BR");

export default function AcademicCoverage() {
  const [start, setStart] = useState(data.monthly[0].month);
  const [end, setEnd] = useState(data.monthly.at(-1).month);
  const rows = data.monthly.filter(item => item.month >= start && item.month <= end);
  const total = rows.reduce((sum, item) => sum + item.works, 0);

  function changeStart(event) {
    const value = event.target.value;
    setStart(value);
    if (value > end) setEnd(value);
  }
  function changeEnd(event) {
    const value = event.target.value;
    setEnd(value);
    if (value < start) setStart(value);
  }

  return (
    <div className="rd-page obs-page obs-institutions">
      <SeoHead config={getObservatorioSeo()} />
      <SiteHeader />
      <main className="obs">
        <section className="obs-dark">
          <div className="rd-shell">
            <nav className="obs-crumb" aria-label="Caminho de navegação">
              <Link to="/">Início</Link><span aria-hidden="true">/</span>
              <Link to="/insights">Insights</Link><span aria-hidden="true">/</span>
              <span aria-current="page">Observatório IM</span>
            </nav>
            <div className="obs-heading"><h1>Observatório IM</h1></div>
            <p>Beta 0.3 — Conhecimento Acadêmico auditado</p>
            <nav className="obs-editions" aria-label="Base de dados">
              <Link to="/observatorio/" aria-current="page">Cobertura acadêmica</Link>
              <Link to="/observatorio/?dados=instituicoes">Publicações por instituição</Link>
            </nav>
            <p className="obs-data-disclosure">Cobertura anual: {number.format(data.uniqueWorks)} publicações únicas, {data.institutionCount} instituições. Classificação temática e informações de mercado ainda indisponíveis.</p>
            <div className="obs-institution-filters" role="group" aria-label="Período de publicação">
              <div>
                <label htmlFor="obs-period-start">Início</label>
                <select id="obs-period-start" value={start} onChange={changeStart}>
                  {data.monthly.map(item => <option key={item.month} value={item.month}>{item.month}</option>)}
                </select>
              </div>
              <div>
                <label htmlFor="obs-period-end">Fim</label>
                <select id="obs-period-end" value={end} onChange={changeEnd}>
                  {data.monthly.map(item => <option key={item.month} value={item.month}>{item.month}</option>)}
                </select>
              </div>
            </div>
            <div className="obs-institution-metrics" aria-live="polite" aria-atomic="true">
              <div><span>Publicações no período</span><strong id="obs-period-total">{number.format(total)}</strong></div>
              <div><span>Meses selecionados</span><strong>{rows.length}</strong></div>
              <div><span>Variação anual</span><strong>Indisponível</strong></div>
            </div>
          </div>
        </section>
        <section className="rd-shell obs-comparison">
          <div className="obs-institution-table" role="region" aria-label="Série mensal de publicações" tabIndex={0}>
            <table id="obs-monthly-coverage">
              <caption>Publicações únicas por mês</caption>
              <thead><tr><th scope="col">Mês</th><th scope="col">Publicações únicas</th></tr></thead>
              <tbody>{rows.map(item => <tr key={item.month}><th scope="row">{item.month}</th><td>{number.format(item.works)}</td></tr>)}</tbody>
            </table>
          </div>
          <p>Comparação anual indisponível. A cobertura de 48 instituições refere-se à edição anual, não ao período filtrado.</p>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
