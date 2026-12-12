BEGIN;
INSERT INTO im_axes (id,label) VALUES
  ('AX-01', 'Estratégia e execução'),
  ('AX-02', 'Governança e gestão'),
  ('AX-03', 'Transformação organizacional e digital');
INSERT INTO im_topics (id,axis_id,label) VALUES
  ('TOP-001', 'AX-01', 'Estratégia Empresarial'),
  ('TOP-002', 'AX-01', 'Planejamento Estratégico'),
  ('TOP-003', 'AX-01', 'Eficiência Operacional'),
  ('TOP-004', 'AX-01', 'Produtividade'),
  ('TOP-005', 'AX-01', 'Execução Estratégica'),
  ('TOP-006', 'AX-01', 'Gestão de Portfólio'),
  ('TOP-007', 'AX-02', 'Governança Corporativa'),
  ('TOP-008', 'AX-02', 'Governança de Dados'),
  ('TOP-009', 'AX-02', 'Gestão de Riscos'),
  ('TOP-010', 'AX-02', 'Liderança'),
  ('TOP-011', 'AX-02', 'Gestão de Processos'),
  ('TOP-012', 'AX-02', 'Compliance'),
  ('TOP-013', 'AX-03', 'Inteligência Artificial'),
  ('TOP-014', 'AX-03', 'Transformação Digital'),
  ('TOP-015', 'AX-03', 'Agentic AI'),
  ('TOP-016', 'AX-03', 'Automação'),
  ('TOP-017', 'AX-03', 'Inovação'),
  ('TOP-018', 'AX-03', 'Gestão da Mudança'),
  ('TOP-019', 'AX-03', 'Process Mining');
COMMIT;
