-- Reference tables: edited by hand in data/tables/*.csv and reviewed in git.

CREATE TABLE sources (
    source_id      VARCHAR PRIMARY KEY,
    name_en        VARCHAR NOT NULL,
    name_zh        VARCHAR,
    tier           INTEGER NOT NULL CHECK (tier BETWEEN 1 AND 5),
    url            VARCHAR NOT NULL CHECK (url LIKE 'http%'),
    access_method  VARCHAR NOT NULL CHECK (access_method IN
                     ('api', 'web', 'firecrawl', 'manual_download', 'cross_check_only')),
    language       VARCHAR NOT NULL,
    access_status  VARCHAR NOT NULL CHECK (access_status IN
                     ('ok', 'partial', 'blocked', 'untested')),
    status_checked DATE,
    notes          VARCHAR
);

CREATE TABLE variables (           -- the data dictionary
    variable_id  VARCHAR PRIMARY KEY,
    topic        VARCHAR NOT NULL CHECK (topic IN
                   ('equipment', 'materials', 'trade', 'companies', 'production', 'macro', 'policy')),
    name_en      VARCHAR NOT NULL,
    name_zh      VARCHAR NOT NULL,
    definition   VARCHAR NOT NULL,
    unit         VARCHAR NOT NULL,
    measure_type VARCHAR NOT NULL CHECK (measure_type IN ('flow', 'stock', 'ratio')),
    min_value    DOUBLE,
    max_value    DOUBLE,
    notes        VARCHAR
);

CREATE TABLE entities (
    entity_id   VARCHAR PRIMARY KEY,
    entity_type VARCHAR NOT NULL CHECK (entity_type IN ('economy', 'aggregate', 'company', 'industry', 'fund', 'state_investor')),
    name_en     VARCHAR NOT NULL,
    name_zh     VARCHAR,
    stock_code  VARCHAR,
    segment     VARCHAR,
    source_url  VARCHAR,
    notes       VARCHAR
);

CREATE TABLE hs_codes (
    hs_edition  VARCHAR NOT NULL CHECK (hs_edition IN ('HS2012', 'HS2017', 'HS2022')),
    code        VARCHAR NOT NULL,
    description VARCHAR NOT NULL,
    segment     VARCHAR NOT NULL,
    exclusivity VARCHAR NOT NULL CHECK (exclusivity IN ('semiconductor_only', 'mixed_use')),
    source_url  VARCHAR NOT NULL,
    PRIMARY KEY (hs_edition, code)
);

CREATE TABLE hs_concordance (
    from_edition VARCHAR NOT NULL,
    from_code    VARCHAR NOT NULL,
    to_edition   VARCHAR NOT NULL,
    to_code      VARCHAR NOT NULL,
    relationship VARCHAR NOT NULL CHECK (relationship IN ('same_code', 'split')),
    status       VARCHAR NOT NULL CHECK (status IN ('provisional', 'confirmed')),
    notes        VARCHAR,
    PRIMARY KEY (from_edition, from_code, to_edition, to_code),
    FOREIGN KEY (from_edition, from_code) REFERENCES hs_codes (hs_edition, code),
    FOREIGN KEY (to_edition, to_code) REFERENCES hs_codes (hs_edition, code)
);

-- Ledger tables: append-only, written only by the pipeline.

CREATE TABLE runs (
    run_id       VARCHAR PRIMARY KEY,
    started_at   TIMESTAMP NOT NULL,
    extractor    VARCHAR NOT NULL,
    code_version VARCHAR NOT NULL,
    operator     VARCHAR NOT NULL,
    parameters   VARCHAR NOT NULL
);

CREATE TABLE documents (
    document_id             VARCHAR PRIMARY KEY,
    source_id               VARCHAR NOT NULL REFERENCES sources (source_id),
    run_id                  VARCHAR NOT NULL REFERENCES runs (run_id),
    source_url              VARCHAR NOT NULL CHECK (source_url LIKE 'http%'),
    title_original          VARCHAR NOT NULL,
    publication_date        DATE,
    publication_date_status VARCHAR NOT NULL,
    retrieved_at            TIMESTAMP NOT NULL,
    sha256                  VARCHAR NOT NULL,
    media_type              VARCHAR NOT NULL,
    size_bytes              BIGINT NOT NULL CHECK (size_bytes > 0),
    archive_path            VARCHAR NOT NULL,
    CHECK (publication_date_status IN ('stated', 'not_stated')),
    CHECK ((publication_date_status = 'stated') = (publication_date IS NOT NULL))
);

CREATE TABLE observations (
    observation_id          VARCHAR PRIMARY KEY,
    document_id             VARCHAR NOT NULL REFERENCES documents (document_id),
    run_id                  VARCHAR NOT NULL REFERENCES runs (run_id),
    variable_id             VARCHAR NOT NULL REFERENCES variables (variable_id),
    entity_id               VARCHAR NOT NULL REFERENCES entities (entity_id),
    counterparty_id         VARCHAR REFERENCES entities (entity_id),
    hs_edition              VARCHAR,
    product_code            VARCHAR,
    reporting_year          INTEGER NOT NULL CHECK (reporting_year BETWEEN 2014 AND 2026),
    period                  VARCHAR NOT NULL,
    basis                   VARCHAR NOT NULL CHECK (basis IN
                              ('reported', 'preliminary', 'estimated', 'forecast')),
    value                   DECIMAL(38, 9) NOT NULL,
    unit                    VARCHAR NOT NULL,
    value_original          VARCHAR NOT NULL,
    unit_original           VARCHAR NOT NULL,
    text_original           VARCHAR,
    locator                 VARCHAR NOT NULL,
    extraction_method       VARCHAR NOT NULL CHECK (extraction_method IN
                              ('api', 'html_table', 'html_text', 'pdf_text', 'pdf_table',
                               'pdf_ocr', 'spreadsheet', 'manual')),
    source_url              VARCHAR NOT NULL CHECK (source_url LIKE 'http%'),
    publication_date        DATE,
    publication_date_status VARCHAR NOT NULL,
    created_at              TIMESTAMP NOT NULL,
    notes                   VARCHAR,
    -- 2023, 2023-07, 2023-Q3, 2023-H1, or cumulative year to date 2023-9M
    CHECK (regexp_full_match(period, '\d{4}(-(0[1-9]|1[0-2])|-Q[1-4]|-H[12]|-[1-9]M|-1[01]M)?')),
    CHECK (CAST(left(period, 4) AS INTEGER) = reporting_year),
    CHECK ((hs_edition IS NULL) = (product_code IS NULL)),
    CHECK (publication_date_status IN ('stated', 'not_stated')),
    CHECK ((publication_date_status = 'stated') = (publication_date IS NOT NULL)),
    -- Free text must be accompanied by the passage it was read from.
    CHECK (extraction_method = 'api' OR text_original IS NOT NULL),
    FOREIGN KEY (hs_edition, product_code) REFERENCES hs_codes (hs_edition, code)
);

CREATE TABLE revisions (
    revision_id        VARCHAR PRIMARY KEY,
    old_observation_id VARCHAR NOT NULL UNIQUE REFERENCES observations (observation_id),
    new_observation_id VARCHAR NOT NULL REFERENCES observations (observation_id),
    reason             VARCHAR NOT NULL,
    operator           VARCHAR NOT NULL,
    revised_at         TIMESTAMP NOT NULL,
    CHECK (old_observation_id <> new_observation_id)
);

CREATE TABLE verifications (
    verification_id         VARCHAR PRIMARY KEY,
    observation_id          VARCHAR NOT NULL REFERENCES observations (observation_id),
    status                  VARCHAR NOT NULL CHECK (status IN
                              ('source_checked', 'corroborated', 'flagged', 'rejected')),
    checker                 VARCHAR NOT NULL,
    evidence_observation_id VARCHAR REFERENCES observations (observation_id),
    note                    VARCHAR NOT NULL,
    checked_at              TIMESTAMP NOT NULL,
    CHECK (status <> 'corroborated' OR evidence_observation_id IS NOT NULL)
);

-- Policy milestones: edited by hand like the reference tables, but each row cites an
-- archived document. An event is publishable once someone else has checked it.

CREATE TABLE policy_events (
    event_id       VARCHAR PRIMARY KEY,
    event_date     DATE NOT NULL,
    date_basis     VARCHAR NOT NULL CHECK (date_basis IN
                     ('issued', 'effective', 'announced', 'established')),
    published_on   DATE NOT NULL,
    track          VARCHAR NOT NULL CHECK (track IN
                     ('china_industrial', 'us_measure', 'allied_control', 'china_control')),
    issuer         VARCHAR NOT NULL,
    title_en       VARCHAR NOT NULL,
    title_original VARCHAR NOT NULL,
    summary        VARCHAR NOT NULL,
    segments       VARCHAR NOT NULL,
    document_id    VARCHAR NOT NULL REFERENCES documents (document_id),
    locator        VARCHAR NOT NULL,
    page_url       VARCHAR NOT NULL CHECK (page_url LIKE 'http%'),
    recorded_by    VARCHAR NOT NULL,
    checked_by     VARCHAR,
    check_note     VARCHAR,
    CHECK (event_date >= DATE '2014-01-01'),
    CHECK (checked_by IS NULL OR (checked_by <> recorded_by AND check_note IS NOT NULL))
);

-- Barriers to replacing foreign technology: edited and checked in the same way as milestones.

CREATE TABLE substitution_barriers (
    barrier_id     VARCHAR PRIMARY KEY,
    position       INTEGER NOT NULL UNIQUE,
    area           VARCHAR NOT NULL,
    title_en       VARCHAR NOT NULL,
    summary        VARCHAR NOT NULL,
    quote_original VARCHAR NOT NULL,
    document_id    VARCHAR NOT NULL REFERENCES documents (document_id),
    locator        VARCHAR NOT NULL,
    recorded_by    VARCHAR NOT NULL,
    checked_by     VARCHAR,
    check_note     VARCHAR,
    CHECK (checked_by IS NULL OR (checked_by <> recorded_by AND check_note IS NOT NULL))
);

-- What outside research found, each with its quotation, published once checked.
CREATE TABLE findings (
    finding_id     VARCHAR PRIMARY KEY,
    position       INTEGER NOT NULL UNIQUE,
    topic          VARCHAR NOT NULL,
    title_en       VARCHAR NOT NULL,
    summary        VARCHAR NOT NULL,
    quote_original VARCHAR NOT NULL,
    document_id    VARCHAR NOT NULL REFERENCES documents (document_id),
    locator        VARCHAR NOT NULL,
    recorded_by    VARCHAR NOT NULL,
    checked_by     VARCHAR,
    check_note     VARCHAR,
    CHECK (checked_by IS NULL OR (checked_by <> recorded_by AND check_note IS NOT NULL))
);

-- Post-Shock Period page: what each export control measure did to a named company, and what the
-- company itself has said about it. Edited and checked in the same way as the findings.
CREATE TABLE impact_records (
    record_id      VARCHAR PRIMARY KEY,
    position       INTEGER NOT NULL UNIQUE,
    segment        VARCHAR NOT NULL CHECK (segment IN
                     ('foundry', 'memory', 'processors', 'design', 'eda', 'equipment', 'materials',
                      'packaging', 'industry')),
    entity_id      VARCHAR REFERENCES entities (entity_id),
    dated_on       DATE NOT NULL,     -- effective date of a measure, publication date of a statement
    kind           VARCHAR NOT NULL CHECK (kind IN ('measure', 'statement')),
    direction      VARCHAR NOT NULL CHECK (direction IN
                     ('restriction', 'harm', 'adaptation', 'gain', 'no_effect', 'other_cause')),
    title_en       VARCHAR NOT NULL,
    summary        VARCHAR NOT NULL,
    quote_original VARCHAR NOT NULL,
    document_id    VARCHAR NOT NULL REFERENCES documents (document_id),
    locator        VARCHAR NOT NULL,
    page_url       VARCHAR NOT NULL CHECK (page_url LIKE 'http%'),
    recorded_by    VARCHAR NOT NULL,
    checked_by     VARCHAR,
    check_note     VARCHAR,
    CHECK ((kind = 'measure') = (direction = 'restriction')),
    CHECK (kind = 'statement' OR entity_id IS NOT NULL),
    CHECK (checked_by IS NULL OR (checked_by <> recorded_by AND check_note IS NOT NULL))
);

-- Passages about legacy and memory chips: official definitions, technology steps, what companies
-- say about Chinese suppliers, the limits they name, and why their results rose or fell.
CREATE TABLE chip_evidence (
    record_id      VARCHAR PRIMARY KEY,
    position       INTEGER NOT NULL UNIQUE,
    kind           VARCHAR NOT NULL CHECK (kind IN
                     ('definition', 'restriction', 'technology', 'domestic_supply', 'limit', 'cause')),
    segment        VARCHAR NOT NULL CHECK (segment IN ('legacy', 'memory', 'both')),
    entity_id      VARCHAR REFERENCES entities (entity_id),
    period         VARCHAR NOT NULL CHECK (regexp_full_match(period, '\d{4}(-\d{2}(-\d{2})?)?')),
    title_en       VARCHAR NOT NULL,
    summary        VARCHAR NOT NULL,
    quote_original VARCHAR NOT NULL,
    document_id    VARCHAR NOT NULL REFERENCES documents (document_id),
    locator        VARCHAR NOT NULL,
    page_url       VARCHAR NOT NULL CHECK (page_url LIKE 'http%'),
    recorded_by    VARCHAR NOT NULL,
    checked_by     VARCHAR,
    check_note     VARCHAR,
    CHECK (checked_by IS NULL OR (checked_by <> recorded_by AND check_note IS NOT NULL))
);

-- Case Studies page: dated passages on SMIC and YMTC. ``grade`` says who makes the statement:
-- a government, the company itself, a supplier or customer, or an independent body.

CREATE TABLE case_records (
    record_id      VARCHAR PRIMARY KEY,
    position       INTEGER NOT NULL UNIQUE,
    entity_id      VARCHAR NOT NULL REFERENCES entities (entity_id),
    kind           VARCHAR NOT NULL CHECK (kind IN
                     ('rule', 'response', 'technology', 'supplier', 'facility', 'cause', 'support')),
    grade          VARCHAR NOT NULL CHECK (grade IN ('official', 'company', 'partner', 'independent')),
    dated_on       VARCHAR NOT NULL CHECK (regexp_full_match(dated_on, '\d{4}(-\d{2}(-\d{2})?)?')),
    title_en       VARCHAR NOT NULL,
    summary        VARCHAR NOT NULL,
    quote_original VARCHAR NOT NULL,
    document_id    VARCHAR NOT NULL REFERENCES documents (document_id),
    locator        VARCHAR NOT NULL,
    page_url       VARCHAR NOT NULL CHECK (page_url LIKE 'http%'),
    recorded_by    VARCHAR NOT NULL,
    checked_by     VARCHAR,
    check_note     VARCHAR,
    CHECK (checked_by IS NULL OR (checked_by <> recorded_by AND check_note IS NOT NULL))
);

-- Policy & Progress page. These four tables are edited and checked in the same way: each row
-- cites an archived document and is published once someone else has checked it.

CREATE TABLE policies (
    policy_id            VARCHAR PRIMARY KEY,
    issued_on            DATE NOT NULL,
    published_on         DATE,
    level                VARCHAR NOT NULL CHECK (level IN ('central', 'municipal')),
    place                VARCHAR NOT NULL,
    category             VARCHAR NOT NULL CHECK (category IN
                           ('framework', 'five_year_plan', 'tax_and_duty', 'investment_fund', 'local_policy')),
    issuer               VARCHAR NOT NULL,
    title_en             VARCHAR NOT NULL,
    title_original       VARCHAR NOT NULL,
    document_number      VARCHAR,
    objectives           VARCHAR NOT NULL,
    segments             VARCHAR NOT NULL,
    financial_commitment VARCHAR NOT NULL,
    mechanism            VARCHAR NOT NULL,
    beneficiaries        VARCHAR NOT NULL,
    significance         VARCHAR NOT NULL,
    document_id          VARCHAR NOT NULL REFERENCES documents (document_id),
    locator              VARCHAR NOT NULL,
    page_url             VARCHAR NOT NULL CHECK (page_url LIKE 'http%'),
    source_note          VARCHAR,
    recorded_by          VARCHAR NOT NULL,
    checked_by           VARCHAR,
    check_note           VARCHAR,
    CHECK (checked_by IS NULL OR (checked_by <> recorded_by AND check_note IS NOT NULL))
);

-- One row per investment by one state-backed investor. The amount stays as printed. "counted"
-- is false where the money is already in another row, was never paid in cash, or left the firm.
CREATE TABLE investments (
    investment_id   VARCHAR PRIMARY KEY,
    investor_id     VARCHAR NOT NULL REFERENCES entities (entity_id),
    recipient       VARCHAR NOT NULL,
    group_id        VARCHAR REFERENCES entities (entity_id),
    segment         VARCHAR NOT NULL CHECK (segment IN
                      ('foundry', 'memory', 'equipment', 'materials', 'design', 'packaging')),
    city            VARCHAR,
    project         VARCHAR NOT NULL,
    form            VARCHAR NOT NULL CHECK (form IN
                      ('capital_contribution', 'share_subscription', 'share_purchase',
                       'convertible_securities', 'share_exchange', 'disposal')),
    amount_original VARCHAR,
    unit_original   VARCHAR,
    currency        VARCHAR CHECK (currency IN ('CNY', 'USD', 'HKD')),
    -- Used only when the source prints shares and a price but no total.
    shares_original VARCHAR,
    price_original  VARCHAR,
    agreed_on       VARCHAR,
    completed_on    VARCHAR,
    -- Used when a filing prints the payments of each year, for one investor or for several
    -- investors in the same recipient together: '2018: 565.0; 2019: 317.0'.
    paid_by_year    VARCHAR CHECK (regexp_full_match(paid_by_year,
                      '20\d\d: [\d,.]+(; 20\d\d: [\d,.]+)*')),
    stage           VARCHAR NOT NULL CHECK (stage IN ('agreed', 'part_paid', 'completed')),
    counted         BOOLEAN NOT NULL,
    overlap_note    VARCHAR,
    document_id     VARCHAR NOT NULL REFERENCES documents (document_id),
    locator         VARCHAR NOT NULL,
    quote_original  VARCHAR NOT NULL,
    notes           VARCHAR,
    recorded_by     VARCHAR NOT NULL,
    checked_by      VARCHAR,
    check_note      VARCHAR,
    CHECK ((amount_original IS NULL) = (unit_original IS NULL)),
    CHECK ((shares_original IS NULL) = (price_original IS NULL)),
    CHECK (amount_original IS NULL OR shares_original IS NULL),
    CHECK ((coalesce(amount_original, shares_original) IS NULL) = (currency IS NULL)),
    -- Only money documented as paid is counted. A commitment has its own row, not counted.
    CHECK (NOT counted OR (stage = 'completed' AND currency IS NOT NULL)),
    CHECK (counted OR overlap_note IS NOT NULL),
    CHECK (coalesce(agreed_on, completed_on) IS NOT NULL),
    CHECK (checked_by IS NULL OR (checked_by <> recorded_by AND check_note IS NOT NULL))
);

CREATE TABLE milestones (
    milestone_id   VARCHAR PRIMARY KEY,
    entity_id      VARCHAR NOT NULL REFERENCES entities (entity_id),
    segment        VARCHAR NOT NULL CHECK (segment IN
                     ('foundry', 'memory', 'equipment', 'materials', 'design', 'packaging')),
    period         VARCHAR NOT NULL,
    stage          VARCHAR NOT NULL CHECK (stage IN
                     ('founded', 'construction', 'verification', 'product_launch', 'commercial_production')),
    title_en       VARCHAR NOT NULL,
    document_id    VARCHAR NOT NULL REFERENCES documents (document_id),
    locator        VARCHAR NOT NULL,
    quote_original VARCHAR NOT NULL,
    notes          VARCHAR,
    recorded_by    VARCHAR NOT NULL,
    checked_by     VARCHAR,
    check_note     VARCHAR,
    CHECK (checked_by IS NULL OR (checked_by <> recorded_by AND check_note IS NOT NULL))
);

-- Policy to outcome. "evidence" lists the investment and milestone rows that support the link.
CREATE TABLE policy_links (
    link_id      VARCHAR PRIMARY KEY,
    position     INTEGER NOT NULL UNIQUE,
    policy_id    VARCHAR NOT NULL REFERENCES policies (policy_id),
    mechanism    VARCHAR NOT NULL,
    institution  VARCHAR NOT NULL,
    beneficiary  VARCHAR NOT NULL,
    project      VARCHAR NOT NULL,
    outcome      VARCHAR NOT NULL,
    funding_grade VARCHAR NOT NULL CHECK (funding_grade IN ('confirmed', 'contextual', 'not_shown')),
    outcome_grade VARCHAR NOT NULL CHECK (outcome_grade IN ('confirmed', 'contextual', 'not_shown')),
    reasoning    VARCHAR NOT NULL,
    evidence     VARCHAR,
    recorded_by  VARCHAR NOT NULL,
    checked_by   VARCHAR,
    check_note   VARCHAR,
    CHECK (checked_by IS NULL OR (checked_by <> recorded_by AND check_note IS NOT NULL))
);

-- Views

CREATE VIEW current_observations AS
SELECT o.*,
       d.source_id,
       s.tier AS source_tier,
       coalesce(v.status, 'unverified') AS verification_status
FROM observations o
JOIN documents d USING (document_id)
JOIN sources s USING (source_id)
LEFT JOIN (
    SELECT observation_id, status FROM verifications
    QUALIFY row_number() OVER (
        PARTITION BY observation_id ORDER BY checked_at DESC, verification_id DESC) = 1
) v USING (observation_id)
WHERE o.observation_id NOT IN (SELECT old_observation_id FROM revisions);

CREATE VIEW publishable_observations AS
SELECT * FROM current_observations
WHERE verification_status IN ('source_checked', 'corroborated');
