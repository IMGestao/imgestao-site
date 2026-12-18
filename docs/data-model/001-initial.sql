-- Executar em banco novo. O executor deve habilitar FKs em cada conexão.
PRAGMA foreign_keys = ON;
BEGIN IMMEDIATE;
CREATE TABLE collection_sources (id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL UNIQUE);
CREATE TABLE collection_runs (
  id TEXT PRIMARY KEY NOT NULL, source_id TEXT NOT NULL REFERENCES collection_sources,
  started_at TEXT NOT NULL, finished_at TEXT, window_start TEXT, window_end TEXT,
  status TEXT NOT NULL CHECK(status IN ('running','complete','partial','failed')),
  CHECK(window_start IS NULL OR window_end IS NULL OR window_start <= window_end)
);
CREATE TABLE publishers (id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL);
CREATE TABLE sources (id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL);
CREATE TABLE countries (code TEXT PRIMARY KEY NOT NULL CHECK(code GLOB '[A-Z][A-Z]'));
CREATE TABLE institutions (id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL, ror TEXT UNIQUE);
CREATE TABLE authors (id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL, orcid TEXT UNIQUE);
CREATE TABLE publications (
  publication_id TEXT PRIMARY KEY NOT NULL,
  doi TEXT UNIQUE CHECK(doi IS NULL OR (doi=lower(trim(doi)) AND doi GLOB '10.*/*')),
  openalex_id TEXT UNIQUE, title TEXT NOT NULL CHECK(length(trim(title))>0),
  publication_date TEXT CHECK(publication_date IS NULL OR (
    publication_date GLOB '[0-9][0-9][0-9][0-9]' OR
    (length(publication_date) IN (7,10) AND substr(publication_date,1,7) GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'
     AND substr(publication_date,6,2) BETWEEN '01' AND '12'
     AND (length(publication_date)=7 OR (substr(publication_date,8) GLOB '-[0-9][0-9]' AND date(publication_date,'+0 days') IS publication_date))))),
  publication_type TEXT, language TEXT, source_id TEXT REFERENCES sources, publisher_id TEXT REFERENCES publishers,
  cited_by_count INTEGER CHECK(typeof(cited_by_count) IN ('null','integer') AND cited_by_count>=0),
  open_access INTEGER CHECK(open_access IN (0,1)), canonical_url TEXT, updated_at TEXT NOT NULL
);
CREATE INDEX publications_by_date ON publications(publication_date DESC, publication_id);
CREATE TABLE observations (
  run_id TEXT NOT NULL REFERENCES collection_runs, external_id TEXT NOT NULL,
  publication_id TEXT NOT NULL REFERENCES publications, collected_at TEXT NOT NULL,
  artifact_hash TEXT NOT NULL CHECK(length(artifact_hash)=64 AND artifact_hash NOT GLOB '*[^0-9a-f]*'),
  record_locator TEXT NOT NULL, eligible INTEGER CHECK(eligible IN (0,1)), window_status TEXT,
  PRIMARY KEY(run_id,external_id)
);
CREATE INDEX observations_by_publication ON observations(publication_id,collected_at);
CREATE TABLE publication_authors (
  publication_id TEXT NOT NULL REFERENCES publications, author_id TEXT NOT NULL REFERENCES authors,
  position INTEGER NOT NULL CHECK(position>0), PRIMARY KEY(publication_id,author_id), UNIQUE(publication_id,position)
);
CREATE TABLE publication_institutions (
  publication_id TEXT NOT NULL REFERENCES publications, institution_id TEXT NOT NULL REFERENCES institutions,
  PRIMARY KEY(publication_id,institution_id)
);
CREATE TABLE publication_countries (
  publication_id TEXT NOT NULL REFERENCES publications, country_code TEXT NOT NULL REFERENCES countries,
  PRIMARY KEY(publication_id,country_code)
);
CREATE TABLE terms (
  id TEXT PRIMARY KEY NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('topic','keyword')),
  vocabulary TEXT NOT NULL, label TEXT NOT NULL
);
CREATE TABLE publication_terms (
  publication_id TEXT NOT NULL REFERENCES publications, term_id TEXT NOT NULL REFERENCES terms,
  PRIMARY KEY(publication_id,term_id)
);
CREATE TABLE im_axes (id TEXT PRIMARY KEY NOT NULL, label TEXT NOT NULL UNIQUE);
CREATE TABLE im_topics (
  id TEXT PRIMARY KEY NOT NULL, axis_id TEXT NOT NULL REFERENCES im_axes, label TEXT NOT NULL UNIQUE
);
CREATE TABLE classifications (
  publication_id TEXT NOT NULL REFERENCES publications, topic_id TEXT NOT NULL REFERENCES im_topics,
  classifier_version TEXT NOT NULL, taxonomy_version TEXT NOT NULL, decided_at TEXT NOT NULL,
  score REAL CHECK(score BETWEEN 0 AND 1), evidence TEXT NOT NULL CHECK(length(trim(evidence))>0),
  status TEXT NOT NULL CHECK(status IN ('candidate','accepted','rejected')),
  PRIMARY KEY(publication_id,topic_id,classifier_version,taxonomy_version,decided_at)
);
CREATE TABLE publication_relationships (
  subject_id TEXT NOT NULL REFERENCES publications, predicate TEXT NOT NULL,
  object_id TEXT NOT NULL REFERENCES publications, run_id TEXT NOT NULL REFERENCES collection_runs,
  PRIMARY KEY(subject_id,predicate,object_id,run_id), CHECK(subject_id<>object_id)
);
CREATE TABLE analytical_indicators (
  id TEXT PRIMARY KEY NOT NULL, metric TEXT NOT NULL, definition_version TEXT NOT NULL,
  period_start TEXT NOT NULL, period_end TEXT NOT NULL, edition TEXT NOT NULL,
  filters_json TEXT NOT NULL CHECK(json_valid(filters_json)), value REAL, CHECK(period_start<=period_end)
);
CREATE TABLE indicator_inputs (
  indicator_id TEXT NOT NULL REFERENCES analytical_indicators, publication_id TEXT NOT NULL REFERENCES publications,
  PRIMARY KEY(indicator_id,publication_id)
);
CREATE VIEW accepted_current AS
SELECT * FROM (
  SELECT c.*, row_number() OVER (
    PARTITION BY publication_id,topic_id ORDER BY decided_at DESC,classifier_version DESC,taxonomy_version DESC
  ) AS seq FROM classifications c
) WHERE seq=1 AND status='accepted';

CREATE VIEW publication_export_v1 AS
SELECT p.publication_id,p.publication_date,json_object(
    'schema_version', 1,
    'publication_id', p.publication_id,
    'openalex_id', p.openalex_id,
    'doi', p.doi,
    'title', p.title,
    'publication_date', p.publication_date,
    'publication_type', p.publication_type,
    'authors', (SELECT json_group_array(json_object('id',id,'name',name)) FROM (
      SELECT a.id,a.name FROM publication_authors x JOIN authors a ON a.id=x.author_id
      WHERE x.publication_id=p.publication_id ORDER BY x.position
    )),
    'institutions', (SELECT json_group_array(json_object('id',id,'name',name)) FROM (
      SELECT a.id,a.name FROM publication_institutions x JOIN institutions a ON a.id=x.institution_id
      WHERE x.publication_id=p.publication_id ORDER BY a.id
    )),
    'countries', (SELECT json_group_array(country_code) FROM (
      SELECT country_code FROM publication_countries WHERE publication_id=p.publication_id ORDER BY country_code
    )),
    'source', (SELECT json_object('id',id,'name',name) FROM sources WHERE id=p.source_id),
    'publisher', (SELECT json_object('id',id,'name',name) FROM publishers WHERE id=p.publisher_id),
    'language', p.language,
    'topics', (SELECT json_group_array(json_object('id',id,'name',label)) FROM (
      SELECT t.id,t.label FROM publication_terms x JOIN terms t ON t.id=x.term_id
      WHERE x.publication_id=p.publication_id AND t.kind='topic' ORDER BY t.id
    )),
    'keywords', (SELECT json_group_array(json_object('id',id,'name',label)) FROM (
      SELECT t.id,t.label FROM publication_terms x JOIN terms t ON t.id=x.term_id
      WHERE x.publication_id=p.publication_id AND t.kind='keyword' ORDER BY t.id
    )),
    'cited_by_count', p.cited_by_count,
    'open_access', json(CASE p.open_access WHEN 1 THEN 'true' WHEN 0 THEN 'false' ELSE 'null' END),
    'canonical_url', p.canonical_url,
    'collection_source', (SELECT json_group_array(source_id) FROM (
      SELECT DISTINCT r.source_id FROM observations o JOIN collection_runs r ON r.id=o.run_id
      WHERE o.publication_id=p.publication_id ORDER BY r.source_id
    )),
    'collected_at', (SELECT min(collected_at) FROM observations WHERE publication_id=p.publication_id),
    'updated_at', p.updated_at,
    'im_axis', (SELECT json_group_array(axis_id) FROM (
      SELECT DISTINCT t.axis_id FROM accepted_current c JOIN im_topics t ON t.id=c.topic_id
      WHERE c.publication_id=p.publication_id ORDER BY t.axis_id
    )),
    'im_topics', (SELECT json_group_array(topic_id) FROM (
      SELECT topic_id FROM accepted_current WHERE publication_id=p.publication_id ORDER BY topic_id
    )),
    'classification_score', (SELECT max(score) FROM accepted_current WHERE publication_id=p.publication_id)
  ) AS document
FROM publications p
WHERE EXISTS (SELECT 1 FROM observations WHERE publication_id=p.publication_id);

PRAGMA user_version = 1;
COMMIT;
