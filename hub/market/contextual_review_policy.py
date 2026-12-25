"""Experimental title-context rules, frozen before round-two reference review."""
import re
from hub.market import agency_week_gold as g

VERSION = "contextual-title-guards-v1"
ORG = re.compile(r"\b(?:empresas?|empresarial|companhia|companhias|corporate|corporations?|companies|company|business|firms?|organizational|organisational|organization|organisation|organizacion|organizaciones|unternehmens?\w*|konzern\w*|geschaft\w*|betriebs\w*|betriebe|factory|factories|industrial|workforce|empleados|funcionarios|hospital\w*|schools?|escolas?|bildungsplattform|sacs?)\b")
PUBLIC = re.compile(r"\b(?:government|governo|gobierno|president\w*|presiden\w*|minister\w*|parliament|parlamento|congres\w*|congress|senate|senado|elections?|eleicoes|eleccion\w*|cop30|cop31)\b")
PATTERNS = {
"TOP-001": r"\b(?:business strategy|corporate strategy|competitive positioning|estrategia empresarial|estrategia de negocios|estrategia corporativa|wettbewerbsstrategie|stellt geschaft neu auf|restructures? its business|reorganiza\w* (?:o |su )?negocio)\b",
"TOP-002": r"\b(?:strategic planning|corporate planning|planejamento estrategico|planificacion estrategica|plan estrategico|strategische planung|strategischer plan)\b",
"TOP-003": r"\b(?:operational efficiency|eficiencia operacional|eficiencia operativa|waste reduction|cost cutting|cost cuts|cut costs|cuts costs|reduce costs|reducing costs|cost reduction|reducao de custos|reduzir custos|reducir.{0,35}costes|sparprogramm|kostensenk\w*)\b",
"TOP-004": r"\b(?:labou?r productivity|workforce productivity|employee productivity|produtividade do trabalho|produtividade dos trabalhadores|productividad laboral|arbeitsproduktivitat)\b",
"TOP-005": r"\b(?:strategy execution|strategic execution|implementing corporate strategy|execucao estrategica|execucao da estrategia|implementacion de la estrategia|strategieumsetzung)\b",
"TOP-006": r"\b(?:project portfolio|portfolio management|gestao de portfolio|gestao de carteiras de projetos|gestion de cartera de proyectos|projektportfolio)\b",
"TOP-007": r"\b(?:corporate governance|board oversight|decision rights|governanca corporativa|gobierno corporativo|unternehmensfuhrung|aufsichtsrat)\b",
"TOP-008": r"\b(?:data governance|data stewardship|governanca de dados|gobierno de datos|daten governance|datenqualitat)\b",
"TOP-009": r"\b(?:enterprise risk management|risk management|gestao de riscos|gestion de riesgos|risikomanagement)\b",
"TOP-010": r"\b(?:leadership development|leadership training|organizational leadership|business leadership|gestao de equipes|formacao de lideres|lideranca empresarial|liderazgo empresarial|fuhrungskrafteentwicklung)\b",
"TOP-011": r"\b(?:business process management|process redesign|workflow improvement|gestao de processos|redesenho de processos|gestion de procesos|geschaftsprozess\w*)\b",
"TOP-012": r"\b(?:regulatory compliance|corporate compliance|compliance controls|compliance program|compliance obligations|conformidade regulatoria|programa de integridade|cumplimiento normativo|obrigatorio.{0,30}sacs?|obligaciones tributarias|tax obligations|tributary obligations|al iquotas do imposto seletivo|aliquotas do imposto seletivo|guardias de los residentes.{0,35}maximo)\b",
"TOP-013": r"\b(?:artificial intelligence|inteligencia artificial|intelligence artificielle|kunstliche intelligenz|generative ai|machine learning|ai|ki|ia)\b",
"TOP-014": r"\b(?:digital transformation|transformacao digital|transformacion digital|digitale transformation|digitalisierung|bildungsplattform.{0,40}unabhangiger)\b",
"TOP-015": r"\b(?:agentic ai|autonomous ai agents?|agentes autonomos de ia|agentes de inteligencia artificial|autonome ki agenten)\b",
"TOP-016": r"\b(?:workflow automation|process automation|industrial automation|automacao de processos|automatizacion de procesos|automatisierung|robotic process automation|industrial robots|robotica industrial)\b",
"TOP-017": r"\b(?:product innovation|business innovation|organizational innovation|technological innovation|inovacao empresarial|inovacao tecnologica|innovacion tecnologica|innovacion empresarial|produktinnovation)\b",
"TOP-018": r"\b(?:organizational change management|organisational change management|gestao da mudanca|gestion del cambio|change management|veranderungsmanagement)\b",
"TOP-019": r"\b(?:process mining|mineracao de processos|mineria de procesos|conformance checking|process discovery from event logs)\b",
}
COMPILED = {topic:re.compile(pattern) for topic,pattern in PATTERNS.items()}
# These subjects carry their own organizational or technical scope.
SELF_SCOPED = {"TOP-007","TOP-008","TOP-010","TOP-011","TOP-012","TOP-013","TOP-015","TOP-016","TOP-018","TOP-019"}

def decide(title, original):
    text=g.normalized(title)
    organizational=bool(ORG.search(text))
    public_context=bool(PUBLIC.search(text))
    decisions={}
    reasons={}
    for topic, prediction in original.items():
        anchor=COMPILED[topic].search(text)
        eligible=bool(anchor) and (topic in SELF_SCOPED or organizational)
        if topic=="TOP-013":
            explicit=re.search(r"artificial intelligence|inteligencia artificial|intelligence artificielle|kunstliche intelligenz|generative ai|machine learning",text)
            acronym=re.search(r"\b(?:AI|IA|KI)\b",g.clean(title))
            eligible=bool(explicit or acronym)
        if topic=="TOP-002" and public_context and not organizational:
            eligible=False
        if topic=="TOP-010" and g.context_rule(title,topic) not in ("specific","neutral"):
            eligible=False
        status="candidate" if eligible else "review" if prediction["status"] in ("candidate","review") else "not_candidate"
        decisions[topic]=dict(prediction,status=status)
        reasons[topic]="explicit_title_context" if eligible else "insufficient_explicit_context" if status=="review" else "not_candidate"
    return decisions,reasons
