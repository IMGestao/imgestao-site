import { useMemo, useState, useSyncExternalStore } from "react";
import { Link, useSearchParams } from "react-router-dom";
import SiteHeader from "../../shared/layout/SiteHeader";
import SiteFooter from "../../shared/layout/SiteFooter";
import SeoHead from "../../shared/seo/SeoHead";
import { getObservatorioSeo } from "../../shared/seo/seoConfig";
import { publicacoes } from "../insights/data/publicacoes";
import { axes, topics } from "./topics";
import edition from "./pilot.json";
import InstitutionalEdition from "./InstitutionalEdition";
import "./observatorio.css";

const format = value => Number(value).toLocaleString("pt-BR");
const percent = value => (value * 100).toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + "%";
const monthLabels = { 3: ["abr/2026–jun/2026", "abr/2025–jun/2025"], 6: ["jan/2026–jun/2026", "jan/2025–jun/2025"], 12: ["jul/2025–jun/2026", "jul/2024–jun/2025"] };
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
function scale(value, months) { return Math.round(value * months / 12); }
function dataset(topic, pilot, months) {
  if (pilot) return { topic, academic: edition.topics[topic.id].crossref, market: edition.topics[topic.id]["google-news"], previous: null };
  const [a,m,previous] = demo[topic.id];
  return { topic, academic: scale(a,months), market: scale(m,months), previous: scale(previous,months) };
}
function amount(row, origin) { return origin === "all" ? row.academic + row.market : row[origin]; }
function variation(current,previous) { return previous > 0 ? (current-previous)/previous : null; }

export default function ObservatorioPage() {
  const [params] = useSearchParams();
  const hydrated = useSyncExternalStore(subscribe, clientReady, serverReady);
  if (hydrated && params.get("dados") === "instituicoes") return <InstitutionalEdition />;
  return <Dashboard params={params} hydrated={hydrated}/>;
}

function Dashboard({params,hydrated}) {
  const pilot = hydrated && params.get("dados") === "piloto";
  const axis = hydrated ? axisSlugs.indexOf(params.get("eixo")) : -1;
  const [months,setMonths] = useState(12);
  const [origin,setOrigin] = useState("all");
  const [order,setOrder] = useState("count");
  const [chosen,setChosen] = useState("TOP-013");
  const sourceRows = useMemo(() => topics.map(t=>dataset(t,pilot,months)),[pilot,months]);
  const filtered = sourceRows.filter(r=>axis<0 || r.topic.axis===axis);
  const canSortByVariation = !pilot && origin === "all";
  const activeOrder = order === "variation" && !canSortByVariation ? "count" : order;
  const rows = [...filtered].sort((a,b)=>{
    if (activeOrder === "variation") {
      const difference = variation(amount(b,origin),b.previous) - variation(amount(a,origin),a.previous);
      if (difference !== 0) return difference;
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
  const currentPrevious = pilot || origin!=="all" ? null : selected.previous;
  const change = currentPrevious===null ? null : variation(selectedCount,currentPrevious);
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
            <Link to={linkTo(false,-1)} aria-current={!pilot?"page":undefined}>Painel temático</Link>
            <Link to={linkTo(true,-1)} aria-current={pilot?"page":undefined}>Dados do piloto</Link>
            <Link to="/observatorio/?dados=instituicoes">Publicações por instituição</Link>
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
                : <div className="obs-chip-group" role="group" aria-label="Período simulado">
                    {[3,6,12].map(value=><button key={value} type="button" aria-pressed={months===value} onClick={()=>setMonths(value)}>{value} meses</button>)}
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
                <div className="obs-subline">{filtered.length} de {filtered.length} temas · {pilot?"Contagens do piloto por origem": monthLabels[months][0]+" vs. "+monthLabels[months][1]}</div>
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
                    const delta=pilot||origin!=="all"?null:variation(count,row.previous);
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
                    Variação: comparação fictícia entre períodos equivalentes.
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
                {change===null ? <p className="obs-no-comparison">{pilot?"Indisponível: as fontes do piloto não possuem janelas mensais equivalentes.":"Indisponível para origem isolada: a demonstração não contém históricos separados por fonte."}</p> : <>
                  <div><span>{monthLabels[months][0]}</span><b>{format(selectedCount)}</b></div>
                  <div><span>{monthLabels[months][1]}</span><b>{format(currentPrevious)}</b></div>
                  <div className={"obs-detail-delta "+(change>=0?"positive":"negative")}>{change>0?"+":""}{percent(change)} · {selectedCount-currentPrevious>=0?"+":""}{format(selectedCount-currentPrevious)} publicações</div>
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
