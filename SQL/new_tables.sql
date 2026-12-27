CREATE TABLE IF NOT EXISTS drone_damage_logs (
    log_id SERIAL PRIMARY KEY,
    drone_id TEXT,
    image_name TEXT,
    s3_path TEXT,
    damage_class TEXT,
    confidence NUMERIC(5,2),
    detected_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS refund_requests (
    refund_id SERIAL PRIMARY KEY,
    order_id TEXT,
    customer_id TEXT,
    reason TEXT,
    status TEXT DEFAULT 'Requested',
    created_at TIMESTAMP DEFAULT NOW()
);

SELECT * FROM refund_requests;

SELECT * FROM drone_damage_logs;