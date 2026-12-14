import AcademicDashboard from "./AcademicDashboard";
import MarketDashboard from "./MarketDashboard";
import { useMemo, useState, useSyncExternalStore } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import SiteHeader from "../../shared/layout/SiteHeader";
import SiteFooter from "../../shared/layout/SiteFooter";
import SeoHead from "../../shared/seo/SeoHead";
import { getObservatorioSeo } from "../../shared/seo/seoConfig";
import { publicacoes } from "../insights/data/publicacoes";
import { axes, topics } from "./topics";
import edition from "./pilot.json";
import { defaultPeriod, formatPeriod, getComparison, getPeriodError, periodDays } from "./simulatedPeriods";
import "./observatorio.css";

const format = value => Number(value).toLocaleString("pt-BR");
const percent = value => (value * 100).toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + "%";
const referenceDays = periodDays(defaultPeriod);
const axisSlugs = ["estrategia-e-execucao", "governanca-e-gestao", "transformacao-organizacional-e-digital"];
const originLabels = { all: "Todas as origens", academic: "Conhecimento Acadêmico", market: "Informações de Mercado" };
const subscribe = () => () => {};
const clientReady = () => true;
const serverReady = () => false;

// Valores FICTÍCIOS exclusivos da demonstração de layout. Nunca são publicados como métricas coletadas.
// A soma dos 19 totais para 12 meses é 16.396, conforme a referência visual fornecida.
const demo = {
  "TOP-013": [840, 1250, 1800],
  "TOP-017": [620, 680, 4483],
  "TOP-001": [480, 720, 1200],
  "TOP-014": [390, 810, 1050],
  "TOP-015": [350, 580, 750],
  "TOP-002": [350, 518, 920],
  "TOP-007": [370, 460, 805],
  "TOP-008": [390, 420, 790],
  "TOP-009": [340, 450, 760],
  "TOP-010": [360, 415, 755],
  "TOP-011": [340, 400, 705],
  "TOP-012": [300, 410, 680],
  "TOP-016": [310, 380, 680],
  "TOP-003": [340, 330, 650],
  "TOP-004": [320, 330, 615],
  "TOP-005": [290, 330, 590],
  "TOP-006": [260, 320, 580],
  "TOP-018": [230, 280, 530],
  "TOP-019": [210, 223, 450]
};
function dataset(topic, pilot, days, comparison, origin) {
  if (pilot) return { topic, academic: edition.topics[topic.id].crossref, market: edition.topics[topic.id]["google-news"] };

  const [academicTotal, marketTotal, previousTotal] = demo[topic.id];
  const academic = Math.round(academicTotal * days / referenceDays);
  const market = Math.round(marketTotal * days / referenceDays);
  // A segunda janela histórica usa uma projeção fictícia de 90% da primeira.
  const historicalTotal = comparison.yearsBack === 1 ? previousTotal : Math.round(previousTotal * .9);
  const previous = Math.round(historicalTotal * comparison.days / comparison.referenceDays);
  // Na demonstração, o histórico por origem mantém a proporção do total de referência.
  const previousAcademic = Math.round(previous * academicTotal / (academicTotal + marketTotal));
  const previousMarket = previous - previousAcademic;
  const selectedPrevious = origin === "all" ? previous : origin === "academic" ? previousAcademic : previousMarket;
  const current = origin === "all" ? academic + market : origin === "academic" ? academic : market;
  const currentAverage = current / days;
  const previousAverage = selectedPrevious / comparison.days;
  const change = previousAverage > 0 ? (currentAverage - previousAverage) / previousAverage : null;

  return { topic, academic, market, previous: selectedPrevious, change };
}
function amount(row, origin) { return origin === "all" ? row.academic + row.market : row[origin]; }

export default function ObservatorioPage() {
  const [params] = useSearchParams();
  const hydrated = useSyncExternalStore(subscribe, clientReady, serverReady);
  if (hydrated && params.get("dados") === "instituicoes") return <Navigate replace to="/observatorio/" />;
  if (hydrated && params.get("dados") === "mercado") return <MarketDashboard/>;
  if (hydrated && params.get("dados") === "piloto") return <Dashboard params={params} hydrated={hydrated}/>;
  return <AcademicDashboard/>;
}

function Dashboard({params,hydrated}) {
  const pilot = hydrated && params.get("dados") === "piloto";
  const axis = hydrated ? axisSlugs.indexOf(params.get("eixo")) : -1;
  const [dates, setDates] = useState({ draft: defaultPeriod, applied: defaultPeriod });
  const [comparisonYear, setComparisonYear] = useState(null);
  const periodError = getPeriodError(dates.draft);
  const days = periodDays(dates.applied);
  const comparison = useMemo(() => getComparison(dates.applied, comparisonYear), [dates.applied, comparisonYear]);

  function updateDate(field, value) {
    setDates(({draft, applied}) => {
      const next = { ...draft, [field]: value };
      return { draft: next, applied: getPeriodError(next) ? applied : next };
    });
  }

  const [origin,setOrigin] = useState("all");
  const [order,setOrder] = useState("count");
  const [chosen,setChosen] = useState("TOP-013");
  const sourceRows = useMemo(() => topics.map(topic => dataset(topic, pilot, days, comparison, origin)), [pilot, days, comparison, origin]);
  const filtered = sourceRows.filter(r=>axis<0 || r.topic.axis===axis);
  const canSortByVariation = !pilot;
  const activeOrder = order === "variation" && !canSortByVariation ? "count" : order;
  const rows = [...filtered].sort((a,b)=>{
    if (activeOrder === "variation") {
      const difference = (b.change ?? -Infinity) - (a.change ?? -Infinity);
      if (difference) return difference;
    }
    if (activeOrder === "count") {
      const difference = amount(b,origin)-amount(a,origin);
      if (difference !== 0) return difference;
    }
    return a.topic.name.localeCompare(b.topic.name,"pt-BR");
  });
  const selected = filtered.find(row=>row.topic.id===chosen) || rows[0];
  const topic = selected.topic;
  const selectedCount = amount(selected,origin);
  const universe = sourceRows.reduce((sum,row)=>sum+amount(row,origin),0);
  const currentDenominator = universe || 1;
  const maximum = Math.max(1,...rows.map(row=>amount(row,origin)));
  const columns = origin==="all" ? ["academic","market"] : [origin];
  const change = canSortByVariation ? selected.change : null;
  const article = publicacoes.find(a=>a.slug===topic.slug);
  const linkTo = (isPilot,index) => {
    const query = new URLSearchParams();
    if(isPilot) query.set("dados","piloto");
    if(index>=0) query.set("eixo",axisSlugs[index]);
    return "/observatorio/" + (query.size ? "?"+query : "");
  };
  return <div className="rd-page obs-page obs-dashboard-v4">
    <SeoHead config={getObservatorioSeo()}/>
    <SiteHeader/>
    <main className="obs">
      <section className="obs-dark">
        <div className="rd-shell">
          <div className="obs-hero">
            <div className="obs-overline">INSIGHTS <span>/</span> PAINEL INTERATIVO</div>
            <h1>Observatório IM</h1>
            <p>Compare publicações acadêmicas e de mercado por tema estratégico.</p>
          </div>
          <nav className="obs-editions" aria-label="Base de dados">
            <Link to="/observatorio/">Exploração acadêmica</Link><Link to="/observatorio/?dados=mercado">Informações de mercado</Link>
            <Link to={linkTo(false,-1)} aria-current={!pilot?"page":undefined}>Painel temático</Link>
            <Link to={linkTo(true,-1)} aria-current={pilot?"page":undefined}>Dados do piloto</Link>
          </nav>
          <p className="obs-data-disclosure" role="note">
            {pilot ? <>Dados reais do piloto im-f06-v1: {format(edition.sources.crossref)} registros Crossref e {format(edition.sources["google-news"])} notícias Google News. {format(edition.suggested)} publicações com sugestões automáticas, ainda não validadas. As janelas das origens são diferentes e não permitem comparação temporal.</>
              : <><strong>Demonstração visual:</strong> números, percentuais e períodos inteiramente simulados. Não representam publicações coletadas nem resultados consolidados do IM Knowledge Hub.</>}
          </p>
          <nav className="obs-axis-nav" aria-label="Explorar por eixo estratégico">
            {["Todos os eixos", ...axes].map((name,position) => {
              const i=position-1;
              return <Link key={name} to={linkTo(pilot,i)} aria-current={axis===i?"page":undefined} style={{"--axis-color": i<0?"#d2b078": ["#91c7fa","#78d9c3","#cab4f7"][i]}}>
                <small>{i<0?"19 temas": "Eixo 0"+position+" · "+topics.filter(t=>t.axis===i).length+" temas"}</small>
                <strong>{name}</strong>
              </Link>;
            })}
          </nav>
          <section className="obs-inline-filters" aria-label="Filtros do Observatório">
            <div className="obs-inline-filter">
              <span>Período {pilot ? "do piloto" : "simulado"}</span>
              {pilot ? <span className="obs-filter-locked">Janelas originais</span>
                : <div className="obs-period-dates" role="group" aria-label="Período simulado">
                    <label>Início
                      <input type="date" required min={defaultPeriod.start} max={defaultPeriod.end}
                        value={dates.draft.start} aria-invalid={Boolean(periodError)}
                        aria-describedby={periodError ? "obs-period-error" : undefined}
                        onChange={event => updateDate("start", event.target.value)}/>
                    </label>
                    <label>Fim
                      <input type="date" required min={defaultPeriod.start} max={defaultPeriod.end}
                        value={dates.draft.end} aria-invalid={Boolean(periodError)}
                        aria-describedby={periodError ? "obs-period-error" : undefined}
                        onChange={event => updateDate("end", event.target.value)}/>
                    </label>
                    {periodError && <p className="obs-period-error" id="obs-period-error" role="alert">{periodError}</p>}
                  </div>}
            </div>
            <div className="obs-inline-filter">
              <span>Origem</span>
              <div className="obs-chip-group" role="group" aria-label="Origem das informações">
                {Object.entries(originLabels).map(([value,name])=><button type="button" key={value} aria-pressed={origin===value} onClick={()=>setOrigin(value)}>{name}</button>)}
              </div>
            </div>
          </section>
          <div className="obs-layout">
            <section className="obs-leaderboard" aria-labelledby="obs-chart-title">
              <div className="obs-board-heading">
                <h2 id="obs-chart-title">Publicações por tema</h2>
                <p>Selecione um tema para ver os detalhes.</p>
                <div className="obs-subline">
                  {filtered.length} de {filtered.length} temas
                  {pilot ? " · Contagens do piloto por origem" : <span className="obs-comparison-summary">
                    {formatPeriod(dates.applied)}{canSortByVariation && <> vs. {formatPeriod(comparison.period)}</>}
                  </span>}
                </div>
                {!pilot && <label className="obs-period-comparison">
                  Ano de comparação
                  <select value={comparison.year} disabled={!canSortByVariation} title="Ano de término do período de comparação"
                    onChange={event => setComparisonYear(Number(event.target.value))}>
                    {comparison.years.map(year => <option key={year} value={year}>{year}</option>)}
                  </select>
                </label>}
              </div>
              <div className="obs-legend-toolbar">
                <div className="obs-chart-legend">{columns.map(column=><span key={column}><i className={"obs-legend-dot "+column} aria-hidden="true"/>{originLabels[column]}</span>)}</div>
                <label>Ordenar por: <select aria-label="Ordenar por" value={activeOrder} onChange={event=>setOrder(event.target.value)}>
                  <option value="count">Publicações</option>
                  <option value="name">Nome do tema</option>
                  <option value="variation" disabled={!canSortByVariation}>Variação em %</option>
                </select></label>
              </div>
              <div className="obs-leaderboard-table">
                <div className="obs-leaderboard-head" aria-hidden="true">
                  <span>Tema</span><span>Publicações</span><span>% do total</span><span>Variação em %</span>
                </div>
                <div id="topic-bars" className="obs-leaderboard-rows">
                  {rows.map(row=>{
                    const count=amount(row,origin);
                    const delta = canSortByVariation ? row.change : null;
                    return <button key={row.topic.id} type="button" className="obs-leaderboard-row" aria-label={row.topic.name} aria-pressed={topic.id===row.topic.id} onClick={()=>setChosen(row.topic.id)}>
                      <span className="obs-leaderboard-topic">
                        <span>{row.topic.name}</span>
                        <span className="obs-bar-track" aria-hidden="true">
                          {columns.map(column=><span className={"obs-bar-fill "+column} key={column} style={{width: (row[column]/maximum*100)+"%"}}/>)}
                        </span>
                      </span>
                      <strong className="obs-leaderboard-number">{format(count)}</strong>
                      <span className="obs-leaderboard-share">{percent(count/currentDenominator)}</span>
                      <span className={"obs-trend "+(delta===null?"neutral":delta>0?"positive":delta<0?"negative":"neutral")}>{delta===null?"Indisp.":(delta>0?"+":"")+percent(delta)}</span>
                    </button>;
                  })}
                </div>
              </div>
              <div className="obs-board-footer">
                <p>{pilot?"% do total de sugestões temáticas por tema (pode haver múltiplos temas por publicação). Variação temporal indisponível.":
                  <>
                    % do total: participação nas {format(universe)} incidências temáticas simuladas dos 19 temas.<br/>
                    Variação: diferença percentual entre as médias diárias dos períodos simulados. Histórico por origem simulado proporcionalmente ao total.
                  </>}</p>
              </div>
            </section>
            <aside className="obs-detail" id="tema-detalhes" aria-labelledby="theme" aria-live="polite">
              <div className="obs-detail-kicker">TEMA SELECIONADO</div>
              <div className="obs-detail-axis">{axes[topic.axis]}</div>
              <h2 id="theme">{topic.name}</h2>
              <p className="obs-detail-definition">{topic.definition}</p>
              <div className="obs-detail-highlight">
                <small>{pilot?"TOTAL DE SUGESTÕES":"TOTAL DE PUBLICAÇÕES (SIMULADO)"}</small>
                <strong>{format(selectedCount)}</strong>
                <div><span>Participação no total</span><b>{percent(selectedCount/currentDenominator)}</b></div>
              </div>
              <div className="obs-detail-comparison">
                <h3>Comparação entre períodos</h3>
                {change===null ? <p className="obs-no-comparison">{pilot?"Indisponível: as fontes do piloto não possuem janelas mensais equivalentes.":"Indisponível: não há publicações no período de comparação."}</p> : <>
                  <div><span>{formatPeriod(dates.applied)}</span><b>{format(selectedCount)}</b></div>
                  <div><span>{formatPeriod(comparison.period)}</span><b>{format(selected.previous)}</b></div>
                  <div className={"obs-detail-delta "+(change>=0?"positive":"negative")}>{change>0?"+":""}{percent(change)} · {selectedCount-selected.previous>=0?"+":""}{format(selectedCount-selected.previous)} publicações no total</div>
                </>}
              </div>
              <div className="obs-detail-origins">
                {columns.map(column=><div key={column}><span><i className={"obs-legend-dot "+column} aria-hidden="true"/>{originLabels[column]}</span><b>{format(selected[column])}</b></div>)}
              </div>
              {article && <div className="obs-reading"><small>LEITURA RELACIONADA</small><Link to={"/insights/"+article.slug}>{article.titulo}</Link></div>}
            </aside>
          </div>
          <p className="obs-legal-note">{pilot?"Classificação automática exploratória. Não equivale a relevância validada.":"Prévia funcional com valores fictícios. Indicadores reais serão integrados após validação das bases Bronze, Silver e Gold."}</p>
        </div>
      </section>
    </main>
    <SiteFooter/>
  </div>;
}
