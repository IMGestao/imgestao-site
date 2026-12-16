import {formatMonth} from "./periodFormat";
import coverage from "./market-coverage.json";

const indexStatus = {
  index_observed: "Detectado no índice",
  sample_not_observed: "Sem registro na amostra",
  archive_gap: "Verificação com lacunas",
  unverified: "Índice ainda não verificado",
};

function dailyIndexStatus(archive, source) {
  const observed = archive.daysObserved[source];
  if (observed === undefined || archive.daysRead === 0) return "Índice ainda não verificado";
  if (observed === 0) return `Sem registro em ${archive.daysRead} dias lidos`;
  return `Detectado em ${observed} de ${archive.daysRead} dias lidos`;
}

export default function MarketCoverage({sources, validatedMonths}) {
  const archive = coverage.dailyArchive;
  const sample = coverage.sample;
  const doc = coverage.doc;
  const editorial = coverage.editorial;
  const validatedMonth = validatedMonths.includes(coverage.month);
  const detectedSources = sources.filter(source => archive?.daysObserved[source.id] > 0).length;

  return (
    <section className="beta04-panel" id="market-coverage" aria-labelledby="market-coverage-title">
      <h2 id="market-coverage-title">Cobertura do piloto · {formatMonth(coverage.month)}</h2>
      {archive && <p className="beta04-muted">
        {archive.name} · {archive.daysRead} de {archive.daysExpected} arquivos diários lidos.
        {archive.daysRead < archive.daysExpected && " Há lacunas na leitura do arquivo."}
        {" "}{detectedSources} de {sources.length} domínios candidatos apareceram no índice. A contagem registra dias de presença por domínio.
      </p>}
      {sample && <p className="beta04-muted">
        {sample.name} · {sample.windowsRead} intervalos de 15 minutos lidos.
        {sample.windowsMissing > 0 && ` ${sample.windowsMissing} intervalos sem leitura confirmada.`}
      </p>}
      {doc && <p className="beta04-muted">
        GDELT DOC · O limite de requisições interrompeu a sondagem em {sources.find(source => source.id === doc.blockedSource)?.name ?? doc.blockedSource}. Os outros {doc.notAttempted} veículos ficaram sem consulta nessa execução.
      </p>}
      <p>O diagnóstico cobre os veículos do catálogo, independentemente dos filtros acima. As verificações medem presença no índice. A ausência nos arquivos lidos deixa a cobertura em aberto. O corpus mensal exige data de publicação conferida, deduplicação, classificação temática e validação dos direitos de uso.</p>
      <h3 id="market-editorial-title">Validação editorial</h3>
      {!validatedMonth && <p>Nenhum dos 15 veículos completou a validação editorial de novembro. A checagem cruzada confirmou datas de publicação em amostras de Ars Technica, Canaltech e The Register. Os indicadores dependem da cobertura mensal, da autorização de uso e da validação temática.</p>}
      <p><a href={editorial.evidence}>Consultar fontes e critérios da validação editorial</a></p>
      <table aria-labelledby="market-editorial-title">
        <thead>
          <tr><th scope="col">Veículo</th><th scope="col">Índice GDELT</th><th scope="col">Corpus editorial do mês</th></tr>
        </thead>
        <tbody>
          {sources.map(({id, name}) => (
            <tr key={id} data-coverage-source={id}>
              <th scope="row">{name}</th>
              <td>
                {archive && <div>Arquivo diário · {dailyIndexStatus(archive, id)}</div>}
                {sample && <div>Amostra de 15 min · {indexStatus[sample.sources[id] ?? "unverified"]}</div>}
              </td>
              <td>
                <strong>{validatedMonth ? "Validado" : "Validação pendente"}</strong>
                {!validatedMonth && <div className="beta04-muted">{editorial.reasons[id]}</div>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <ul>
        {coverage.evidence.map(({url, label}) => <li key={url}><a href={url}>{label}</a></li>)}
      </ul>
    </section>
  );
}
