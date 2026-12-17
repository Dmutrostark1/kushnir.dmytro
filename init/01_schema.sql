
-- Курсова робота: БД «Моделі та базові характеристики мікропроцесорів»
-- СУБД: PostgreSQL 16


DROP TABLE IF EXISTS processor_sources CASCADE;
DROP TABLE IF EXISTS processors CASCADE;
DROP TABLE IF EXISTS sources CASCADE;
DROP TABLE IF EXISTS microarchitectures CASCADE;
DROP TABLE IF EXISTS sockets CASCADE;
DROP TABLE IF EXISTS manufacturers CASCADE;

-- Виробники
CREATE TABLE manufacturers (
    id      SMALLINT PRIMARY KEY,
    name    VARCHAR(50) NOT NULL UNIQUE,
    country VARCHAR(50) NOT NULL,
    website VARCHAR(100)
);

-- Сокети (рознімі під процесор)
CREATE TABLE sockets (
    id              SMALLINT PRIMARY KEY,
    name            VARCHAR(20) NOT NULL UNIQUE,
    socket_type     VARCHAR(10) NOT NULL CHECK (socket_type IN ('LGA', 'PGA')),
    manufacturer_id SMALLINT NOT NULL REFERENCES manufacturers(id)
);

-- Мікроархітектури
CREATE TABLE microarchitectures (
    id              SMALLINT PRIMARY KEY,
    name            VARCHAR(40) NOT NULL UNIQUE,
    manufacturer_id SMALLINT NOT NULL REFERENCES manufacturers(id),
    lithography     VARCHAR(30) NOT NULL   -- техпроцес
);

-- Джерела інформації (сайти)
CREATE TABLE sources (
    id   SMALLINT PRIMARY KEY,
    name VARCHAR(60) NOT NULL UNIQUE,
    url  VARCHAR(300) NOT NULL
);

-- Процесори
CREATE TABLE processors (
    id               SERIAL PRIMARY KEY,
    model            VARCHAR(40) NOT NULL UNIQUE,
    series           VARCHAR(20) NOT NULL,
    manufacturer_id  SMALLINT NOT NULL REFERENCES manufacturers(id),
    architecture_id  SMALLINT NOT NULL REFERENCES microarchitectures(id),
    socket_id        SMALLINT NOT NULL REFERENCES sockets(id),
    cores_total      SMALLINT NOT NULL CHECK (cores_total > 0),
    p_cores          SMALLINT NOT NULL CHECK (p_cores > 0),
    e_cores          SMALLINT NOT NULL DEFAULT 0 CHECK (e_cores >= 0),
    threads          SMALLINT NOT NULL CHECK (threads >= cores_total),
    base_clock_ghz   NUMERIC(3,2) NOT NULL CHECK (base_clock_ghz > 0),
    boost_clock_ghz  NUMERIC(3,2) NOT NULL,
    l3_cache_mb      SMALLINT NOT NULL CHECK (l3_cache_mb > 0),
    tdp_w            SMALLINT NOT NULL CHECK (tdp_w > 0),
    max_power_w      SMALLINT,
    memory_type      VARCHAR(15) NOT NULL,
    memory_speed_mts SMALLINT NOT NULL,
    pcie_version     NUMERIC(2,1) NOT NULL,
    has_igpu         BOOLEAN NOT NULL,
    release_date     DATE NOT NULL,
    launch_price_usd NUMERIC(7,2) NOT NULL CHECK (launch_price_usd > 0),
    CONSTRAINT chk_cores_sum CHECK (cores_total = p_cores + e_cores),
    CONSTRAINT chk_clock     CHECK (boost_clock_ghz >= base_clock_ghz)
);

-- Зв'язок «багато до багатьох»: процесор <-> джерело
CREATE TABLE processor_sources (
    processor_id INT      NOT NULL REFERENCES processors(id) ON DELETE CASCADE,
    source_id    SMALLINT NOT NULL REFERENCES sources(id)    ON DELETE CASCADE,
    PRIMARY KEY (processor_id, source_id)
);

-- Індекси для пришвидшення фільтрації
CREATE INDEX idx_proc_manufacturer ON processors(manufacturer_id);
CREATE INDEX idx_proc_socket       ON processors(socket_id);
CREATE INDEX idx_proc_cores        ON processors(cores_total);
CREATE INDEX idx_proc_tdp          ON processors(tdp_w);
CREATE INDEX idx_proc_release      ON processors(release_date);
