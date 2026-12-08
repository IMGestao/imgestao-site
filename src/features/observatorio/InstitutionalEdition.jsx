import { useState } from "react";
import { Link } from "react-router-dom";
import SiteHeader from "../../shared/layout/SiteHeader";
import SiteFooter from "../../shared/layout/SiteFooter";
import SeoHead from "../../shared/seo/SeoHead";
import { getObservatorioSeo } from "../../shared/seo/seoConfig";
import edition from "./openalex-annual.json";

const number = new Intl.NumberFormat("pt-BR");
const date = iso => iso.split("-").reverse().join("/");
const institutions = [...edition.institutions].sort((a, b) => b.works - a.works);
const observations = institutions.reduce((sum, item) => sum + item.works, 0);

export default function InstitutionalEdition() {
  const [name, setName] = useState("");
  const rows = name ? institutions.filter(item => item.name === name) : institutions;
  const count = name ? rows[0].works : edition.uniqueWorks;

  return (
    <div className="rd-page obs-page">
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
            <nav className="obs-editions" aria-label="Base de dados">
              <Link to="/observatorio/?dados=instituicoes" aria-current="page">Publicações por instituição</Link>
              <Link to="/observatorio/?dados=piloto">Dados do piloto</Link>
              <Link to="/observatorio/">Demonstração</Link>
            </nav>
            <h2>Publicações por instituição</h2>
            <p>OpenAlex · {date(edition.start)} a {date(edition.end)}</p>
            <label htmlFor="obs-institution">Instituição</label>
            <select id="obs-institution" value={name} onChange={event => setName(event.target.value)}>
              <option value="">Todas as instituições</option>
              {institutions.map(item => <option key={item.name}>{item.name}</option>)}
            </select>
            <p className="obs-works-count" aria-live="polite" aria-atomic="true">
              <strong>{number.format(count)}</strong> obras {name ? "vinculadas à instituição" : "únicas nas " + institutions.length + " instituições"}
            </p>
          </div>
        </section>
        <section className="rd-shell obs-comparison">
          <table>
            <caption>Obras com vínculo institucional no período</caption>
            <thead><tr><th scope="col">Instituição</th><th scope="col">Obras</th></tr></thead>
            <tbody>{rows.map(item => <tr key={item.name}>
              <th scope="row">{item.name}</th><td>{number.format(item.works)}</td>
            </tr>)}</tbody>
          </table>
          <p>Uma obra com participação de duas instituições conta uma vez para cada uma e uma única vez no total geral.
            {" "}Por isso, a soma das contagens institucionais é de {number.format(observations)}.</p>
          <a className="rd-text-link" href={edition.source}>Consultar o relatório da coleta</a>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
