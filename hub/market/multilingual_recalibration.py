"""Conservative recalibration of the existing annual public projection, no new collection."""
import argparse
import gzip
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

# Agency headquarters are distinct from the actual publishing host and subject.
HISTORICAL = {
    "afp": ("FR", ("afp.com",)), "reuters": ("GB", ("reuters.com",)),
    "ap": ("US", ("apnews.com",)), "efe": ("ES", ("efe.com",)),
    "agencia_brasil": ("BR", ("agenciabrasil.ebc.com.br",)), "dpa": ("DE", ("dpa.com",)),
}
CATALOG = json.loads(Path(__file__).with_name("agency_candidates_2026.json").read_text())
ORIGINS = HISTORICAL | {a[0]: (a[2], tuple(a[3])) for a in CATALOG}
# Explicit aliases only: no single-Han-character country abbreviations, no source fallback.
ALIASES = {
    "CN": "中国|中國|中华人民共和国|北京|上海|重庆|重慶|중국|中國|베이징",
    "US": "美国|美國|美国政府|合众国|合眾國|华盛顿|華盛頓|米国|アメリカ|미국|워싱턴",
    "JP": "日本|东京|東京|일본|도쿄", "KR": "韩国|韓國|大韩民国|大韓民國|대한민국|한국|ソウル|서울",
    "KP": "朝鲜|朝鮮|北朝鮮|북한|평양", "IN": "印度|インド|인도",
    "ID": "印度尼西亚|印度尼西亞|印尼|インドネシア|인도네시아",
    "MY": "马来西亚|馬來西亞|マレーシア|말레이시아",
    "SG": "新加坡|シンガポール|싱가포르", "TH": "泰国|泰國|タイ王国|태국",
    "VN": "越南|ベトナム|베트남", "PH": "菲律宾|菲律賓|フィリピン|필리핀",
    "PK": "巴基斯坦|パキスタン|파키스탄", "BD": "孟加拉国|孟加拉國|バングラデシュ|방글라데시",
    "AU": "澳大利亚|澳大利亞|澳洲|オーストラリア|호주", "NZ": "新西兰|紐西蘭|ニュージーランド|뉴질랜드",
    "GB": "英国|英國|伦敦|倫敦|イギリス|英国|영국|런던",
    "FR": "法国|法國|巴黎|フランス|프랑스", "DE": "德国|德國|ドイツ|독일",
    "RU": "俄罗斯|俄羅斯|莫斯科|ロシア|러시아", "UA": "乌克兰|烏克蘭|ウクライナ|우크라이나",
    "IT": "意大利|義大利|イタリア|이탈리아", "ES": "西班牙|スペイン|스페인",
    "CA": "加拿大|カナダ|캐나다", "MX": "墨西哥|メキシコ|멕시코",
    "BR": "巴西|ブラジル|브라질", "PE": "秘鲁|秘魯|ペルー|페루",
    "AR": "阿根廷|アルゼンチン|아르헨티나", "CL": "智利|チリ|칠레",
    "IR": "伊朗|イラン|이란", "IL": "以色列|イスラエル|이스라엘",
    "PS": "巴勒斯坦|パレスチナ|팔레스타인", "SA": "沙特阿拉伯|サウジアラビア|사우디아라비아",
    "EG": "埃及|エジプト|이집트", "ZA": "南非|南アフリカ|남아프리카공화국",
    "NG": "尼日利亚|尼日利亞|ナイジェリア|나이지리아", "GH": "加纳|加納|ガーナ|가나공화국",
    "MA": "摩洛哥|モロッコ|모로코", "SE": "瑞典|スウェーデン|스웨덴",
}
# Longer matches take priority (e.g. Indonesia is not India).
LOOKUP = {word: country for country, words in ALIASES.items() for word in words.split("|")}
COUNTRY = re.compile("|".join(re.escape(word) for word in sorted(LOOKUP,key=lambda s:(-len(s),s))))
CJK = re.compile(r"[\u3400-\u9fff\u3040-\u30ff\uac00-\ud7af]")
BRAND = re.compile(r"[-–—|｜]\s*(?:新华网|新華網|新华社|新華社|연합뉴스|共同通信)\s*$")
LEAD = re.compile(r"^(?:综述|綜述|财经聚焦|財經聚焦|国际观察|國際觀察|专访|專訪|[속보速報]+)[丨｜|：:\s]+")
# Require an explicit global subject AND an overview/trend expression.
GLOBAL = re.compile(r"全球|世界各国|世界各國|ทั่วโลก|전 세계|전세계|세계 각국|世界全体|グローバル|\b(?:global|worldwide|mundial|mondial(?:e)?|weltweit|seluruh dunia|di seluruh dunia)\b",re.I)
OVERVIEW = re.compile(r"盘点|盤點|综述|綜述|回顾|回顧|趋势|趨勢|동향|총정리|概観|動向|総括|\b(?:overview|roundup|review of|trends|panorama|retrospectiva|tendencias|tendências|bilan|tendances|überblick|trends|tinjauan|perkembangan)\b",re.I)
AI = re.compile(r"人工智能|人工知能|生成式AI|生成式ＡＩ|인공지능|생성형\s*AI|AI科学家|AI科學家|\b(?:artificial intelligence|intelig[eê]ncia artificial|inteligencia artificial|intelligence artificielle|künstliche intelligenz|intelligenza artificiale|kecerdasan (?:buatan|artifisial)|large language models?|generative ai|ai models?|ai agents?)\b",re.I)
# Only an explicit bilateral, first-country subject is a tie breaker.
BILATERAL = re.compile(r"^\s*[-—–－与與和及、・と와과]\s*$")
ACTOR = re.compile(r"协定|協定|协议|協議|合作|贸易|貿易|签署|簽署|会谈|會談|会議|協力|협정|협력|정상회담|발효")
EVENT_PREFIX = re.compile(r"(?:在|位于|位於|于|於)$")
EVENT_SUFFIX = re.compile(r"^(?:で|에서)")
CASE = "https://www.news.cn/tech/20261101/94eb1f81624b4129877aba5101d7fa63/c.html"
VERSION = "multilingual-headline-v1"
 
def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()
 
def origin(url, ids):
    if not url:
        return None
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    exact = {ORIGINS[a][0] for a in ids if a in ORIGINS and any(
        host == d or host.endswith("."+d) for d in ORIGINS[a][1])}
    return next(iter(exact)) if len(exact)==1 else None
 
def evidence(title, region, primary, method, secondary):
    """Preserve reviewed/structured/existing located rows, report separate scope and AI candidate."""
    clean = LEAD.sub("", BRAND.sub("", unicodedata.normalize("NFKC", title or ""))).strip()
    ai = bool(AI.search(clean))
    global_scope = bool(GLOBAL.search(clean) and OVERVIEW.search(clean))
    matches = list(COUNTRY.finditer(clean)) if CJK.search(clean) else []
    countries = sorted({LOOKUP[m.group()] for m in matches})
    proposed = (region, primary, method, secondary)
    if region == "XX" and method not in ("reviewed","structured"):
        if global_scope:
            proposed = ("XX", [], "global", sorted(set(secondary)|set(countries)))
        elif matches:
            from hub.market.publisher_regions import REGION
            locations = {LOOKUP[m.group()] for m in matches if EVENT_PREFIX.search(clean[:m.start()]) or EVENT_SUFFIX.match(clean[m.end():])}
            if len(locations)==1:
                actor = next(iter(locations))
                proposed = (REGION[actor],[actor],"multilingual_event",sorted(set(countries)-{actor}))
            elif len(locations)<=1 and len(countries)>1 and matches[0].start()==0 and len(matches)>1 and BILATERAL.fullmatch(clean[matches[0].end():matches[1].start()]) and ACTOR.search(clean):
                actor = LOOKUP[matches[0].group()]
                proposed = (REGION[actor],[actor],"multilingual_primary",sorted(set(countries)-{actor}))
            elif len({REGION[c] for c in countries})==1:
                proposed = (REGION[countries[0]],countries,"multilingual_context",[])
            else:
                proposed = ("XX",[],"ambiguous",sorted(set(secondary)|set(countries)))
    return proposed, ai, global_scope, bool(matches)
 
def collect(directory, destination, apply=False):
    manifest_path = directory / "manifest.json"
    manifest_raw = manifest_path.read_bytes()
    data = json.loads(manifest_raw)
    assert data["total"] == 921327 and sum(c[3] for c in data["cells"]) == data["total"]
    assert set(a["id"] for a in data["agencies"]) == set(ORIGINS)
    assert not data.get("recalibration"), "already recalibrated; do not reprocess"
    if apply:
        assert hash_bytes(manifest_raw)=="af6c3a904034aba47fb668a61f3a168059a0cf9f4da727e37f91c5b7ce770c92", "source edition changed after audit"
    agencies = [a["id"] for a in data["agencies"]]
    before, after, stats = Counter(),Counter(),Counter()
    per = {a:Counter() for a in agencies}
    changes = []
    output = defaultdict(list)
    original_cells, new_cells = Counter(), Counter()
    new_evidence=Counter()
    affected=set()
    seen=set()
    sample=None
    for key, entry in sorted(data["files"].items()):
        month, region=key.split(":")
        month=int(month)
        count=0
        for chunk in entry["chunks"]:
            raw=(directory/chunk["file"]).read_bytes()
            assert hash_bytes(raw)==chunk["sha256"]
            rows=json.loads(gzip.decompress(raw))
            assert len(rows)==chunk["count"]
            for row in rows:
                url,title,mask,primary,method,secondary,day = row[:7]
                if url:
                    assert url not in seen
                    seen.add(url)
                ids=[a for i,a in enumerate(agencies) if mask & (1<<i)]
                assert ids
                old=(region,primary,method,secondary)
                new,ai,global_scope,cjk=evidence(title,*old)
                nr,np,nm,ns=new
                publisher=origin(url,ids)
                flags = {"records":True,"before_unknown":region=="XX","after_unknown":nr=="XX",
                         "global":nm=="global","global_scope_candidate":global_scope,
                         "ai_candidate":ai,"cjk_country_signal":cjk,"direct_agency_origin":bool(publisher),
                         "changed":new!=old,"located_gain":region=="XX" and nr!="XX"}
                for label,value in flags.items():
                    if value:
                        stats[label]+=1
                        for a in ids:
                            per[a][label]+=1
                before[region]+=1
                after[nr]+=1
                original_cells[month,mask,region]+=1
                new_cells[month,mask,nr]+=1
                new_evidence[nm]+=1
                count+=1
                if new!=old:
                    affected.update(((month,region),(month,nr)))
                    changes.append({"id":hash_bytes((url or str([month,region,count])).encode()),"before":region,"after":nr,"method":nm,"primary":np,"secondary":ns})
                    row[3:6]=[np,nm,ns]
                if url==CASE:
                    assert sample is None
                    sample={"agency":ids,"publisher_country":publisher,"subject_region":nr,
                            "scope":nm,"ai_candidate":ai,"iptc_candidate":"science and technology" if ai else None,
                            "strategic_candidate":"artificial intelligence" if ai else None}
                if apply:
                    if ai:
                        affected.add((month,nr))
                        if len(row)==7:
                            row.append("index_observation")
                        assert len(row)==8
                        row.append("ai_candidate")
                    output[month,nr].append(row)
        assert count==entry["count"]
    assert original_cells==Counter({(m,mask,r):n for m,mask,r,n in data["cells"]})
    assert stats["records"]==sum(after.values())==sum(new_cells.values())==sum(new_evidence.values())==data["total"]
    assert len(seen)+data["withheld"]==data["total"]
    assert sample and sample["publisher_country"]=="CN" and sample["scope"]=="global" and sample["ai_candidate"]
    assert all(per[a["id"]]["records"]>0 if a["enabled"] else per[a["id"]]["records"]==0 for a in data["agencies"])
    assert all(after[r]>=before[r] for r in before if r!="XX")
    report=dict(version=VERSION,source_manifest_sha256=hash_bytes(manifest_raw),total=data["total"],before=before,after=after,
                metrics=stats,agencies={a:dict(country=ORIGINS[a][0],**per[a]) for a in agencies},reference_case=sample,
                thematic_status="candidate_only_not_IPTC_or_IM_gold",scope="headline_only",global_region="XX",
                source_origin_policy="verified agency domain only, never event fallback")
    destination.mkdir(parents=True,exist_ok=True)
    (destination/"report.json").write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2))
    (destination/"changes.json").write_text(json.dumps(changes,ensure_ascii=False,separators=(",",":")))
    if apply:
        assert stats["located_gain"]==2723 and stats["ai_candidate"]==1656 and stats["global"]==7 and stats["changed"]==2943, "audit results changed"
        def compact(v):
            return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
        for month,region in sorted(affected):
            key=f"{month}:{region}"
            for chunk in data["files"].get(key,{}).get("chunks",[]):
                (directory/chunk["file"]).unlink()
            rows=output[month,region]
            chunks=[]
            for offset in range(0,len(rows),5000):
                part=rows[offset:offset+5000]
                name=f"{data['months'][month]}-{region.lower()}-{offset//5000:03d}.json.gz"
                raw=gzip.compress(compact(part),mtime=0)
                (directory/name).write_bytes(raw)
                chunks.append(dict(file=name,count=len(part),sha256=hash_bytes(raw)))
            if rows:
                data["files"][key]=dict(count=len(rows),chunks=chunks)
            else:
                data["files"].pop(key,None)
        for a in data["agencies"]:
            a["originCountry"],a["directDomains"]=ORIGINS[a["id"]]
        data["cells"]=[[m,mask,r,n] for (m,mask,r),n in sorted(new_cells.items())]
        data["evidence"]={k:new_evidence[k] for k in set(data["evidence"])|set(new_evidence)}
        data["recalibration"]=report
        manifest_path.write_bytes(compact(data))
    print("MULTILINGUAL_RECALIBRATION",json.dumps(report,ensure_ascii=False,sort_keys=True),flush=True)
 
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--site",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    collect(args.site/"public/observatorio/market/calendar-2026",args.output,args.apply)
