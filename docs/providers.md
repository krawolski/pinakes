# Provider facts

Every rate limit, key requirement, endpoint, license and terms clause the gateway relies on, with the official URL and the date it was read. Numbers used at runtime live in `src/literature_mcp/config/providers.yaml`; this file is their evidence. Anything not confirmed on an official page is **UNVERIFIED**, and a provider with an UNVERIFIED field that matters for safe operation stays disabled.

Read on 2026-12-02 by the project's research agents and checked by the lead session. Pages behind bot checks (NCBI Bookshelf, europepmc.org, dblp) were not bypassed.

## Status of providers enabled by default (Phase 2)

| Provider | Enabled | Open questions |
|---|---|---|
| OpenAlex | yes | ToS vs help-page license conflict (below); the 2026-02-13 key date is not on any official page |
| Crossref | yes | no separate API terms page exists; the access-and-authentication page is the operative etiquette. Retraction Watch data license UNVERIFIED (not used before Phase 4) |
| Semantic Scholar | yes | keyless calls share one pool and often get 429; attribution "Semantic Scholar" required; data CC BY-NC / ODC-BY (non-commercial use only) |
| INSPIRE-HEP | yes | abstracts dropped unless their source is arXiv or CERN |
| arXiv | yes | API answered 403 to this machine on 2026-12-02; router fails over |
| DOAJ | yes | none for search; get-by-DOI syntax unverified, so not offered |

All other providers are documented below and stay off until they have an adapter and every field needed to run them safely is verified.

## OpenAlex terms of service (read by the lead session)

Source: https://openalex.org/OpenAlex_termsofservice.pdf, "Last Revised: October 2, 2026", 8 pages, text extracted with pypdf (read 2026-12-02).

- The ToS grant "a non-exclusive, non-transferable, freely revocable, limited license to access and use the free features of the Service, including the Database, Data", and name the API as one of those tools.
- They also say: "Any unauthorized use, reproduction, modification, distribution or republication of the Data or Database without Impactstory's prior written consent is strictly prohibited." This conflicts with the help pages, which call the data CC0, and with the pricing page, which says the ToS govern the service and keys, not reuse of CC0 data. **CONFLICTING; owner decision needed before any public release that bundles or re-serves OpenAlex data.**
- Prohibited, among others: actions that "impose an unreasonable or disproportionately large load on the Service", "Use any manual or technical process to monitor or copy any of the Data for any other unauthorized purpose", and "Bypass any measures we take to restrict access to the Service".
- Design consequence: each user runs the gateway locally with their own optional key; the cache is local to that user; we respect the per-second limit and the reported daily budget; we never rotate keys (also forbidden by the authentication page: "Don't sign up for several free accounts and rotate their keys").


## OpenAlex

- **Base URL:** `https://api.openalex.org`. https://help.openalex.org/api/ (read 2026-12-02)
- **Docs moved:** `docs.openalex.org/*` answers 301 to `help.openalex.org/*`. (read 2026-12-02)
- **search_text:** `/works?search=…`; also `search.exact`, `search.title`, `search.title_and_abstract`, `search.title_abstract_keywords`, and `search.semantic` ("can't be combined with any other search"). https://help.openalex.org/api/searching/ (read 2026-12-02)
- **get_work:** `/works/W2741809807`, `/works/doi:10.7717/peerj.4375` (also `/works/https://doi.org/…` or a bare DOI), `/works/pmid:…`, `arxiv:`, `pmcid:`, `mag:`. Singleton lookups: "Free, for every entity type." https://help.openalex.org/api/get-single-entities/ (read 2026-12-02)
- **citations_backward:** `referenced_works` field ("OpenAlex IDs of the works this work cites"); full reference list at `/works/{id}/references`. Coverage caveat: about 82% of references whose cited work is in OpenAlex are linked (Nov 2026 sample). https://help.openalex.org/data/works/citations/ and https://help.openalex.org/api/endpoints/ (read 2026-12-02)
- **citations_forward:** `cited_by_api_url` field ("The API query for the works that cite this work") and the works filter key `cited_by`; `cites` is an alternate name of `referenced_works`. https://help.openalex.org/data/works/attributes/ and https://help.openalex.org/api/filtering/ (read 2026-12-02). The exact value syntax of the `cites` filter is not written out on these pages: UNVERIFIED.
- **related_works:** `related_works` field: "OpenAlex IDs of up to 10 works closest in meaning to this one" (recomputed October 2026); filter key `related_to`. https://help.openalex.org/data/works/attributes/ (read 2026-12-02)
- **fulltext_legal:** `open_access.is_oa`, `oa_status`, `oa_url`, `best_oa_location`, `locations[].pdf_url`/`license`/`version`. https://help.openalex.org/data/works/open-access/ (read 2026-12-02). Cached PDFs: `https://content.openalex.org/works/{work_id}.pdf?api_key=…` (TEI via `.grobid-xml`); "Any API key works, including a free one"; PDFs "retain their original copyright" and OpenAlex "does not grant any additional rights to the content". https://help.openalex.org/access/fulltext/ (read 2026-12-02)
- **journal_info:** `/sources` and `/sources/S…`. https://help.openalex.org/api/endpoints/ (read 2026-12-02)
- **retraction_status:** `is_retracted`: "True if the work is known to be retracted" (paraphrase: set from Retraction Watch, Crossref or PubMed, or a title starting "Retracted"). https://help.openalex.org/data/works/attributes/ (read 2026-12-02)
- **Auth:** free key, passed as query parameter `api_key` or as `Authorization: Bearer <key>`. "you can make basic queries with no key at all." Cursor paging past the first page needs a key (paraphrase of the page). https://help.openalex.org/api/authentication/ (read 2026-12-02)
- **Key since 2026-02-13 (starting fact):** NOT confirmed. The deprecations page says "Before February 2026, OpenAlex used a "polite pool" system", "This system has been replaced by API keys", "The `mailto` parameter is ignored", and "All users need an API key (free)", but gives no day. The authentication page says keyless basic use works. https://help.openalex.org/api/deprecations/ (read 2026-12-02). The date 2026-02-13 itself: UNVERIFIED.
- **Daily budget:** free key "$1 of usage per day", reset midnight UTC; keyless "$0.10/day, a tenth of the above"; new free accounts spend their first $1 "at up to $0.10 every 5 minutes"; Member $20/day, Member+ $100/day, Partner $200+/day. https://help.openalex.org/access/pricing/ and https://help.openalex.org/access/example-costs/ (read 2026-12-02)
- **Cost per 1,000 calls:** singleton free; list+filter $0.10; search $1; semantic search $1; group_by on list $0.10, on search $1; rerank +$1; content download (PDF) $10; text/aboutness (deprecated) $10. https://help.openalex.org/access/example-costs/ (read 2026-12-02)
- **Per-second limits:** all requests: no key 10, free key or prepaid 30, Member 50, Member+/Partner 50; searches with more than 5 AND/OR/NOT: 1 / 2 / 2 / 5; semantic search: 1 for all tiers. "With no key, the limits count per IP address." "Until 27 June 2026, every caller could send 100 requests per second." https://help.openalex.org/how-to-use-the-api/rate-limits-and-authentication (read 2026-12-02)
- **Budget endpoint:** `GET /rate-limit` reports budget, usage, remaining, reset and per-second limits; "Checking `/rate-limit` is free"; 503 with `"reason": "usage_lookup_failed"` if usage cannot be read. Same URL as above (read 2026-12-02)
- **Over budget:** `429 Too Many Requests`, body reason `"daily_budget"`; a per-second 429 "costs nothing". https://help.openalex.org/api/authentication/ (read 2026-12-02)
- **Rate-limit headers (documented):** `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Credits-Used`, `X-RateLimit-Reset` (seconds to midnight UTC), `Retry-After` on 429. https://help.openalex.org/how-to-use-the-api/rate-limits-and-authentication (read 2026-12-02)
- **Live keyless test** (`GET https://api.openalex.org/works?search=test&per-page=1`, UA `literature-mcp/0.0.1`, 2026-12-02 11:05:55 GMT): **HTTP 200**. Headers verbatim:
  ```
  X-RateLimit-Cost-USD: 0.001
  X-RateLimit-Credits-Used: 10
  X-RateLimit-Limit: 1000
  X-RateLimit-Limit-USD: 0.1
  X-RateLimit-Onetime-Remaining: 0
  X-RateLimit-Prepaid-Remaining-USD: 0
  X-RateLimit-Remaining: 748
  X-RateLimit-Remaining-USD: 0.0748
  X-RateLimit-Reset: 46445
  ```
  `access-control-expose-headers` also lists `X-RateLimit-Credits-Required` and `X-RateLimit-Cost-Required-USD`. So 1 credit = $0.0001 and `X-RateLimit-Limit` is in credits, not USD. The keyless budget on this IP was already 25% spent before the call.
- **User-Agent / mailto:** `mailto` "is ignored" (deprecations page above). No User-Agent requirement found.
- **Apps with many users:** "One app, one key"; "Don't sign up for several free accounts and rotate their keys to get past $1 a day"; "If a user gives your app their own OpenAlex key, you may use it for that user's own requests." https://help.openalex.org/api/authentication/ (read 2026-12-02)
- **Key for a user in one call:** `POST https://api.openalex.org/api-keys` with JSON `email` (required), optional `name`, `agent`; returns 201; key inactive until the emailed activation link is clicked. Same page (read 2026-12-02). Not used.
- **Response format:** JSON; list responses carry `meta` (`count`, `page`, `per_page`, `cost_usd`), `results`, `group_by`; per-page default 25, max 100. https://help.openalex.org/api/ (read 2026-12-02)
- **Data license:** CC0. https://help.openalex.org/api/ and https://help.openalex.org/access/pricing/ (read 2026-12-02)
- **Terms:** https://openalex.org/OpenAlex_termsofservice.pdf; pricing page says the ToS govern the service, API keys and paid plans, not reuse of CC0 data. The PDF's text could not be extracted (compressed, font-encoded): clauses on automated access, caching, redistribution are **UNVERIFIED**.
- **Signup:** https://openalex.org/signup (read 2026-12-02)

## Crossref (REST API, polite pool, retractions)

- **Base URL:** "Use https://api.crossref.org/ as your base URL." https://www.crossref.org/documentation/retrieve-metadata/rest-api/ (read 2026-12-02; page "Last updated: 2020-April-08")
- **Endpoints (from the API's own swagger):** `/works`, `/works/{doi}`, `/journals`, `/journals/{issn}`, `/journals/{issn}/works`, `/members`, `/funders`, `/prefixes`, `/types`, `/licenses`. https://api.crossref.org/swagger-docs (read 2026-12-02)
- **search_text:** `/works?query=…` and `query.bibliographic` ("useful for citation look up"); `rows` up to 1000; `cursor` ("Cursors expire after 5 minutes if not used"). https://api.crossref.org/swagger-docs (read 2026-12-02)
- **get_work:** `/works/{doi}`. Same source.
- **citations_backward:** `reference` field (select field), `has-references:1` filter; availability depends on the deposited record. https://api.crossref.org/swagger-docs and https://www.crossref.org/documentation/retrieve-metadata/rest-api/tips-for-using-the-crossref-rest-api/ (read 2026-12-02)
- **citations_forward:** NOT available as a list. "To retrieve the full list of citations you need be a member using Cited-by." Public API exposes only `is-referenced-by-count`. https://www.crossref.org/documentation/cited-by/ (read 2026-12-02; page last updated 2021-February-09)
- **related_works:** none. Only `relation` field (e.g. preprint/version links). https://api.crossref.org/swagger-docs (read 2026-12-02)
- **fulltext_legal:** none directly; `license` and `link` fields exist in records, `/licenses` endpoint. Usage details UNVERIFIED.
- **journal_info:** `/journals/{issn}`. Same source.
- **retraction_status:** `https://api.crossref.org/v1/works?filter=update-type:retraction`; notices carry `update-to` (retracted DOI), retracted items carry `updated-by`, and `source` is "publisher" or "retraction-watch". Retraction Watch database: `git clone https://gitlab.com/crossref/retraction-watch-data`, "updated every working day". https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/ (read 2026-12-02; page last updated 2025-January-19)
- **Auth:** none required ("no signup or registration is required"). Polite pool: "Include your email address in the `mailto` parameter or `agent` header"; best practice: "Use the `mailto` parameter and specify a `User-Agent` header that identifies you and your script." Plus: header `crossref-api-key: Bearer [API key]` (paid). https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/ (read 2026-12-02; "Last updated: 2025-October-16")
- **Rate limits (req/s, concurrency):** Public: DOI lookup 5 / 1, filters and queries 1 / 1. Polite: DOI lookup 10 / 3, filters and queries 3 / 3. Plus: 150 / none. Headers `x-rate-limit-limit`, `x-rate-limit-interval`, `x-concurrency-limit`; over limit 429; blocked 403. Same page (read 2026-12-02)
- **Caching:** "Try to avoid making the same requests repeatedly"; save responses locally (paraphrase). Tips page above (read 2026-12-02)
- **Response format:** JSON.
- **Data license:** "almost none of the metadata is subject to copyright, and you may use it for any purpose"; "Some abstracts contained in the metadata may be subject to copyright by publishers or authors." Not called CC0 on the page. https://www.crossref.org/documentation/retrieve-metadata/rest-api/ (read 2026-12-02)
- **Retraction Watch data license:** **UNVERIFIED** (no licence statement on the Crossref doc page, the GitLab project page or its README).
- **Terms-of-use URL for the REST API:** **UNVERIFIED** (no API terms page linked).
- **Free key:** none needed; Plus is paid.

## Unpaywall

- **Base URL / get_work:** `GET https://api.unpaywall.org/v2/{doi}?email=YOUR_EMAIL`. "Requests must include your email as a parameter at the end of the URL". "The current version of the API is Version 2, and this is the only version supported." https://unpaywall.org/products/api (read 2026-12-02; page is a JS app, text read from its official bundle https://unpaywall.org/js/app.4b06247a.js)
- **search_text:** `GET /v2/search?query=…` "Retired 18 September 2026. This endpoint now returns `410 Gone`." Use OpenAlex search instead. Same source.
- **fulltext_legal:** `best_oa_location`, `oa_locations`, `url_for_pdf`, per-location `license` (Creative Commons codes lowercased, `implied-oa`, or null), `oa_status` (gold/hybrid/bronze/green/closed). https://unpaywall.org/data-format (same bundle, read 2026-12-02)
- **citations_backward / forward, related_works, retraction_status:** not offered.
- **journal_info:** per-DOI journal fields only; ISSN-L finder "has been retired". Same bundle.
- **Auth:** email query parameter `email`; no key for the REST API. API keys exist only for the paid Data Feed (`/feed/changefiles?api_key=`). Same bundle (read 2026-12-02)
- **Rate limit:** "Please limit use to 100,000 calls per day." Per-second limit: UNVERIFIED (none stated).
- **Status:** "We are not retiring Unpaywall"; DOI lookup API "unchanged and staying"; new integrations should use an OpenAlex-native method. https://help.openalex.org/access/unpaywall/ (read 2026-12-02; "Last updated December 1, 2026")
- **Response format:** JSON.
- **Data license:** **UNVERIFIED** (not stated on the API, data-format or OpenAlex Unpaywall pages).
- **Terms:** https://unpaywall.org/legal/terms-of-service ("Last Revised: 5 November 2020"). Users must not "Make any automated use of the Service, except as expressly permitted under these Terms, or take any action that we deem to impose or to potentially impose an unreasonable or disproportionately large load on the Service". Whether the REST API counts as "expressly permitted" is not spelled out: UNVERIFIED.

## Semantic Scholar Academic Graph API (incl. Recommendations)

- **Base URLs:** `https://api.semanticscholar.org/graph/v1`, `https://api.semanticscholar.org/recommendations/v1`. https://api.semanticscholar.org/graph/v1/swagger.json and https://api.semanticscholar.org/recommendations/v1/swagger.json (official specs behind https://api.semanticscholar.org/api-docs/, read 2026-12-02)
- **search_text:** `GET /paper/search` (relevance), `/paper/search/bulk`, `/paper/search/match` (title), `/snippet/search`. Same spec.
- **get_work:** `GET /paper/{paper_id}`; ID forms include `CorpusId:…`, `DOI:10.18653/v1/N18-3011`, `ARXIV:…`; `POST /paper/batch`. Same spec.
- **citations_backward:** `GET /paper/{paper_id}/references`. **citations_forward:** `GET /paper/{paper_id}/citations` (`limit` "Must be <= 1000"). Same spec.
- **related_works:** `GET /papers/forpaper/{paper_id}` and `POST /papers/` (positive/negative examples). Recommendations spec.
- **fulltext_legal:** `openAccessPdf` field: url, status, license, and a legal disclaimer. Graph spec.
- **journal_info:** `journal`/`publicationVenue` fields: exact field docs not checked, UNVERIFIED.
- **retraction_status:** none found: UNVERIFIED.
- **Auth:** optional key; "If you are using an API key, it must be set in the header `x-api-key` (case-sensitive)." Graph spec (read 2026-12-02)
- **Rate limits:** no key: "rate-limited to 1000 requests per second shared among all unauthenticated users." With key: "The introductory rate limit for an API key is 1 RPS on all endpoints." https://www.semanticscholar.org/product/api (read 2026-12-02)
- **Free key / signup:** request form at https://www.semanticscholar.org/product/api#api-key-form (read 2026-12-02)
- **Response format:** JSON.
- **License / terms:** API License Agreement https://www.semanticscholar.org/product/api/license ("Last updated: May 17, 2023"): attribution "to "Semantic Scholar" on its website or in any published materials"; may not "repackage, sell, rent, lease, lend, distribute, or sublicense the API"; "will not attempt to exceed or circumvent limitations"; "will not disclose or provide the API Key to anyone else"; data use governed by accompanying licenses "such as CC BY-NC or ODC-BY". No caching clause. (read 2026-12-02)

## Europe PMC REST API

- **Base URL:** `https://www.ebi.ac.uk/europepmc/webservices/rest` (spec server URL `https://rest-api-live.europepmc.org/europepmc/webservices/rest`). https://www.ebi.ac.uk/europepmc/webservices/rest/v3/api-docs (OpenAPI, read 2026-12-02)
- **search_text:** `GET /search` (`query`, `resultType` idlist/lite/core, `pageSize` default 25 max 1000, `cursorMark` default `*`, `format` xml/json/dc, optional `email`), `POST /searchPOST`. Same spec.
- **get_work:** `GET /article/{source}/{id}` (sources AGR, CBA, CTX, ETH, HIR, MED, PAT, PMC, PPR). Same spec.
- **citations_backward:** `GET /{source}/{id}/references`. **citations_forward:** `GET /{source}/{id}/citations` (`pageSize` max 1000). Same spec.
- **related_works:** no endpoint in spec: none.
- **fulltext_legal:** `GET /{id}/fullTextXML` (IDs "starting 'PMC'"), `GET /{id}/supplementaryFiles`. Licence of full texts (OA subset): UNVERIFIED.
- **journal_info:** none beyond article fields.
- **retraction_status:** `POST /status-update-search` ("search for article status update"). Semantics: UNVERIFIED.
- **Auth:** none; `email` is optional: "registers the user's email address with EBI. The user can then be contacted about Web Service related news." Same spec.
- **Rate limits:** **UNVERIFIED** (europepmc.org/RestfulWebService and europepmc.org/developers returned 403 to automated fetches; not bypassed).
- **Response format:** XML (default), JSON, Dublin Core.
- **Terms:** EMBL-EBI Terms of Use https://www.ebi.ac.uk/about/terms-of-use/ ("Last revised: 14th October 2026"): use resources only "through the service interfaces provided"; use "to a level that prevents, or is likely to prevent" service to others may lead to blocking (paraphrase); EMBL-EBI "places no additional restrictions on the use or redistribution of the data", but original data may carry third-party rights. (read 2026-12-02)
- **Europe PMC's own licence page (europepmc.org/Copyright):** UNVERIFIED (403).

## arXiv API

- **Base URL:** `http://export.arxiv.org/api/query` (`/api/{method_name}?{parameters}`). https://info.arxiv.org/help/api/user-manual.html (read 2026-12-02)
- **search_text:** `search_query` with prefixes `ti`, `au`, `abs`, `co`, `jr`, `cat`, `rn`, `id`, `all`; `start`, `max_results` (default 10; max 2000 per call, 30,000 total, more gives HTTP 400); `sortBy`, `sortOrder`. Same page.
- **get_work:** `id_list=…`. DOI only as `<arxiv:doi>` when the author supplied it; `<arxiv:journal_ref>` likewise. Same page.
- **citations_backward / forward, related_works, retraction_status, journal_info:** not offered.
- **fulltext_legal:** PDF link (`title="pdf"`, e.g. `http://arxiv.org/pdf/…`). Redistribution "requires permission from the copyright holder"; you must not store and serve e-prints from your own servers without permission or a permitting licence (paraphrase). https://info.arxiv.org/help/api/tou.html (read 2026-12-02)
- **Auth:** none.
- **Rate limit:** "make no more than one request every three seconds, and limit requests to a single connection at a time" (all your machines combined). https://info.arxiv.org/help/api/tou.html; user manual: "incorporate a 3 second delay in your code". (read 2026-12-02)
- **Response format:** Atom 1.0 XML.
- **License:** metadata "under the terms of the Creative Commons Universal (CC0 1.0) Public Domain Declaration". Must not imply endorsement by arXiv. https://info.arxiv.org/help/api/tou.html (read 2026-12-02)
- **User-Agent:** no requirement found.

## CORE API v3

- **Base URL:** `https://api.core.ac.uk/v3/`. https://api.core.ac.uk/docs/v3 (read 2026-12-02; WebFetch got 403, plain curl got the page)
- **Endpoints named in docs:** `/v3/search/works`, `/v3/works/{identifier}`, `/v3/outputs/{identifier}`, `/v3/outputs/{identifier}/download`, `/v3/search/journals`, `/v3/journals/{identifier}`, `/v3/discover`, `/v3/recommend`. Same page.
- **search_text:** `/v3/search/works?q=…` (field lookups such as `doi:"…"`, `fullText:…`). **get_work:** `/v3/works/{id}` or search `doi:`. **fulltext_legal:** `fullText` field, `downloadUrl`, `/outputs/{id}/download` ("counts against your API tokens allowance and is generally more expensive"); "Full-text is not available for unauthenticated API users." **related_works:** `/v3/recommend` (details UNVERIFIED). **journal_info:** `/v3/journals/{identifier}`. **citations_backward/forward, retraction_status:** not offered.
- **Auth:** `Authorization: Bearer {apikey}` (docs examples). A query-parameter alternative: UNVERIFIED.
- **Rate limits (token based):** unauthenticated "100 tokens per day, maximum 10 per minute"; registered personal "1,000 tokens per day, maximum 25 per minute"; registered academic not at Supporting/Sustaining members "5,000 tokens per day, maximum 10 per minute"; members and non-academic organisations "up to about 200k tokens per day". Headers: `X-RateLimitRemaining`, `X-RateLimit-Retry-After`, `X-RateLimit-Limit`. "some calls such as recommender, scroll search and bulk queries will cost you more tokens". Same page.
- **Systematic PDF harvesting:** harvesting that circumvents the API "is unacceptable. Such usage will be blocked and associated API keys will be disabled." Same page.
- **Free key / signup:** email form on https://core.ac.uk/services/api ("Register for an API key"). Same page also says "One batch request or five single requests per 10 seconds" (contradicts the docs table). (read 2026-12-02)
- **Response format:** JSON.
- **License / terms:** https://core.ac.uk/terms: CORE reserves "the sui generis database rights"; "unauthorised extraction, scraping, or acquisition of CORE data through channels not intended for its distribution ... is strictly prohibited"; "you need to obtain a licence to use other CORE datasets as well as the CORE API, many of our users are eligible for a free licence"; contact CORE if building software that "is intended for the benefit of everyone but related to the functionality provided by one of CORE's existing services, such as ... an API, a recommender system, search, discovery system". Individuals may use CORE data freely in "own personal capacity" with acknowledgement. Licence framework "currently" under review. (read 2026-12-02)

## DOAJ API

- **Base URL:** "Base URL: https://doaj.org/api/" (v4.0.0, "This is the current version"; last change 21 Aug 2025, v4.0.1). https://doaj.org/api/docs (read 2026-12-02)
- **search_text:** `GET /api/search/articles/{search_query}` (`page`, `pageSize` default 10, "The page size limit is 50", `sort`). https://doaj.org/api/v4/swagger.json (read 2026-12-02)
- **get_work:** `GET /api/articles/{article_id}`; DOI via search query on `bibjson.identifier` (exact syntax UNVERIFIED).
- **journal_info:** `GET /api/search/journals/{search_query}`, `GET /api/journals/{journal_id}`. Same spec.
- **fulltext_legal:** article/journal license fields (`license`); journals are OA by inclusion. Article full-text link field: UNVERIFIED.
- **citations, related_works, retraction_status:** not offered.
- **Auth:** none for public read routes; "API keys are usually only available to publishers who submit data to DOAJ." https://doaj.org/api/docs (read 2026-12-02)
- **Rate limit:** "There is a rate limit of two requests per second on all API routes." Bursts: "up to five requests per user are queued". Same page.
- **Response format:** JSON.
- **License:** journal-level and article-level metadata "available with a CC0 waiver"; site content CC BY-SA 4.0. https://doaj.org/terms/ (read 2026-12-02)
- **Terms clauses on automated access/caching:** none found on the terms page.

## PubMed / NCBI E-utilities

- **Official E-utilities docs (NCBI Bookshelf NBK25497, NBK25499, NBK25501):** served only behind a "Checking your browser" bot check to both WebFetch and curl on 2026-12-02. Not bypassed. Therefore **base URL, endpoint parameters, rate limits (per-second with/without key), `api_key` parameter name, `tool`/`email` conventions, ELink link names (references/cited-by/similar), retmax limits: all UNVERIFIED.**
- **What was verified:** "The E-utilities are the public API to the NCBI Entrez system and allow access to all Entrez databases including PubMed, PMC…"; PMC offers "an ID convertor that interconverts PMCID's, PMID's, Manuscript ID's, and DOI's". https://www.ncbi.nlm.nih.gov/home/develop/api/ (read 2026-12-02)
- **PubMed web limits:** "PubMed can display up to 10,000 results"; "For programmatic use and bulk downloads, PubMed data is available via FTP." Full text: "NCBI does not hold the copyright to this material". https://pubmed.ncbi.nlm.nih.gov/help/ (read 2026-12-02)
- **Terms (NLM data):** acknowledge NLM with "Courtesy of the U.S. National Library of Medicine"; do not imply endorsement; redistributors must keep data current or state that it is not current. https://www.nlm.nih.gov/databases/download/terms_and_conditions.html ("Last Reviewed: May 21, 2019", read 2026-12-02). This page is framed for FTP downloads; whether it governs E-utilities: UNVERIFIED.
- **Free key / signup:** UNVERIFIED (doc page blocked).

## Contradictions between official pages

1. **OpenAlex, key required?** Deprecations page: "All users need an API key (free)". Authentication page (updated 29 Nov 2026): "you can make basic queries with no key at all". Live test: keyless call returned 200 with a $0.10/day budget. Treat the key as strongly recommended, not mandatory.
2. **OpenAlex, start date.** Starting fact "2026-02-13" is not on any page read; deprecations page says only "Before February 2026".
3. **OpenAlex, per-second limit.** Was 100 req/s for everyone until 27 June 2026; now 10 (no key) / 30 (free key).
4. **OpenAlex, header semantics.** Docs call `X-RateLimit-Limit` the "total daily budget"; live it is in credits (1000 = $0.10), with separate `-USD` headers that the docs do not list.
5. **Unpaywall.** OpenAlex help says the DOI API is "unchanged and staying"; the Unpaywall site shows `/v2/search` retired 18 Sep 2026 (410). Both true: only search was retired.
6. **Unpaywall ToS (2020)** bans automated use "except as expressly permitted", while the API page invites 100,000 calls/day.
7. **CORE.** Services page: "One batch request or five single requests per 10 seconds"; docs table: 10 or 25 per minute plus daily token quotas. Also "Free API access without registration (subject to our T&Cs)" vs terms: "you need to obtain a licence to use ... the CORE API".

## Summary table

| Provider | Auth | Suggested env var | Rate limit (as documented) | Data license | Enable by default | Notes |
|---|---|---|---|---|---|---|
| OpenAlex | free key, optional for basic use (`api_key` param or `Authorization: Bearer`) | `OPENALEX_API_KEY` | 10 req/s no key (per IP), 30 with free key; $0.10/day keyless, $1/day free key | CC0 | yes | Singleton free, list $0.10/1k, search $1/1k, PDF $10/1k; `GET /rate-limit` free; mailto ignored; ToS PDF text unverified |
| Crossref | none; polite pool via `mailto` param or UA | `CROSSREF_MAILTO` | public 5 req/s DOI / 1 req/s queries (conc. 1); polite 10/3 (conc. 3) | "almost none ... subject to copyright"; abstracts may be | yes | No public cited-by list (count only); retractions via `filter=update-type:retraction`; RW data license unverified |
| Unpaywall | `email` query param (required) | `UNPAYWALL_EMAIL` | 100,000 calls/day; per-second not stated | UNVERIFIED | no | DOI lookup only; `/v2/search` 410 since 18 Sep 2026; 2020 ToS automated-use clause; license unverified |
| Semantic Scholar (Graph + Recs) | optional free key, header `x-api-key` | `S2_API_KEY` | 1000 req/s shared by all keyless users; 1 RPS with key | per-dataset (CC BY-NC / ODC-BY); API license agreement | yes | Attribution "Semantic Scholar" required; key not shareable; no redistribution of the API |
| Europe PMC | none; optional `email` | `EUROPEPMC_EMAIL` (optional) | UNVERIFIED | EMBL-EBI: no added restrictions; third-party rights apply | no | europepmc.org docs 403 to bots; endpoints verified from OpenAPI spec |
| arXiv | none | none | 1 request / 3 s, single connection | Metadata CC0; e-prints need rights holder permission to redistribute | yes | Atom XML; max 2000/call, 30,000 total; no citations |
| CORE v3 | `Authorization: Bearer` key (free registration) | `CORE_API_KEY` | keyless 100 tokens/day, 10/min; personal key 1,000/day, 25/min | Sui generis DB rights; licence needed (free for many) | no | Full text needs a key; terms ask tools that resemble CORE's search/API to contact CORE; conflicting limit text |
| DOAJ | none for reads (keys for publishers) | none | 2 req/s, bursts of 5 queued | Metadata CC0 | yes | pageSize max 50; journal and article search; no citations |
| PubMed / E-utilities | UNVERIFIED (docs behind bot check) | `NCBI_API_KEY` (proposed) | UNVERIFIED | NLM terms: acknowledge "Courtesy of the U.S. National Library of Medicine" | no | NCBI Bookshelf docs blocked by CAPTCHA; re-verify by hand before enabling |

# Secondary providers and MCP ecosystem

## INSPIRE-HEP REST API
- Base URL: `https://inspirehep.net/api/`; any website path prefixed with `/api/` returns JSON. Source: https://github.com/inspirehep/rest-api-doc (read 2026-12-02)
- Search: `GET /api/literature?q=...` (SPIRES-style or `field.path:value` queries). Get by id: `/api/literature/{recid}`, `/api/doi/{doi}`, `/api/arxiv/{arxiv_id}`. (read 2026-12-02)
- Citations: query `refersto:...` (doc example `refersto a E.Witten.1`); live probe `q=refersto:recid:451647` returned hits. References: no dedicated endpoint documented; record JSON carries them (exact field path **UNVERIFIED**).
- Formats: `json` (default), `json-expanded`, `bibtex`, `latex-eu`, `latex-us`, `cv` via `format=` or `Accept`. (read 2026-12-02)
- Pagination: `size` + `page`; default 10, max `size` 1000 (larger gives HTTP 400); more than 10000 results per query not supported. (read 2026-12-02)
- Auth: none.
- Rate limit: 15 requests per IP per 5 s window; HTTP 429 when exceeded; blocked requests still count, wait at least 5 s. (read 2026-12-02)
- License/terms: https://help.inspirehep.net/knowledge-base/terms-of-use/ (read 2026-12-02): metadata reusable under CC0 with caveats; abstracts reusable only where `abstracts.source` is arXiv or CERN; "The download of email addresses is not permitted"; reconstructing full texts from snippets not allowed; use that interferes with operations may lead to restricted access. No clause on caching or redistribution beyond the above.
- Signup: none needed.

## NASA ADS API
- Base URL: `https://api.adsabs.harvard.edu/v1/` (from README examples, e.g. `/v1/search/query?q=star`). Source: https://github.com/adsabs/adsabs-dev-api (read 2026-12-02)
- Endpoints named: Search (`/search/query`), Export, Metrics, Libraries, Journals. Exact export/metrics paths **UNVERIFIED** (the official API reference page is JS-rendered and did not load).
- Query operators: `citations(query)` = records citing the results; `references(query)` = records cited by the results. Source: https://adsabs.github.io/help/search/citations-and-references (read 2026-12-02)
- Identifier fields: `doi:`, `bibcode:`, `identifier:` (alternative bibcodes, DOIs, arXiv ids); no dedicated `arxiv:` field documented. Source: https://adsabs.github.io/help/search/comprehensive-solr-term-list (read 2026-12-02)
- Auth: required. Header `Authorization: Bearer <token>`. Token: https://ui.adsabs.harvard.edu/user/settings/token (needs ADS account). (read 2026-12-02)
- Rate limit: "currently 5000 regular requests/day for most request types"; increases on request to adshelp@cfa.harvard.edu. Source: https://adsabs.github.io/help/policies/rate-limits (read 2026-12-02). README shows `X-RateLimit-Limit/Remaining/Reset` headers, per-endpoint limits, reset at midnight UTC (read 2026-12-02).
- Terms: https://adsabs.github.io/help/terms/ (read 2026-12-02): "You also shouldn't redistribute any data you obtain from our services to third-parties"; no partial or full copy of the data; contact ADS first before regularly downloading and storing API data; do not circumvent token rate limits; do not "reproduce the core experience" of ADS. No open data license stated.

## DBLP search API
- Official docs page https://dblp.org/faq/How+to+use+the+dblp+search+API.html returned an Anubis bot-check page (HTTP 202 challenge) on 2026-12-02; not bypassed. All dblp facts below are **UNVERIFIED**.
- Live probe: `https://dblp.org/search/publ/api?q=transformer&format=json&h=1` also returned the Anubis HTML challenge (HTTP 202, text/html) to a plain HTTP client. A plain client cannot currently use the API.
- Endpoints/params (`/search/publ|author|venue/api`, `q`, `format`, `h`, `f`, `c`), rate limits, license (commonly said to be CC0): **UNVERIFIED**.
- Official alternatives seen on https://blog.dblp.org/ (read 2026-12-02): monthly dumps with DOIs on DROPS (post 2024-12-02), public SPARQL query service (post 2024-09-09). Access rules for them **UNVERIFIED**.

## OpenCitations (Index v2, Meta v1)
- Index base: `https://api.opencitations.net/index/v2`. Endpoints: `/citations/{id}`, `/references/{id}`, `/citation-count/{id}`, `/reference-count/{id}`, `/venue-citation-count/{issn}`, `/citation/{oci}` (OCI without `oci:` prefix). Ids: `doi:`, `omid:`, `pmid:`, `issn:`, `isbn:`. Source: https://api.opencitations.net/index/v2 (read 2026-12-02)
- Meta base: `https://api.opencitations.net/meta/v1`. Endpoints: `/metadata/{ids}` (multiple ids joined by `__`; `doi:`, `issn:`, `isbn:`, `omid:`, `openalex:`, `pmid:`, `pmcid:`), `/author/{orcid:|omid:}`, `/editor/{...}`. Source: https://api.opencitations.net/meta/v1 (read 2026-12-02)
- Auth: token **optional**. "Use of an OpenCitations Access Token is not compulsory." Header `authorization: <token>`. Token page: https://opencitations.net/accesstoken (email used only to send the token, not stored permanently). (read 2026-12-02). Live probe without token: HTTP 200.
- Rate limit: "API calls are rate-limited to 180 requests/minute per IP address"; dumps at download.opencitations.net for bulk. (both docs, read 2026-12-02)
- License: data in "any of the OpenCitations datasets" under CC0. Source: https://opencitations.net/about (read 2026-12-02). API docs themselves are CC BY 4.0. No separate API terms-of-use page found; privacy policy https://opencitations.net/privacy-policy/.

## OSF Preprints API
- Base URL: `https://api.osf.io/v2/`. Source: https://developer.osf.io/ (spec https://developer.osf.io/swagger.json, read 2026-12-02)
- Endpoints: `/preprints/` (all providers, newest first, 10 per page), `/preprints/{id}/`, `/preprints/{id}/identifiers/` (DOIs, ARKs), `/preprints/{id}/citation/{style_id}/`, `/providers/preprints/{provider_id}/preprints/`. (read 2026-12-02)
- Filtering on `/preprints/`: only `id`, `is_published`, `date_created`, `date_modified`, `provider` (e.g. `filter[provider]=socarxiv`). **No keyword/title search documented on this endpoint.** Generic `filter[<field>]` substring matching exists for other collections. (read 2026-12-02)
- Pagination: JSON:API `page` param, follow `links.next`; `meta` has totals and per_page. Max page size **UNVERIFIED**.
- Auth: none for public content; optional Personal Access Token as `Authorization: Bearer <token>`, created at https://osf.io/settings/tokens. (read 2026-12-02)
- Rate limit: "Authenticated requests have a rate limit of 10,000/day. Unauthenticated requests have a rate limit of 100/hour." 429 with `Retry-After`. (read 2026-12-02)
- Terms: https://github.com/CenterForOpenScience/centerforopenscience.org/blob/master/TERMS_OF_USE.md (last updated 2026-11-15, read 2026-12-02): public API users bound by terms; no "unreasonable traffic loads"; suspension for "excessive consumption of system resources"; no harvesting of emails/personal data for commercial purposes; content licensed per administrator-chosen license, unlicensed content "copyrighted by default". **Metadata license not stated (UNVERIFIED).**

## HAL API
- Search base: `https://api.archives-ouvertes.fr/search/` (optionally `/search/{portal}/` or `/search/{COLLECTION}/`). Source: https://api.archives-ouvertes.fr/docs/search (read 2026-12-02)
- Params: `q`, `fl`, `rows` (default 30, max 10000; docs advise 500-1000 max per response), `start`, `wt` (json default; xml, xml-tei, bibtex, endnote, rss, atom, csv), `fq`, `sort`, `cursorMark` (needs unique sort e.g. `docid asc`). DOI field `doiId_s`. (read 2026-12-02)
- Other APIs: ref, SWORD, OAI-PMH. Source: https://api.archives-ouvertes.fr/docs (read 2026-12-02)
- Auth: none for reading; metadata "accessible via open APIs (no prior registration), OAI-PMH and in a triplestore". Source: https://static.ccsd.cnrs.fr/en/principles/ (read 2026-12-02)
- Rate limits: none documented (read 2026-12-02).
- License: metadata "distributed under a CC0 license" (same principles page, read 2026-12-02). File licenses vary per deposit. No dedicated API terms page; legal notice https://about.hal.science/legal-notice/.

## Zenodo REST API
- Base URL: `https://zenodo.org/api/`. Source: https://developers.zenodo.org/ (read 2026-12-02)
- Search: `GET /api/records/` with `q`, `size`, `page`, `sort` (`bestmatch`, `mostrecent`, `-` prefix), `status`, `all_versions`, `communities`, `type`, `subtype`, `bounds`, `custom`. `size`: "Maximum 25 for anonymous requests, 100 for authenticated requests." Get: `GET /api/records/{id}`. No dedicated DOI endpoint; query via `q` (escape `/`). (read 2026-12-02)
- Auth: optional for public search; `Authorization: Bearer <token>` (preferred) or `access_token` query param. Token: https://zenodo.org/account/settings/applications/tokens/new/ (read 2026-12-02). Docs also say "All API access requires an access token" in the quickstart (inconsistent with guest search limits).
- Rate limits: guest 60/min and 2000/hour; authenticated 100/min and 5000/hour; search REST endpoints 30/min; OAI-PMH 30/min. Headers `X-RateLimit-Limit/Remaining/Reset`. (read 2026-12-02)
- User-Agent: recommended `MyToolName/1.0 (+https://...; contact@...)`; generic agents may be rate-limited or blocked. (read 2026-12-02)
- License/terms: https://about.zenodo.org/terms/ (v1.3, read 2026-12-02): "Unless specified otherwise, Zenodo metadata may be freely reused under the CC0 waiver"; content access open for non-military purposes; files under each record's own license. No API, caching or crawling clauses.

## DataCite REST API
- Base URL: `https://api.datacite.org` (test `https://api.test.datacite.org`); v2 current, v1 endpoints `/works`, `/members`, `/data-centers` deprecated. Source: https://support.datacite.org/docs/api (read 2026-12-02)
- Endpoints: `GET /dois` with `query`, `page[number]`, `page[size]`, `page[cursor]`, `fields[dois]`, `sort=citation-count|-citation-count`, `detail=true` (adds citations, references, parts, versions). Source: https://support.datacite.org/docs/api-queries (read 2026-12-02). `GET /dois/{id}` (opt. `affiliation`, `publisher`, `enriched`). Source: https://support.datacite.org/reference/get_dois-id (read 2026-12-02). Max `page[size]` **UNVERIFIED**.
- Auth: none for reading public DOIs. (read 2026-12-02)
- Rate limit: 3000 requests per 5-minute window per IP; content negotiation via doi.org 1000 per 5 min; use incremental backoff. Source: https://support.datacite.org/docs/is-there-a-rate-limit-for-making-requests-against-the-datacite-apis (read 2026-12-02)
- Polite use: `User-Agent: MyScript/1.0 (https://...; mailto:...)`. (read 2026-12-02)
- License: CC0 1.0 waiver on the "DataCite Data File" ("all DOIs and deposited metadata"), attribution requested. Source: https://support.datacite.org/docs/datacite-data-file-use-policy (read 2026-12-02). Note: website terms https://datacite.org/terms-and-conditions/ forbid "systematic or automated data collection" without consent; that page does not mention the API (scope conflict, flag).

## ORCID public API
- Base URL: `https://pub.orcid.org/v3.0`. Endpoints: `/{orcid}/record`, `/{orcid}/works`, `/{orcid}/work/{put-code}`, bulk `/{orcid}/works/{pc1},{pc2}` (max 100); search `/search/?q=`, `/expanded-search/?q=`, `/csv-search/?q=&fl=`; `rows` max 1000, results capped at 10,000. Sources: https://info.orcid.org/documentation/api-tutorials/api-tutorial-searching-the-orcid-registry/ and https://info.orcid.org/documentation/api-tutorials/api-tutorial-read-data-on-a-record/ (read 2026-12-02)
- Auth: limits page lists an **Anonymous API** (no credentials); tutorials say a `/read-public` token is needed (client_credentials grant, `scope=/read-public`, POST to `https://orcid.org/oauth/token`; only sandbox URL shown). Live probe: anonymous `GET /v3.0/{id}/record` with `Accept: application/vnd.orcid+json` returned 200. Credentials: register via Developer Tools on an ORCID account, https://info.orcid.org/documentation/features/public-api/ (read 2026-12-02)
- Rate limits: Anonymous 12 req/s, burst 40/s, 25k reads/day per IP; Public (registered) 12 req/s, burst 40, 100k reads/day per client id; over burst returns 503. Source: https://info.orcid.org/ufaqs/what-are-the-api-limits/ (read 2026-12-02)
- Terms: https://info.orcid.org/public-client-terms-of-service/ (updated 2024-10-23, read 2026-12-02): non-commercial only ("you may not charge any re-use fees"; no revenue-generating product); credentials granted to individuals, not shareable; no exceeding posted limits; no continuous polling of the registry; only data marked public. Caching/redistribution not addressed. Data license for API responses **UNVERIFIED** (the CC0 statement found covers website text only).

## MCP Registry (registry.modelcontextprotocol.io)
- Status: still **preview**. "The MCP Registry is currently in preview. Breaking changes or data resets may occur before general availability." Source: https://github.com/modelcontextprotocol/registry/blob/main/docs/modelcontextprotocol-io/about.mdx (read 2026-12-02). README notes a 2025-10-24 API freeze on v0.1 (read 2026-12-02). Latest release v1.8.21 (2026-11-27, GitHub releases API).
- Base URLs: prod `https://registry.modelcontextprotocol.io`, staging `https://staging.registry.modelcontextprotocol.io`; live docs `/docs`, spec `/openapi.yaml`. Source: docs/reference/api/official-registry-api.md (read 2026-12-02)
- Read API: `GET /v0.1/servers` with `cursor` (opaque, from `metadata.nextCursor`), `limit`, `search` (case-insensitive substring on server **name** only; at least 3 characters else 422), `updated_since` (RFC3339; forces `include_deleted=true`), `version` (`latest` or exact), `include_deleted`. `GET /v0.1/servers/{url-encoded name}/versions`, `GET /v0.1/servers/{name}/versions/{version|latest}`. Results: one record per version, sorted by name then version string as text; use `version=latest`; check `_meta["io.modelcontextprotocol.registry/official"].status == "active"`. Source: docs/reference/api/openapi.yaml + official-registry-api.md (read 2026-12-02)
- Live probe: `limit=500` returns 422 "expected number <= 100" (so max 100); `search=ab` returns 422; response `metadata` = `{nextCursor, count}`. `search=literature-mcp&version=latest` returned count 0 (name not taken on 2026-12-02).
- PyPI: supported (`"registryType": "pypi"`, official pypi.org only). Ownership: README (PyPI long description) must contain `mcp-name: <server name>`, may be hidden in `<!-- mcp-name: io.github.user/server -->`, must be followed by a boundary (newline, whitespace, tag, `-->`). Source: docs/modelcontextprotocol-io/package-types.mdx (read 2026-12-02). Also npm, NuGet, OCI, MCPB, Cargo listed there.
- Namespace: GitHub auth means name `io.github.<username>/*` (personal always granted); org namespace `io.github.<org>/*` requires org Owner, and `mcp-publisher login github` currently cannot publish to org namespaces (issue #1468). Domain namespaces via DNS or HTTP verification; GitHub OIDC for Actions. Source: docs/modelcontextprotocol-io/authentication.mdx (read 2026-12-02)

## MCP Python SDK (PyPI `mcp`)
- Latest: **2.3.0**, uploaded 2026-10-02; `requires_python >=3.10`. v1 line still maintained (1.30.0, 2026-09-07). Source: https://pypi.org/pypi/mcp/json and GitHub releases (read 2026-12-02). Docs: https://py.sdk.modelcontextprotocol.io/
- **FastMCP renamed to `MCPServer`** in 2.x: `from mcp.server import MCPServer` (also `mcp.server.mcpserver.MCPServer`). Importing `mcp.server.fastmcp` raises ModuleNotFoundError pointing to the migration guide ("or pin 'mcp<2'"). Source: v2.3.0 source `src/mcp/server/fastmcp.py`, README (read 2026-12-02)
- Tool annotations: `@mcp.tool(name=, title=, description=, annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False), icons=, meta=, structured_output=)`; `from mcp.types import ToolAnnotations`. Fields are snake_case (`read_only_hint`, `destructive_hint`, `idempotent_hint`, `open_world_hint`), serialized as camelCase on the wire via aliases; camelCase kwargs still accepted at construction. Source: docs_src/tools/tutorial005.py, mcp_types `_types.py` (alias_generator=to_camel, populate_by_name=True), docs/migration.md (read 2026-12-02)
- Structured output: `structured_output: bool | None` (None = auto-detect from return annotation); return a BaseModel, TypedDict, dataclass, list or dict and the SDK emits `output_schema` and validates; results read as `result.structured_content`. Source: docs/servers/structured-output.md (read 2026-12-02)
- Streamable HTTP: `mcp.run("streamable-http", host=, port=, streamable_http_path=, json_response=, stateless_http=, ...)`; also `mcp.streamable_http_app(json_response=False, stateless_http=False, ...)`. Caveat: for protocol 2026-07-28 requests the transport is sessionless by construction and `stateless_http` is "a knob for the legacy leg only"; `json_response=True` gives single JSON bodies but breaks mid-call elicitation/sampling and drops per-call progress. Source: docs/run/deploy.md, docs/run/index.md (read 2026-12-02)
- Client: high-level `from mcp import Client`; `Client("http://localhost:8000/mcp")` = Streamable HTTP, `Client(StdioServerParameters(...))` = stdio, `Client(server_object)` = in-process. Low-level still exported: `ClientSession`, `stdio_client`, `StdioServerParameters` (from `mcp`), `streamable_http_client(url, *, http_client=None, terminate_on_close=True, max_sse_event_size=...)` in `mcp.client.streamable_http`. **`streamablehttp_client` removed** in 2.x; headers/timeouts now go on a `httpx2.AsyncClient` passed as `http_client` (no `headers=`/`timeout=` kwargs). Dependency switched to `httpx2>=2.10.0` and separate `mcp-types` package. Source: src/mcp/__init__.py, src/mcp/client/streamable_http.py, docs/client/transports.md, docs/migration.md (read 2026-12-02)

## Summary table (providers)

| provider | auth | suggested env var (proposal) | rate limit | license | enable by default | notes |
|---|---|---|---|---|---|---|
| INSPIRE-HEP | none | none | 15 req / 5 s per IP | metadata CC0 with caveats | yes | max size 1000, 10k result cap; no email harvesting; abstracts only if source arXiv/CERN |
| NASA ADS | Bearer token required | `ADS_API_TOKEN` | 5000 req/day (most types) | none; terms forbid redistribution | no | opt-in with user's own token; no caching/mirroring without contact |
| DBLP | UNVERIFIED | none | UNVERIFIED | UNVERIFIED | no | docs and API behind Anubis bot check on 2026-12-02; plain clients get HTML challenge |
| OpenCitations | optional token, `authorization` header | `OPENCITATIONS_ACCESS_TOKEN` | 180 req/min per IP | CC0 (all datasets) | yes | Index v2 + Meta v1; token free, email only for delivery |
| OSF Preprints | none / optional PAT Bearer | `OSF_TOKEN` | 100/hour anon, 10,000/day authed | metadata UNVERIFIED; content per item license | no | no keyword search on /preprints/; very low anon quota |
| HAL | none | none | none documented | metadata CC0 | yes | rows max 10000; self-throttle since no published limit |
| Zenodo | optional Bearer token | `ZENODO_ACCESS_TOKEN` | guest 60/min, 2000/h; search 30/min | metadata CC0 | yes | anon size max 25; send identifying User-Agent |
| DataCite | none | none | 3000 / 5 min per IP | CC0 data file, attribution requested | yes | send User-Agent with mailto; website T&C anti-automation clause, API not named |
| ORCID public | anonymous or /read-public token | `ORCID_CLIENT_ID` + `ORCID_CLIENT_SECRET` | anon 12 req/s, burst 40, 25k/day per IP | API data license UNVERIFIED | no | ToS non-commercial only, no continuous polling, credentials per individual |

## SDK code facts (mcp 2.3.0, 2026-10-02)

```python
# server
from mcp.server import MCPServer              # was: from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
mcp = MCPServer("literature")
@mcp.tool(title="Search", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=True),
          structured_output=None)            # None = infer from return type
def search(query: str) -> list[dict]: ...
mcp.run()                                     # stdio
mcp.run("streamable-http", host="127.0.0.1", port=8000, streamable_http_path="/mcp",
        json_response=True, stateless_http=True)   # stateless_http only affects pre-2026-07-28 clients
app = mcp.streamable_http_app(json_response=True, stateless_http=True)

# client
from mcp import Client, ClientSession, StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamable_http_client   # streamablehttp_client is gone
async with Client("http://127.0.0.1:8000/mcp") as c: r = await c.call_tool("search", {"query": "x"}); r.structured_content
async with Client(StdioServerParameters(command="python", args=["-m", "literature_mcp"])) as c: ...
# headers/timeouts: streamable_http_client(url, http_client=httpx2.AsyncClient(headers=..., timeout=...))
# attributes are snake_case (tool.input_schema, result.structured_content); model_dump(by_alias=True) for wire JSON
```
