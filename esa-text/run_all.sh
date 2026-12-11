#!/usr/bin/env bash
# End-to-end: ECOS species list -> documents -> passages -> decision-model codes -> species results.
# Decision endpoint is configurable: DECISION_URL, DECISION_MODEL, DECISION_TOKEN, DECISION_LABEL
# (default Jev on OpenRouter; Kev on cirrus is a free fallback). DL sets the bulk download dir.
set -euo pipefail
cd "$(dirname "$0")"
PY=${PY:-/opt/venv/bin/python3}
if [ "${REFRESH_ECOS:-0}" = 1 ]; then
  B="https://ecos.fws.gov/ecp/pullreports/catalog/species/report/species/export"
  F=(--data-urlencode "filter=/species/range_state@abbrev = 'CA'" --data-urlencode "filter=/species@status_category = 'Listed'")
  curl -sfG -A "Mozilla/5.0" "$B" --data-urlencode format=json "${F[@]}" \
    --data-urlencode "columns=/species@id,cn,sn,status,status_category,listing_date,agency,dps,desc,more_info_url;/species/taxonomy@group,kingdom;/species/range_state@abbrev" > data/ecos_species_ca_listed.json
  curl -sfG -A "Mozilla/5.0" "$B" --data-urlencode format=json "${F[@]}" \
    --data-urlencode "columns=/species@id,sn;/species/fedreg_publication@pub_id,pub_title,pub_page,pub_date,pub_type,action_type,action_option,acts_as_five_year_review_notice;/species/range_state@abbrev" > data/ecos_fedreg_pubs.json
  curl -sfG -A "Mozilla/5.0" "$B" --data-urlencode format=json "${F[@]}" \
    --data-urlencode "columns=/species@id,sn;/species/document@doc_type,doc_type_qualifier,title,doc_date;/species/range_state@abbrev" > data/ecos_documents.json
fi
$PY -I 01_species_docs.py
$PY -I 02_fetch.py
$PY -I 03_passages.py
$PY -I 04_code.py
$PY -I 05_results.py
