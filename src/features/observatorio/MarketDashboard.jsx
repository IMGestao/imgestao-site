import {useState} from "react";
import {Link} from "react-router-dom";
import PeriodFilter from "./PeriodFilter";
import AfpReferences from "./AfpReferences";
import {formatMonth} from "./periodFormat";
import {topics,axes,colors} from "./topics";
import data from "./afp-display.json";
import {readEdition,seriesFor} from "./afpMetrics";
import "./afp.css";

const edition=readEdition(data,topics);
const {months}=edition;
const fmt=n=>n.toLocaleString("pt-BR");
const pct=(v,n)=>n?(v/n).toLocaleString("pt-BR",{style:"percent",minimumFractionDigits:2,maximumFractionDigits:2}):"Indisponível";

 // Aggregate snapshot from Actions run 50727817769, artifact 17406438610.
const pilotRows=[
["Arte, cultura e mídia",3,4,6,8,12],["Conflitos, guerra e paz",0,0,0,0,2],
["Crime, justiça e direito",2,3,5,6,9],["Desastres e acidentes",5,9,14,16,17],
["Economia, negócios e finanças",1,2,2,3,13],["Educação",1,1,1,1,4],
["Meio ambiente",2,2,2,2,2],["Saúde",5,5,5,5,5],["Interesse humano",0,0,1,1,2],
["Trabalho e emprego",0,2,2,2,3],["Política",24,31,37,39,48],
["Religião",1,1,1,2,2],["Ciência e tecnologia",1,2,2,3,10],
["Sociedade",1,3,5,5,26],["Esportes",17,18,19,20,20],["Meteorologia",5,5,5,5,5],
["Estilo de vida e lazer",0,0,0,0,0]];
const evidenceLabels=["Muito alta","Alta ou superior","Moderada ou superior","Baixa ou superior","Todas (inclui evidência insuficiente)"];
function MarketTopicPilot(){
  const [level,setLevel]=useState(4);
  const rows=pilotRows.map(r=>({name:r[0],n:r[level+1]})).sort((a,b)=>b.n-a.n);
  const total=rows.reduce((s,r)=>s+r.n,0);
  return <section className="beta04-panel" id="market-topic-discovery">
    <h2>Market Topic Discovery</h2>
    <p className="beta04-muted">Piloto experimental independente do recorte AFP anual: 180 publicações, seis agências, 01/11/2026. mmBERT, título e descrição, categorias jornalísticas inspiradas nas raízes IPTC.</p>
    <label htmlFor="market-pilot-evidence">Evidência semântica mínima</label>
    <select id="market-pilot-evidence" value={level} onChange={e=>setLevel(Number(e.target.value))}>{evidenceLabels.map((v,i)=><option key={v} value={i}>{v}</option>)}</select>
    <div className="beta04-kpis" aria-live="polite"><article><span>Amostra</span><strong>180</strong></article><article><span>Incluídas no filtro</span><strong>{total}</strong></article><article><span>Cobertura</span><strong>{pct(total,180)}</strong></article></div>
    <h3>Categoria predominante</h3>
    {rows.map(r=><div className="afp-row" key={r.name}><span>{r.name}</span><span><i style={{background:"#78d9c3",width:r.n/Math.max(1,rows[0].n)*100+"%"}}/></span><strong>{r.n}</strong></div>)}
    <h3>Evidência semântica (faixas exclusivas)</h3>
    <p>Muito alta: 68; alta: 20; moderada: 19; baixa: 11; insuficiente: 62.</p>
    <p className="beta04-muted">A categoria predominante é provisória. Evidência não equivale a precisão validada. Snapshot agregado do benchmark; não altera indicadores estratégicos nem os filtros AFP. <a href="https://github.com/IMGestao/imgestao-site/actions/runs/50727817769">Origem do processamento</a>.</p>
  </section>;
}

export default function MarketDashboard(){
  const [channel,setChannel]=useState("all"),[axis,setAxis]=useState(-1),[topic,setTopic]=useState(-1);
  const [start,setStart]=useState(0),[end,setEnd]=useState(11),[volume,setVolume]=useState(false);
  const rows=seriesFor(edition,start,end,channel);
  const hit=r=>topic>=0?r.counts[topic]:axis>=0?r.axes[axis]:r.matches;
  const sum=fn=>rows.reduce((s,r)=>s+fn(r),0);
  const urls=sum(r=>r.urls),matches=sum(hit);
  const label=topics[topic]?.name||axes[axis]||"Todos os temas";
  const ranking=topics.map((t,i)=>({...t,i,n:sum(r=>r.counts[i])})).filter(t=>axis<0||axis===t.axis).sort((a,b)=>b.n-a.n||a.i-b.i);
  const value=r=>volume?r.urls:hit(r);
  const max=Math.max(1,...rows.map(value));
  const clear=()=>{setChannel("all");setAxis(-1);setTopic(-1);setStart(0);setEnd(11);setVolume(false)};
  const chooseAxis=i=>{setAxis(i);setTopic(-1);setVolume(false)};
  const chooseTopic=i=>{setTopic(i);setVolume(false)};
  return <div className="market-dashboard afp">
    <div className="afp-heading"><h2>Agence France-Presse <span>AFP</span></h2><p>Piloto de mercado · {formatMonth(months[start])} a {formatMonth(months[end])}</p></div>
    <MarketTopicPilot/>
    <div className="beta04-layout">
      <aside className="beta04-filters"><details open><summary>Filtros de exploração</summary>
        <label htmlFor="market-source">Local de publicação</label>
        <select id="market-source" value={channel} onChange={e=>setChannel(e.target.value)}><option value="all">Todos os canais</option><option value="0">Domínios da AFP</option><option value="1">Outros sites com crédito AFP</option></select>
        <PeriodFilter months={months} start={start} end={end} onStart={setStart} onEnd={setEnd}/>
        <label htmlFor="market-axis">Eixo estratégico</label><select id="market-axis" value={axis} onChange={e=>chooseAxis(+e.target.value)}><option value="-1">Todos os eixos</option>{axes.map((a,i)=><option key={a} value={i}>{a}</option>)}</select>
        <label htmlFor="market-theme">Tema</label><select id="market-theme" value={topic} onChange={e=>chooseTopic(+e.target.value)}><option value="-1">Todos os temas</option>{topics.map((t,i)=>(axis<0||t.axis===axis)&&<option key={t.id} value={i}>{t.name}</option>)}</select>
        <button type="button" className="beta04-reset" onClick={clear}>Limpar filtros</button>
      </details></aside>
      <div className="beta04-content">
        <div className="beta04-kpis" aria-live="polite">{[
          ["URLs observadas",fmt(urls),"No canal e período"],
          ["URLs com correspondência",fmt(matches),label],
          ["Participação",pct(matches,urls),"Das URLs observadas"],
          ["Meses com registros",rows.filter(r=>r.urls>0).length+" de "+rows.length,"Cobertura do canal"]
        ].map(([name,n,note],i)=><article key={name}><span>{name}</span><strong id={"market-kpi-"+i}>{n}</strong><small>{note}</small></article>)}</div>
        <section className="beta04-panel" id="market-evolution">
          <div className="afp-head"><h2>Evolução mensal</h2><div className="afp-switch">{["Correspondências","URLs observadas"].map((v,i)=><button type="button" key={v} aria-pressed={volume===!!i} onClick={()=>setVolume(!!i)}>{v}</button>)}</div></div>
          <p className="beta04-muted">{volume?"Todos os títulos do canal selecionado":label}</p>
          <div className="afp-plot">{rows.map(r=><div key={r.month} className="afp-column" title={formatMonth(r.month)+" · "+fmt(value(r))}>
            <strong>{fmt(value(r))}</strong><i style={{height:(value(r)/max*130)+"px",background:volume?"#91c7fa":"#78d9c3"}}/><span>{formatMonth(r.month).slice(0,3)} <small>{r.month.slice(2,4)}</small></span>
          </div>)}</div>
          <details className="afp-table"><summary>Ver valores mensais</summary><table><thead><tr><th>Mês</th><th>URLs</th><th>Com correspondência</th><th>Participação</th></tr></thead><tbody>{rows.map(r=><tr key={r.month}><th scope="row">{formatMonth(r.month)}</th><td>{fmt(r.urls)}</td><td>{fmt(hit(r))}</td><td>{pct(hit(r),r.urls)}</td></tr>)}</tbody></table></details>
        </section>
        <section className="beta04-panel"><h2>Correspondências por eixo</h2>
          <div className="afp-axes">{axes.map((a,i)=><button key={a} type="button" aria-pressed={axis===i} style={{"--accent":colors[i]}} onClick={()=>chooseAxis(axis===i?-1:i)}>{a}<strong>{fmt(sum(r=>r.axes[i]))}</strong></button>)}</div>
        </section>
        <section className="beta04-panel" id="market-themes"><div className="afp-head"><h2>Incidências por tema</h2><Link to="/observatorio/temas/?origem=mercado">Abrir temas estratégicos</Link></div>
          <p className="beta04-muted">Selecione um tema para ver sua evolução. Os valores abaixo usam o período, o canal e o eixo selecionados.</p>
          {ranking.map(t=><button type="button" className="afp-row" key={t.id} aria-pressed={topic===t.i} onClick={()=>chooseTopic(topic===t.i?-1:t.i)}><span>{t.name}</span><span><i style={{background:colors[t.axis],width:t.n/Math.max(1,ranking[0].n)*100+"%"}}/></span><strong>{fmt(t.n)}</strong></button>)}
        </section>
        <AfpReferences key={[start,end,channel,axis,topic].join("|")} id="market-references" title="Notícias e referências individuais" edition={edition} expected={matches} filters={{start:months[start],end:months[end],channel,axis:axis<0?null:axis,topic:topic<0?null:topics[topic].id}}/>
        <details className="beta04-panel"><summary>Fonte e critérios de contagem</summary>
          <p>Fonte: <a href="https://blog.gdeltproject.org/announcing-the-gdelt-article-list-rss-feed/">GDELT Article List</a>. Cada URL distinta por domínio conta uma vez, no primeiro mês observado no período anual. A data pode ser de publicação ou detecção. Uma mesma notícia em sites diferentes conta separadamente.</p>
          <p>O recorte inclui afp.com e seus subdomínios, além de páginas de outros sites cujo campo de autoria indica exclusivamente AFP, Agence France-Presse ou Agence France Presse. A cobertura é parcial. Zero indica ausência de registros no recorte.</p>
          <p>A classificação procura termos nos títulos em português, inglês, espanhol, francês, alemão e italiano. Um título pode corresponder a mais de um tema. A revisão semântica está pendente.</p>
        </details>
      </div>
    </div>
  </div>;
}
