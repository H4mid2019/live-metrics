-- Schema bootstrap, run automatically by the TimescaleDB container on first start.
-- The app also calls Database.ensure_schema() so it works without Docker too.

CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TABLE IF NOT EXISTS trades (
    ts             timestamptz      NOT NULL,
    symbol         text             NOT NULL,
    price          double precision NOT NULL,
    qty            double precision NOT NULL,
    trade_id       bigint           NOT NULL,
    is_buyer_maker boolean          NOT NULL
);
SELECT create_hypertable('trades', 'ts', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS trades_symbol_ts ON trades (symbol, ts DESC);

CREATE TABLE IF NOT EXISTS candles (
    symbol      text             NOT NULL,
    bucket      timestamptz      NOT NULL,
    open        double precision NOT NULL,
    high        double precision NOT NULL,
    low         double precision NOT NULL,
    close       double precision NOT NULL,
    volume      double precision NOT NULL,
    trades      integer          NOT NULL,
    vwap        double precision NOT NULL,
    buy_volume  double precision NOT NULL DEFAULT 0,
    sell_volume double precision NOT NULL DEFAULT 0,
    PRIMARY KEY (symbol, bucket)
);
SELECT create_hypertable('candles', 'bucket', if_not_exists => TRUE);
