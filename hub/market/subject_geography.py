"""Geographic focus of a news item, independent of editorial origin.

Conservative, deterministic extraction from existing public headline and summary.
Article-level reviewed evidence takes precedence. Multiple regional signals or
insufficient evidence remain unlocated. No URL, TLD, language or agency fallback.
"""
import gettext
import re
import unicodedata
from collections import defaultdict
from functools import lru_cache
import pycountry
from hub.market.publisher_regions import REGION

LANGS=("en","es","pt","fr","de","it","nl","id")
# Distinguish two Georgias, Congo, Guinea and other names shared with people,
# products, institutions or places. Require explicit context for ambiguous names.
AMBIGUOUS={"jordan","chad","turkey","turkei","turquia","dutch","china","india","mali","togo","niger","congo","guinea","oman","benin","peru","chile","singapore","panama","luxembourg","luxemburgo","cuba","haiti","malta","cyprus","chipre","jersey","guam","dominica","virgin islands"}
BLOCKED={"georgia","america","american","africa","europe","asia","oceania","antarctica","union","world","holy see","vatican","korea","corea","coreia","corée","congo","kongo","guinea","virgin islands","united kingdom of great britain and northern ireland","netherlands antilles","gana","reunion","granada"}
ALIASES={
 "US":"United States|United States of America|Amerika Serikat|Estados Unidos|États-Unis|Etats Unis|Stati Uniti|Vereinigte Staaten|U S A|U S|United States of America USA|New York|New York City|Los Angeles|San Francisco|Washington DC|Washington D C|Nashville|Tennessee|California|Texas|Florida|Chicago|Boston|Seattle|Philadelphia|Las Vegas|Colorado|Michigan|Ohio|New Mexico|Atlanta|Minneapolis|Wisconsin|North Carolina|South Carolina|Pennsylvania",
 "GB":"United Kingdom|Great Britain|Britain|Reino Unido|Royaume-Uni|Vereinigtes Königreich|England|Scotland|Wales|Northern Ireland|Liverpool|Manchester|Inglaterra|Escócia|Escocia|Angleterre|Londres|London|Edinburgh",
 "BR":"Brazil|Brasil|Brésil|Brasilien|São Paulo|Sao Paulo|Rio de Janeiro|Brasília|Brasilia|Belo Horizonte|Porto Alegre|Recife",
 "DE":"Germany|Alemanha|Alemania|Allemagne|Deutschland|Jerman|Berlin|Berlim|Munich|München|Munique|Frankfurt|Hamburg",
 "FR":"France|França|Francia|Frankreich|Paris|Marseille|Lyon",
 "ES":"Spain|Espanha|España|Espagne|Spanien|Spanyol|Tenerife|Canary Islands|Islas Canarias|Madrid|Barcelona|Seville|Sevilla",
 "PT":"Portugal|Lisbon|Lisboa|Lisbonne|Lissabon",
 "MX":"Mexico|México|Mexique|Mexiko|Mexico City|Ciudad de México|Cidade do México|Mexiko-Stadt|Guadalajara|Monterrey",
 "CA":"Canada|Canadá|Kanada|Ottawa|Toronto|Vancouver|Montreal|Montréal|Quebec|Québec",
 "AR":"Argentina|Argentine|Argentinien|Buenos Aires",
 "CL":"Chile|Santiago de Chile","CO":"Colombia|Colômbia|Colombie|Kolumbien|Bogotá|Bogota|Medellín",
 "PE":"Peru|Perú|Pérou|Lima","VE":"Venezuela|Caracas","UY":"Uruguay|Uruguai|Montevideo","EC":"Ecuador|Equador|Quito","BO":"Bolivia|Bolívia|Bolivie|La Paz","PY":"Paraguay|Paraguai|Asunción",
 "RU":"Russia|Rússia|Rusia|Russie|Russland|Moscow|Moscou|Moscú|Moskau|St Petersburg",
 "UA":"Ukraine|Ucrânia|Ucrania|Kyiv|Kiev|Kiew|Kharkiv|Odesa|Odessa",
 "CN":"China|Chine|Volksrepublik China|Beijing|Peking|Pequim|Shanghai|Shanghái|Schanghai",
 "TW":"Taiwan|Taïwan|Taipei","JP":"Japan|Japão|Japón|Japon|Tokyo|Tokio|Tóquio|Osaka",
 "KR":"South Korea|Coreia do Sul|Corea del Sur|Corée du Sud|Südkorea|Seoul|Seul",
 "KP":"North Korea|Coreia do Norte|Corea del Norte|Corée du Nord|Nordkorea|Pyongyang",
 "IN":"India|Índia|Inde|Indien|New Delhi|Nova Délhi|Nueva Delhi|Neu Delhi|Mumbai|Bangalore|Bengaluru|Kolkata",
 "PK":"Pakistan|Paquistão|Pakistán|Islamabad|Karachi",
 "BD":"Bangladesh|Bangladés|Dhaka","LK":"Sri Lanka|Colombo","NP":"Nepal|Kathmandu|Katmandú","AF":"Afghanistan|Afeganistão|Afganistán|Kabul",
 "IL":"Israel|Tel Aviv|Haifa","PS":"Palestine|Palestina|Palästina|Gaza|Gaza Strip|Faixa de Gaza|Cisjordania|West Bank|Ramallah",
 "IR":"Iran|Irã|Irán|Tehran|Teerán|Teerã","IQ":"Iraq|Iraque|Irak|Baghdad|Bagdá|Bagdad",
 "SY":"Syria|Síria|Siria|Syrien|Damascus|Damasco|Damaskus","LB":"Lebanon|Líbano|Liban|Libanon|Beirut|Beirute|Beyrouth",
 "SA":"Saudi Arabia|Arabia Saudita|Arábia Saudita|Arabie saoudite|Saudi-Arabien|Riyadh|Riad|Jeddah",
 "AE":"United Arab Emirates|Emirados Árabes Unidos|Emiratos Árabes Unidos|Dubai|Abu Dhabi",
 "QA":"Qatar|Catar|Katar|Doha","TR":"Türkiye|Turkey|Turquia|Turquía|Turquie|Türkei|Ankara|Istanbul|Istambul","YE":"Yemen|Iêmen|Yémen|Jemen|Sanaa",
 "GE":"Tbilisi|Tiflis|Republic of Georgia","ZA":"South Africa|Afrika Selatan|África do Sul|Sudáfrica|Afrique du Sud|Südafrika|Johannesburg|Cape Town|Ciudad del Cabo|Cidade do Cabo|Pretoria",
 "EG":"Egypt|Egito|Egipto|Égypte|Ägypten|Cairo|Le Caire|Kairo","NG":"Nigeria|Nigéria|Lagos|Abuja","KE":"Kenya|Quênia|Kenia|Nairobi",
 "ET":"Ethiopia|Etiópia|Etiopía|Äthiopien|Addis Ababa","SD":"Sudan|Sudão|Sudán|Khartoum","SS":"South Sudan|Sudão do Sul|Sudán del Sur|Juba",
 "MA":"Morocco|Marrocos|Marruecos|Maroc|Marokko|Rabat|Casablanca","DZ":"Algeria|Argélia|Argelia|Algérie|Algerien|Algiers|Argel",
 "CD":"Democratic Republic of Congo|Democratic Republic of the Congo|República Democrática do Congo|República Democrática del Congo|DR Congo|Kinshasa",
 "CG":"Republic of the Congo|Republic of Congo|Brazzaville","TZ":"Tanzania|Tanzânia|Dar es Salaam","GH":"Ghana|Gana|Accra",
 "RE":"Island of Reunion|Réunion Island|Île de La Réunion|Isla de la Reunión","GD":"Grenada|Island of Grenada","SN":"Senegal|Dakar","SO":"Somalia|Somália|Mogadishu","LY":"Libya|Líbia|Libia|Libye|Libyen|Tripoli","TN":"Tunisia|Tunísia|Túnez|Tunisie",
 "AU":"Australia|Austrália|Australie|Australien|Sydney|Melbourne|Canberra|Brisbane|Perth","NZ":"New Zealand|Nova Zelândia|Nueva Zelanda|Neuseeland|Auckland|Wellington",
 "ID":"Indonesia|Indonésia|Indonésie|Indonesien|Jakarta|Jacarta","PH":"Philippines|Filipinas|Philippinen|Manila","MY":"Malaysia|Malásia|Malaisie|Kuala Lumpur",
 "TH":"Thailand|Tailândia|Tailandia|Thaïlande|Bangkok","VN":"Vietnam|Vietnã|Việt Nam|Hanoi|Hanói|Ho Chi Minh City",
 "SG":"Singapore|Singapura|Singapur","MM":"Myanmar|Burma|Birmânia|Birmania|Yangon","KH":"Cambodia|Camboja|Camboya|Kambodscha|Phnom Penh",
 "IT":"Italy|Itália|Italia|Italie|Italien|Rome|Roma|Milan|Milano|Milão|Neapel|Naples","NL":"Netherlands|Países Bajos|Países Baixos|Pays-Bas|Niederlande|Amsterdam|Amsterdã|Rotterdam",
 "BE":"Belgium|Bélgica|Belgique|Belgien|Brussels|Bruxelles|Bruxelas","CH":"Switzerland|Suíça|Suiza|Suisse|Schweiz|Zurich|Zürich|Geneva|Genève|Genebra",
 "AT":"Austria|Áustria|Autriche|Österreich|Vienna|Viena|Wien","PL":"Poland|Polônia|Polonia|Pologne|Polen|Warsaw|Varsóvia|Varsovia|Warschau","CZ":"Czech Republic|Czechia|Tchéquia|Chequia|Tschechien|Prague|Praga|Prag",
 "HU":"Hungary|Hungria|Hongrie|Ungarn|Budapest","RO":"Romania|Romênia|Rumania|Roumanie|Rumänien|Bucharest|Bucareste|Bukarest",
 "GR":"Greece|Grécia|Grecia|Grèce|Griechenland|Athens|Atenas|Athen","SE":"Sweden|Suécia|Suecia|Suède|Schweden|Stockholm|Estocolmo","NO":"Norway|Noruega|Norvège|Norwegen|Oslo","DK":"Denmark|Dinamarca|Danemark|Dänemark|Copenhagen|Copenhague|Kopenhagen","FI":"Finland|Finlândia|Finlandia|Finlande|Finnland|Helsinki",
 "IE":"Ireland|Irlanda|Irlande|Irland|Dublin","IS":"Iceland|Islândia|Islandia|Islande|Reykjavik","PR":"Puerto Rico|Porto Rico","JM":"Jamaica|Kingston Jamaica","DO":"Dominican Republic|República Dominicana|Saint-Domingue|Santo Domingo","HT":"Haiti|Haïti|Port-au-Prince","CU":"Cuba|Havana|La Habana|Havanna","CR":"Costa Rica|San José Costa Rica","GT":"Guatemala|Guatemala City","SV":"El Salvador|San Salvador","PA":"Panama|Panamá|Ciudad de Panamá","AQ":"Antarctica|Antártida|Antarctique|Antarktis"
}
def normalize(value):
    s="".join(c for c in unicodedata.normalize("NFKD",value or "") if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+"," ",s.casefold()).split())

@lru_cache(maxsize=1)
def matcher():
    lookup=defaultdict(set)
    translations=[gettext.translation("iso3166-1",localedir=pycountry.LOCALES_DIR,languages=[lang],fallback=True) for lang in LANGS]
    for c in pycountry.countries:
        if c.alpha_2 not in REGION: continue
        for attr in ("name","official_name","common_name"):
            val=getattr(c,attr,None)
            if not val: continue
            for tr in translations:
                key=normalize(tr.gettext(val))
                if len(key)>3 and key not in BLOCKED: lookup[key].add(c.alpha_2)
    for iso,names in ALIASES.items():
        for name in names.split("|"):
            k=normalize(name)
            if k not in BLOCKED and len(k)>3:lookup[k].add(iso)
    lookup={k:next(iter(v)) for k,v in lookup.items() if len(v)==1}
    regex=re.compile(r"(?<!\w)(?:"+"|".join(re.escape(k) for k in sorted(lookup,key=lambda x:(-len(x),x)))+r")(?!\w)")
    return lookup,regex

# Remove wire attribution phrases, which indicate the reporting source, not
# necessarily the location of the reported event. Do not discard actual country actions.
ATTRIBUTION=re.compile(r"(?i)(?:\baccording to\s+|\bsource[s]?\s*:\s*|\bsegundo\s+|\bd'après\s+)?\b(?:US|U\.S\.|USA|UK|British|French|German|Russian|Chinese|Brazilian|South African|American)\s+(?:media|press|news outlets?|news agency|reports?|journalists?|m[eé]dias?|imprensa|prensa)(?:\s+(?:said|reported|report|reports|say))?\b")
LOCATIVE=re.compile(r"\b(?:in|at|from|to|across|near|inside|en|dans|au|aux|em|no|na|do|da|de|del|nach|bei|im|aus|nach)\s+(?:the\s+|a\s+|el\s+|la\s+|le\s+|der\s+|die\s+|das\s+)?$")
ACRONYM=re.compile(r"(?<!\w)(?:U\.S\.A\.?|U\.S\.?|USA|US|U\.K\.?|UK|EE\.UU\.|EUA)(?!\w)")
# Article titles often include a publisher's SEO suffix after separators. Drop
# these suffixes before looking for places. Country in the brand is not evidence.
BRAND_TAIL=re.compile(r"\s+[–—-]\s+(?:NotiCel|EWN|EFE|Reuters|AFP|Associated Press|AP News|dpa|Ag[eê]ncia Brasil|Noticias de Puerto Rico)(?:\s*[–—|:-].*)?$",re.I)
def signals(text):
    headline=(text or "").split(" | ",1)[0]
    headline=BRAND_TAIL.sub("",headline)
    cleaned=ATTRIBUTION.sub(" ",headline)
    codes=set()
    for m in ACRONYM.finditer(cleaned):
        codes.add("GB" if m.group().replace(".","")=="UK" else "US")
    norm=normalize(cleaned)
    lookup,rx=matcher()
    for m in rx.finditer(norm):
        key=m.group()
        if key in AMBIGUOUS and not (LOCATIVE.search(norm[max(0,m.start()-38):m.start()]) or (key in {"china","india","turkey","turquia","chile","singapore","panama","peru","cuba","haiti"} and re.match(r"\s+(?:s\s+)?(?:government|president|prime minister|parliament|economy|court|army|police|election|announces|launches|approves|passes|holds|signs|says|warns|orders|gouvernement|presidente|gobierno|governo|policia|regierung|wahl|gericht)\b",norm[m.end():]))): continue
        codes.add(lookup[key])
    return codes

def classify(title,description,reviewed=None,structured=None):
    # Only article-level verified locations are accepted by this input;
    # never use publisher country, sourceCountry or arbitrary topic tags.
    if reviewed:
        codes={reviewed}
        if not codes<=REGION.keys(): raise ValueError("review country")
        return REGION[reviewed],sorted(codes),"reviewed"
    if structured:
        codes=set(structured)
        if not codes<=REGION.keys(): raise ValueError("structured country")
    else:
        codes=signals(title)|signals(description)
    regions={REGION[c] for c in codes}
    if len(regions)==1:return next(iter(regions)),sorted(codes),"structured" if structured else "context"
    if len(regions)>1:return "XX",[],"ambiguous"
    return "XX",[],"insufficient"
