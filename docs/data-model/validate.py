"""Valida o modelo em memória. Uso: python validate.py CAMINHO_DA_BASE_HISTORICA"""
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

directory = Path(__file__).resolve().parent
raw = Path(sys.argv[1]).read_bytes()
digest = hashlib.sha256(raw).hexdigest()
assert digest == 'e1d100e2e6187c32be1434a3359882b136e8cfc466a561b1408f3607c7be980f'
records = json.loads(raw.decode('utf-8-sig'))
db = sqlite3.connect(':memory:')
for script in ('001-initial.sql', 'taxonomy-v1.sql'):
    db.executescript((directory / script).read_text())
schema = json.loads((directory / 'publication-v1.schema.json').read_text())
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema, format_checker=FormatChecker())
assert db.execute('PRAGMA user_version').fetchone() == (1,)
assert db.execute('SELECT count(*) FROM im_topics GROUP BY axis_id ORDER BY axis_id').fetchall() == [(6,), (6,), (7,)]

def utc(value):
    return datetime.fromisoformat(value).astimezone(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')

times = [utc(r['DataColeta']) for r in records]
db.execute("INSERT INTO collection_sources VALUES ('crossref','Crossref')")
db.execute("INSERT INTO collection_runs VALUES ('historico','crossref',?,?, '2025-11-29','2026-11-28','complete')", (min(times), max(times)))
for i, (r, stamp) in enumerate(zip(records, times)):
    doi = r['DOI'].lower().strip()
    pid = 'doi:' + doi
    db.execute('INSERT OR IGNORE INTO sources VALUES (?,?)', (r['FonteID'], r['Periodico']))
    db.execute('INSERT INTO publications(publication_id,doi,title,publication_date,publication_type,source_id,canonical_url,updated_at) VALUES (?,?,?,?,?,?,?,?)',
               (pid, doi, r['Titulo'], r['Data'], r['Tipo'], r['FonteID'], r['URL'], stamp))
    db.execute('INSERT INTO observations VALUES (?,?,?,?,?,?,?,?)',
               ('historico', doi, pid, stamp, digest, '/' + str(i), r['ElegivelIndicador'], r['SituacaoData']))
assert db.execute('SELECT count(*),sum(eligible),sum(window_status="LIMITE_INCERTO") FROM observations').fetchone() == (1923,1790,58)
assert db.execute('SELECT length(publication_date),count(*) FROM publications GROUP BY 1 ORDER BY 1').fetchall()==[(7,1095),(10,828)]
count = 0
for (body,) in db.execute('SELECT document FROM publication_export_v1 ORDER BY publication_date DESC,publication_id'):
    validator.validate(json.loads(body))
    count += 1
assert count == 1923
print('Base real: 1923 DOI e documentos válidos, 1790 elegíveis, 58 incertos, 1095 datas mensais e 828 diárias.')

# Casos relacionais isolados. Não integram a medição da base histórica.
db.execute('SAVEPOINT fixtures')
pid = 'fixture'
stamp = '2026-01-01T00:00:00.000000Z'
db.execute('INSERT INTO publications(publication_id,title,updated_at) VALUES (?,?,?)',(pid,'Ensaio',stamp))
for n in range(2):
    ident = str(n)
    db.execute('INSERT INTO institutions VALUES (?,?,NULL)',(ident,'Instituição '+ident))
    db.execute('INSERT INTO publication_institutions VALUES (?,?)',(pid,ident))
    db.execute('INSERT INTO authors VALUES (?,?,NULL)',(ident,'Autor '+ident))
    db.execute('INSERT INTO publication_authors VALUES (?,?,?)',(pid,ident,2-n))
    db.execute('INSERT INTO collection_sources VALUES (?,?)',(ident,'Fonte '+ident))
    db.execute("INSERT INTO collection_runs VALUES (?,?,?,NULL,NULL,NULL,'complete')",(ident,ident,stamp))
    db.execute('INSERT INTO observations VALUES (?,?,?,?,?,?,NULL,NULL)',(ident,'ext',pid,stamp,'a'*64,'/0'))
    db.execute("INSERT INTO classifications VALUES (?,?, 'v1','v1',?,0.8,'ensaio','accepted')",(pid,['TOP-001','TOP-019'][n],stamp))
def export():
    body = json.loads(db.execute('SELECT document FROM publication_export_v1 WHERE publication_id=?',(pid,)).fetchone()[0])
    validator.validate(body)
    return body
body = export()
assert len(body['institutions']) == 2 and body['collection_source']==['0','1']
assert [a['id'] for a in body['authors']]==['1','0'] and body['im_axis']==['AX-01','AX-03']
assert body['classification_score']==0.8 and len(body['im_topics'])==2
db.execute("INSERT INTO classifications VALUES (?, 'TOP-019','v2','v1','2026-02-01T00:00:00.000000Z',NULL,'revisão','rejected')",(pid,))
assert export()['im_topics']==['TOP-001']
for sql,args in [
    ('UPDATE publications SET publication_date=? WHERE publication_id=?',('2026-02-30',pid)),
    ('UPDATE publications SET doi=? WHERE publication_id=?',(records[0]['DOI'].lower(),pid)),
    ('INSERT INTO publication_institutions VALUES (?,?)',(pid,'missing')),
    ('INSERT INTO publication_institutions VALUES (?,?)',(pid,'0'))]:
    try:
        db.execute(sql,args)
    except sqlite3.IntegrityError:
        continue
    raise AssertionError(sql)
db.execute('ROLLBACK TO fixtures')
assert db.execute('PRAGMA foreign_key_check').fetchall()==[]
assert db.execute('PRAGMA integrity_check').fetchone()==('ok',)
print('Ensaios isolados: múltiplas origens, instituições, autores e eixos, revisão de decisão, datas e integridade aprovados.')
