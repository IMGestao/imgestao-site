import { useState, useSyncExternalStore } from "react";
import { Link, useSearchParams } from "react-router-dom";
import SiteHeader from "../../shared/layout/SiteHeader";
import SiteFooter from "../../shared/layout/SiteFooter";
import SeoHead from "../../shared/seo/SeoHead";
import { getObservatorioSeo } from "../../shared/seo/seoConfig";
import { publicacoes } from "../insights/data/publicacoes";
import { axes, colors, topics } from "./topics";
import edition from "./pilot.json";
import InstitutionalEdition from "./InstitutionalEdition";
import "./observatorio.css";

const format = value => value.toLocaleString("pt-BR");
const dateLabel = iso => iso.split("-").reverse().join("/");
const axisSlugs = ["estrategia-e-execucao", "governanca-e-gestao", "transformacao-organizacional-e-digital"];
const originLabels = { all: "Todas as origens", academic: "Conhecimento Acadêmico", market: "Informações de Mercado" };
const demoAnnual = {
  "TOP-013": [840, 1250],
  "TOP-017": [620, 680],
  "TOP-001": [480, 720],
  "TOP-007": [310, 450],
  "TOP-011": [240, 180],
  "TOP-014": [390, 810]
};
// Somente demonstração da interface. Não extrapolar os dados reais do piloto.
function counts(topic, pilot, months) {
  if (pilot) return { academic: edition.topics[topic.id].crossref, market: edition.topics[topic.id]["google-news"] };
  const [academic, market] = demoAnnual[topic.id] || [Math.round(topic.count * .45), topic.count - Math.round(topic.count * .45)];
  return { academic: Math.round(academic * months / 12), market: Math.round(market * months / 12) };
}
const totalFor = (row, origin) => origin === "all" ? row.academic + row.market : row[origin];
const subscribe = () => () => {};
const clientReady = () => true;
const serverReady = () => false;

export default function ObservatorioPage() {
  const [params] = useSearchParams();
  const hydrated = useSyncExternalStore(subscribe, clientReady, serverReady);
  if (hydrated && params.get("dados") === "instituicoes") return <InstitutionalEdition />;
  return <ThematicEdition params={params} hydrated={hydrated} />;
}

function ThematicEdition({ params, hydrated }) {
  const axis = hydrated ? axisSlugs.indexOf(params.get("eixo")) : -1;
  const pilot = hydrated && params.get("dados") === "piloto";
  const [months, setMonths] = useState(12);
  const [origin, setOrigin] = useState("all");
  const [chosen, select] = useState("TOP-013");
  const [order, setOrder] = useState("count");
  function viewLink(isPilot, index) {
    const query = new URLSearchParams();
    if (isPilot) query.set("dados", "piloto");
    if (index >= 0) query.set("eixo", axisSlugs[index]);
    return "/observatorio/" + (query.size ? "?" + query : "");
  }
  const rows = topics.filter(t => axis < 0 || t.axis === axis)
    .map(topic => ({ topic, ...counts(topic, pilot, months) }))
    .sort((a, b) => (order === "count" ? totalFor(b, origin) - totalFor(a, origin) : 0)
      || a.topic.name.localeCompare(b.topic.name, "pt-BR"));
  const selected = rows.find(row => row.topic.id === chosen) || rows[0];
  const topic = selected.topic;
  const maximum = Math.max(1, ...rows.map(row => totalFor(row, origin)));
  const article = publicacoes.find(a => a.slug === topic.slug);
  const columns = origin === "all" ? ["academic", "market"] : [origin];

  return (
    <div className="rd-page obs-page">
      <SeoHead config={getObservatorioSeo()} />
      <SiteHeader />
      <main className="obs">
        <section className="obs-dark">
          <div className="rd-shell">
            <div className="obs-topbar">
              <nav className="obs-crumb" aria-label="Caminho de navegação">
                <Link to="/">Início</Link><span aria-hidden="true">/</span>
                <Link to="/insights">Insights</Link><span aria-hidden="true">/</span>
                <span aria-current="page">Observatório IM</span>
              </nav>
              <p className="obs-version">{pilot ? "Piloto · Classificação automática" : "Beta 0.3.0 · Dados exclusivamente demonstrativos"}</p>
            </div>
            <div className="obs-heading"><h1>Observatório IM</h1></div>
            <nav className="obs-editions" aria-label="Base de dados">
              <Link to="/observatorio/?dados=instituicoes">Publicações por instituição</Link>
              <Link to={viewLink(true, axis)} aria-current={pilot ? "page" : undefined}>Dados do piloto</Link>
              <Link to={viewLink(false, axis)} aria-current={!pilot ? "page" : undefined}>Demonstração</Link>
            </nav>
            {pilot ? <p className="obs-edition-info">
              {format(edition.sources.crossref)} artigos da Crossref ({dateLabel(edition.start)} a {dateLabel(edition.end)})
              {" e "}{format(edition.sources["google-news"])} notícias do Google News coletadas em {dateLabel(edition.newsDate)}.
              {" "}{format(edition.suggested)} publicações receberam sugestões de tema. As origens têm coberturas diferentes e não constituem uma série mensal comparável.
            </p> : <p className="obs-edition-info">Explore a incidência de temas estratégicos no conhecimento acadêmico e nas informações de mercado. Os valores e recortes de período são ilustrativos, não correspondem a uma série histórica real.</p>}
            <nav className="obs-axis-nav" aria-label="Explorar por eixo estratégico">
              {["Todos os eixos", ...axes].map((label, position) => {
                const index = position - 1;
                const count = index < 0 ? topics.length : topics.filter(t => t.axis === index).length;
                return <Link key={label} to={viewLink(pilot, index)} aria-current={axis === index ? "page" : undefined}
                  style={{ "--axis-color": colors[index] || "#edc98e" }}>
                  <small>{index < 0 ? "Visão geral" : "Eixo 0" + position} · {count} temas</small><span>{label}</span>
                </Link>;
              })}
            </nav>
            <div className="obs-dashboard">
              <section className="obs-filter-panel" aria-label="Filtros dos indicadores">
                {!pilot ? <fieldset>
                  <legend>Período</legend>
                  <div className="obs-period-options">
                    {[3, 6, 12].map(value => <button type="button" key={value} aria-pressed={months === value}
                      onClick={() => setMonths(value)}>{value} meses</button>)}
                  </div>
                </fieldset> : <div className="obs-fixed-period"><strong>Período</strong><p>Janela original de cada fonte</p></div>}
                <fieldset>
                  <legend>Origem das informações</legend>
                  <div className="obs-origin-options">
                    {Object.entries(originLabels).map(([value, label]) => <label key={value}>
                      <input type="radio" name="obs-origin" value={value} checked={origin === value}
                        onChange={() => setOrigin(value)} />{label}
                    </label>)}
                  </div>
                </fieldset>
              </section>
              <div className="obs-grid obs-dashboard-grid">
                <section className="obs-chart" aria-labelledby="obs-chart-title">
                  <div className="obs-chart-heading">
                    <div><h2 id="obs-chart-title">Publicações por tema</h2>
                      <p>{rows.length} temas · {pilot ? "Cobertura do piloto" : "Últimos " + months + " meses (simulação)"}</p>
                    </div>
                    <label>Ordenar por
                      <select value={order} onChange={event => setOrder(event.target.value)}>
                        <option value="count">Publicações</option><option value="name">Nome do tema</option>
                      </select>
                    </label>
                  </div>
                  <div id="topic-bars" className="obs-bars" aria-label="Comparação de temas">
                    {rows.map(row => <button className="obs-bar-row" key={row.topic.id} type="button"
                      aria-label={row.topic.name} aria-pressed={topic.id === row.topic.id} onClick={() => select(row.topic.id)}>
                      <span className="obs-bar-label"><span>{row.topic.name}</span><strong>{format(totalFor(row, origin))}</strong></span>
                      <span className="obs-bar-track" aria-hidden="true">
                        {columns.map(column => <span key={column} className={"obs-bar-fill " + column}
                          style={{ width: (row[column] / maximum * 100) + "%" }} />)}
                      </span>
                    </button>)}
                  </div>
                  <div className="obs-chart-legend">
                    {columns.map(column => <span key={column}><i className={"obs-legend-dot " + column} aria-hidden="true"/>{originLabels[column]}</span>)}
                  </div>
                  <p className="obs-chart-note">{pilot ? "Contagens de sugestões por fonte. Um conteúdo pode estar associado a mais de um tema." : "Valores exclusivamente ilustrativos. Os períodos são simulados proporcionalmente; não representam dados coletados."}</p>
                </section>
                <section className="obs-panel" id="tema-detalhes" tabIndex="-1" aria-live="polite" aria-labelledby="theme"
                  style={{ "--selected-axis": colors[topic.axis] }}>
                  <p id="category">{axes[topic.axis]}</p>
                  <h2 id="theme">{topic.name}</h2>
                  <p>{topic.definition}</p>
                  <div className="obs-selected-total"><small>{originLabels[origin]}</small><strong>{format(totalFor(selected, origin))}</strong></div>
                  <dl>
                    {columns.map(column => <div key={column}><dt>{originLabels[column]}</dt><dd>{format(selected[column])}</dd></div>)}
                  </dl>
                  <small>{pilot ? "Sugestões automáticas, ainda não validadas." : "Simulação de indicadores."}</small>
                  {article && <div className="obs-reading"><small>Leitura relacionada</small><Link to={"/insights/" + article.slug}>{article.titulo}</Link></div>}
                </section>
              </div>
            </div>
          </div>
        </section>
        <section className="rd-shell obs-comparison">
          <details>
            <summary>Consultar tabela de dados</summary>
            <table>
              <caption>{pilot ? "Sugestões por fonte" : "Dados simulados"} · {axis < 0 ? "Todos os eixos" : axes[axis]}</caption>
              <thead><tr><th scope="col">Tema</th>{columns.map(column => <th key={column} scope="col">{originLabels[column]}</th>)}
                {origin === "all" && <th scope="col">Total</th>}</tr></thead>
              <tbody id="list">{rows.map(row => <tr key={row.topic.id}>
                <th scope="row"><button type="button" aria-pressed={topic.id === row.topic.id} onClick={() => select(row.topic.id)}>{row.topic.name}</button></th>
                {columns.map(column => <td key={column}>{format(row[column])}</td>)}
                {origin === "all" && <td>{format(totalFor(row, origin))}</td>}
              </tr>)}</tbody>
            </table>
          </details>
          <Link className="rd-text-link" to="/insights">Voltar ao acervo de Insights</Link>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
