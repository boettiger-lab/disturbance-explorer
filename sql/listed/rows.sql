-- Species listed under the ESA in California whose USFWS range maps the fires reached: the share
-- of each range that burned, and what the Fish and Wildlife Service's listing rule and latest
-- 5-year review say about fire (esa-text/ in this repository). Ranges are USFWS current range
-- maps on H3 resolution 8; burned ground is the area of burned resolution-10 cells inside them.
WITH b AS MATERIALIZED (SELECT DISTINCT h0, h8, h10 FROM ({{FIRES}})),
b8 AS MATERIALIZED (SELECT h0, h8, SUM(h3_cell_area(h10, 'km^2')) AS km2 FROM b GROUP BY h0, h8),
sf AS MATERIALIZED (
  SELECT sci_name AS sci, any_value(common_name) AS common, any_value(taxon) AS taxon,
         string_agg(DISTINCT status, ', ') AS status, bool_or(fire_threatened) AS fire_threatened,
         list_sort(list_distinct(flatten(list(string_split(COALESCE(directions, ''), '; '))))) AS dirs
  FROM read_csv('https://s3-west.nrp-nautilus.io/public-usfws/esa-documents/california/species_fire.csv')
  GROUP BY sci_name
),
touched AS (
  SELECT DISTINCT r.SCINAME AS sci
  FROM read_parquet('s3://public-usfws/species-ranges/hex/h0=*/data_0.parquet') r
  SEMI JOIN b8 ON r.h0 = b8.h0 AND r.h8 = b8.h8
  WHERE r.h0 IN (SELECT DISTINCT h0 FROM b8) AND r.SCINAME IN (SELECT sci FROM sf)
),
rc AS (
  SELECT DISTINCT r.SCINAME AS sci, r.h0, r.h8
  FROM read_parquet('s3://public-usfws/species-ranges/hex/h0=*/data_0.parquet') r
  WHERE r.SCINAME IN (SELECT sci FROM touched)
),
per AS (
  SELECT rc.sci, SUM(h3_cell_area(rc.h8, 'km^2')) AS range_km2, SUM(COALESCE(b8.km2, 0)) AS burned_km2
  FROM rc LEFT JOIN b8 ON b8.h0 = rc.h0 AND b8.h8 = rc.h8 GROUP BY rc.sci
),
-- The quoted passage: the Service's fire-threat finding with the highest score among passages
-- that name fire. Passages that name fire more often score higher, and regulatory boilerplate
-- (lists of activities that could result in take, section 7 consultation) much lower. Ties go
-- to the passage that names fire most often, then to the latest document. The quote is the
-- first sentence that names fire and the species' genus, or else the first that names fire,
-- skipping rows of status tables where it can, with the next sentence when that one is short.
-- Common abbreviations such as 'pp.' are protected with '§' before the split.
ev AS (
  SELECT sci, doc_type, doc_date, page, url,
         CASE WHEN regexp_matches(q, '^[a-z(,;]') THEN '…' ELSE '' END
           || CASE WHEN length(q) > 450 THEN left(q, 450) || '…' ELSE q END AS quote
  FROM (
  SELECT *, replace(trim(array_to_string(sents[i:CASE WHEN length(sents[i]) < 150 THEN i + 1 ELSE i END], '. ')), '§', ' ')
              || CASE WHEN i < len(sents) THEN '.' ELSE '' END AS q
  FROM (
  SELECT *, coalesce(
           list_filter(list_transform(sents, (x, k) -> CASE WHEN regexp_matches(lower(x), '\b(wild)?fires?\b|\bburn') AND NOT regexp_matches(x, '(Extant|Extirpated).*(Extant|Extirpated)|Factor [A-E]:.*Factor [A-E]:')
                                                              AND contains(x, split_part(sci, ' ', 1)) THEN k END), k -> k IS NOT NULL)[1],
           list_filter(list_transform(sents, (x, k) -> CASE WHEN regexp_matches(lower(x), '\b(wild)?fires?\b|\bburn') AND NOT regexp_matches(x, '(Extant|Extirpated).*(Extant|Extirpated)|Factor [A-E]:.*Factor [A-E]:') THEN k END), k -> k IS NOT NULL)[1],
           list_filter(list_transform(sents, (x, k) -> CASE WHEN regexp_matches(lower(x), '\b(wild)?fires?\b|\bburn') THEN k END), k -> k IS NOT NULL)[1]) AS i
  FROM (
  SELECT *, string_split(regexp_replace(text, '\b(pp|p|al|e\.g|i\.e|fig|figs|no|U\.S|ca|vs|sp|spp)\. ', '\1.§', 'gi'), '. ') AS sents
  FROM (
    SELECT unnest(string_split(p.sci_names, '; ')) AS sci, p.doc_type, p.doc_date, p.page, p.url, p.text,
           len(regexp_extract_all(lower(p.text), '\b(wild)?fires?\b|\bburn')) AS nfire,
           c.fire_threat * least(len(regexp_extract_all(lower(p.text), '\b(wild)?fires?\b|\bburn')), 4)
             * CASE WHEN regexp_matches(lower(p.text), 'potentially harm|result in ‘‘take|result in "take|activities that could|prohibitions? (in|under|of) section|section 7\s?\(a\)')
                    THEN 0.2 ELSE 1 END AS score
    FROM read_parquet('s3://public-usfws/esa-documents/california/coded.parquet') c
    JOIN read_parquet('s3://public-usfws/esa-documents/california/passages.parquet') p USING (passage_id)
    WHERE c.fire_threat >= 0.5 AND c.direction <> 'not a threat finding'
      AND len(regexp_extract_all(lower(p.text), '\b(wild)?fires?\b|\bburn')) >= 1
  )
  WHERE sci IN (SELECT sci FROM touched)
  QUALIFY row_number() OVER (PARTITION BY sci ORDER BY score DESC, nfire DESC, doc_date DESC, page, text) = 1
  )))
)
SELECT sf.common, per.sci AS scientific, sf.taxon, sf.status,
       per.burned_km2 / per.range_km2 AS frac_range_burned,
       per.burned_km2 * 247.105 AS burned_acres,
       CASE WHEN sf.fire_threatened THEN 'Yes' ELSE 'No' END AS fire_threat,
       array_to_string(list_filter(sf.dirs, d -> d <> ''), ', ') AS directions,
       CASE WHEN ev.sci IS NULL THEN NULL
            ELSE ev.doc_type || ', ' || ev.doc_date || ', p. ' || ev.page END AS source,
       ev.quote, ev.url
FROM per JOIN sf ON sf.sci = per.sci LEFT JOIN ev ON ev.sci = per.sci
WHERE per.burned_km2 > 0
ORDER BY frac_range_burned DESC
