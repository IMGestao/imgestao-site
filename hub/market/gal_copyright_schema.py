"""Read-only BigQuery schema probe for copyrightHolder source identity."""
import json
from google.cloud import bigquery

TABLE="gdelt-bq.gdeltv2.gal"
def main():
    client=bigquery.Client(project="im-knowledge-hub")
    table=client.get_table(TABLE)
    fields=[{"name":f.name,"type":f.field_type,"mode":f.mode} for f in table.schema]
    matched=[f for f in fields if any(term in f["name"].casefold() for term in ("copyright","author","domain","publisher","source","country","url","title","date"))]
    print("MARKET_GAL_SCHEMA",json.dumps({"table":TABLE,"fields":matched,
        "copyright_holder_available":any(f["name"].casefold()=="copyrightholder" for f in fields),
        "field_count":len(fields)},ensure_ascii=True),flush=True)
if __name__=="__main__":main()
