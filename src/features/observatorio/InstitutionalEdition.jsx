import { useState } from "react";
import { Link } from "react-router-dom";
import SiteHeader from "../../shared/layout/SiteHeader";
import SiteFooter from "../../shared/layout/SiteFooter";
import SeoHead from "../../shared/seo/SeoHead";
import { getObservatorioSeo } from "../../shared/seo/seoConfig";
import edition from "./openalex-annual.json";
import catalog from "./institution-categories.json";

const number = new Intl.NumberFormat("pt-BR");
const date = iso => iso.split("-").reverse().join("/");
const volume = value => value == null ? "Sem dados" : number.format(value);
const periodLabel = period => date(period.start) + " a " + date(period.end);
const previousPeriod = {
  start: (Number(edition.start.slice(0, 4)) - 1) + edition.start.slice(4),
  end: (Number(edition.end.slice(0, 4)) - 1) + edition.end.slice(4)
};
const observations = edition.institutions.reduce((sum, item) => sum + item.works, 0);
const institutions = catalog.institutions.map(item => ({
  ...item,
  works: edition.institutions.find(record => record.name === item.name)?.works ?? null,
  previous: null
})).sort((a, b) => (b.works ?? -1) - (a.works ?? -1) || a.name.localeCompare(b.name, "pt-BR"));
function variation(current, previous) {
  if (current == null || previous == null || previous === 0) return "Indisponível";
  const delta = (current - previous) / previous * 100;
  return (delta > 0 ? "+" : "") + delta.toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + "%";
}

export default function InstitutionalEdition() {
  const [category, setCategory] = useState("");
  const [name, setName] = useState("");
  const categoryRows = institutions.filter(item => !category || item.category === category);
  const rows = categoryRows.filter(item => !name || item.name === name);
  const collected = rows.filter(item => item.works != null);
  const total = collected.length ? collected.reduce((sum, item) => sum + item.works, 0) : null;
  const allInstitutions = !category && !name;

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
            <nav className="obs-editions" aria-label="Base de dados">
              <Link to="/observatorio/?dados=instituicoes" aria-current="page">Publicações por instituição</Link>
              <Link to="/observatorio/?dados=piloto">Dados do piloto</Link>
              <Link to="/observatorio/">Exploração acadêmica</Link>
            </nav>
            <h2>Publicações por instituição</h2>
            <p>Volumes da coleta OpenAlex por vínculo institucional.</p>
            <div className="obs-institution-filters">
              <label>Categoria
                <select aria-label="Categoria" value={category} onChange={event => { setCategory(event.target.value); setName(""); }}>
                  <option value="">Todas as categorias</option>
                  {catalog.categories.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
                </select>
              </label>
              <label htmlFor="obs-institution">Instituição
                <select aria-label="Instituição" id="obs-institution" value={name} onChange={event => setName(event.target.value)}>
                  <option value="">Todas as instituições</option>
                  {categoryRows.map(item => <option key={item.name}>{item.name}</option>)}
                </select>
              </label>
              <label>Período disponível
                <select aria-label="Período disponível" defaultValue={edition.start}>
                  <option value={edition.start}>{periodLabel(edition)}</option>
                </select>
              </label>
            </div>
            <p className="obs-institution-period">Comparação com {periodLabel(previousPeriod)}</p>
            <div className="obs-institution-metrics" aria-live="polite">
              <div><span>{allInstitutions ? "Obras únicas coletadas" : "Vínculos institucionais coletados"}</span>
                <strong>{volume(allInstitutions ? edition.uniqueWorks : total)}</strong>
              </div>
              <div><span>Instituições com volume disponível</span><strong>{collected.length} de {rows.length}</strong></div>
              <div><span>Variação entre períodos</span><strong>Indisponível</strong></div>
            </div>
            <p className="obs-institution-note">O período anterior ainda não possui coleta publicada. A variação será calculada quando houver volumes nos dois períodos. Instituições sem coleta aparecem como “Sem dados”.</p>
          </div>
        </section>
        <section className="rd-shell obs-comparison">
          <div className="obs-institution-table" role="region" aria-label="Volumes por instituição" tabIndex={0}>
            <table>
              <caption>Volume de publicações por instituição e período</caption>
              <thead><tr><th scope="col">Instituição</th><th scope="col">Categoria</th>
                <th scope="col">Quantidade<br/>{periodLabel(edition)}</th>
                <th scope="col">Quantidade anterior<br/>{periodLabel(previousPeriod)}</th>
                <th scope="col">Variação em %</th></tr></thead>
              <tbody>{rows.map(item => <tr key={item.name}>
                <th scope="row">{item.name}</th>
                <td>{catalog.categories.find(group => group.id === item.category).name}</td>
                <td>{volume(item.works)}</td><td>{volume(item.previous)}</td>
                <td>{variation(item.works, item.previous)}</td>
              </tr>)}</tbody>
              {rows.length > 0 && <tfoot><tr><th scope="row" colSpan={2}>Total de vínculos coletados</th>
                <td>{volume(total)}</td><td>Sem dados</td><td>Indisponível</td></tr></tfoot>}
            </table>
            {rows.length === 0 && <p className="obs-institution-empty" role="status">Esta categoria ainda não possui instituições cadastradas ou publicações coletadas.</p>}
          </div>
          <p>Uma obra pode ter vínculo com várias instituições. A soma da coleta é de {number.format(observations)} vínculos, correspondentes a {number.format(edition.uniqueWorks)} obras únicas. Os totais filtrados somam vínculos das instituições com dados disponíveis.</p>
          <a className="rd-text-link" href={edition.source}>Consultar o relatório da coleta</a>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
