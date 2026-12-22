import AfpReferences from "./AfpReferences";
import {residualCount} from "./marketResidual";
import {formatMonth} from "./periodFormat";

const fmt=n=>n.toLocaleString("pt-BR");
export default function OtherMarketNews({edition,start,end,channel="all",id}){
  const filters={start:edition.months[start],end:edition.months[end],channel};
  const expected=residualCount(edition,filters);
  return <section className="beta04-panel" id={id}>
    <details>
      <summary><strong>Outras notícias</strong> · {fmt(expected)} URLs sem correspondência lexical</summary>
      <p className="beta04-muted">Categoria complementar aos três eixos; não compõe as incidências dos 19 temas. Ausência de correspondência lexical não significa ausência de relevância estratégica. Recorte histórico, {formatMonth(filters.start)} a {formatMonth(filters.end)}.</p>
      <div className="afp-table"><table><thead><tr><th scope="col">Mês</th><th scope="col">Sem correspondência lexical</th></tr></thead><tbody>{edition.months.slice(start,end+1).map(month=><tr key={month}><th scope="row">{formatMonth(month)}</th><td>{fmt(residualCount(edition,{start:month,end:month,channel}))}</td></tr>)}</tbody></table></div>
      <AfpReferences key={[start,end,channel].join("|")} id={id+"-references"} title="Matérias e links de outras notícias" edition={edition} expected={expected} filters={filters} residual/>
    </details>
  </section>;
}
