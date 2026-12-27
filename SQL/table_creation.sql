CREATE TABLE customers (
    customer_id        VARCHAR(10) PRIMARY KEY,
    customer_name      VARCHAR(60),
    email              VARCHAR(80),
    phone              VARCHAR(10),
    city               VARCHAR(30),
    state              CHAR(2),
    pincode            CHAR(6),
    signup_date        DATE,
    customer_segment   VARCHAR(15),
    is_prime_member    BOOLEAN,
    lifetime_orders    INTEGER,
    avg_rating_given   NUMERIC(3,2)
);

CREATE TABLE product_catalog (
    product_id         VARCHAR(10) PRIMARY KEY,
    product_name       VARCHAR(80),
    category           VARCHAR(30),
    sub_category       VARCHAR(30),
    is_fragile         BOOLEAN,
    is_hazmat          BOOLEAN,
    requires_cold_chain BOOLEAN,
    stock_qty          INTEGER,
    avg_rating         NUMERIC(3,2),
    tags               VARCHAR(100),
    launch_date        DATE,
    weight_kg          NUMERIC(10,2),
    battery_included   BOOLEAN,
    price_currency     CHAR(3),
    price_amount       NUMERIC(12,2),
    length_cm          NUMERIC(8,1),
    width_cm           NUMERIC(8,1),
    height_cm          NUMERIC(8,1)
);

CREATE TABLE fleet_vehicles (
    vehicle_id         VARCHAR(10) PRIMARY KEY,
    vehicle_type       VARCHAR(15),
    model_name         VARCHAR(30),
    capacity_kg        NUMERIC(10,1),
    max_range_km       NUMERIC(8,1),
    avg_speed_kmph     INTEGER,
    hub_code           VARCHAR(10),
    purchase_date      DATE,
    odometer_km        NUMERIC(10,1),
    fleet_status       VARCHAR(15),
    driver_id          VARCHAR(10),
    battery_capacity_wh NUMERIC(8,1),
    last_service_date  DATE,
    insurance_expiry   DATE,
    ownership          VARCHAR(20)
);

CREATE TABLE orders (
    order_id           VARCHAR(10) PRIMARY KEY,
    customer_id        VARCHAR(10),
    product_id         VARCHAR(10),
    quantity           INTEGER,
    order_date         TIMESTAMP,
    origin_hub         VARCHAR(10),
    origin_city        VARCHAR(30),
    destination_city   VARCHAR(30),
    destination_state  CHAR(2),
    destination_pincode CHAR(6),
    destination_lat    NUMERIC(9,6),
    destination_lon    NUMERIC(9,6),
    distance_km        NUMERIC(8,2),
    package_weight     NUMERIC(10,2),
    is_fragile         BOOLEAN,
    is_hazmat          BOOLEAN,
    cold_chain_required BOOLEAN,
    delivery_priority  VARCHAR(15),
    payment_mode       VARCHAR(15),
    order_value_inr    NUMERIC(12,2),
    weather_condition_at_dest VARCHAR(20),
    assigned_vehicle_id VARCHAR(10),
    promised_eta_hours NUMERIC(8,2),
    actual_delivery_hours NUMERIC(8,2),
    delivery_cost_inr  NUMERIC(12,2),
    transport_mode     VARCHAR(15),
    order_status       VARCHAR(15),
    length_cm          NUMERIC(8,1),
    width_cm           NUMERIC(8,1),
    height_cm          NUMERIC(8,1)
);

CREATE TABLE delivery_logs (
    log_id             VARCHAR(15) PRIMARY KEY,
    order_id           VARCHAR(10),
    event_seq          SMALLINT,
    event_type         VARCHAR(20),
    event_timestamp    TIMESTAMP,
    hub_code           VARCHAR(10),
    vehicle_id         VARCHAR(10),
    scanned_by_emp     VARCHAR(10),
    location_city      VARCHAR(30),
    remarks            VARCHAR(100),
    exception_code     VARCHAR(10)
);

CREATE TABLE drone_telemetry (
    flight_id          VARCHAR(15) PRIMARY KEY,
    drone_id           VARCHAR(10),
    flight_timestamp   TIMESTAMP,
    flight_duration_min NUMERIC(8,2),
    cumulative_flight_hours NUMERIC(10,2),
    battery_cycles     INTEGER,
    battery_start_pct  NUMERIC(6,2),
    battery_end_pct    NUMERIC(6,2),
    battery_health_pct NUMERIC(6,2),
    motor_temp_c       NUMERIC(6,2),
    vibration_rms      NUMERIC(8,3),
    payload_kg         NUMERIC(6,2),
    max_altitude_m     NUMERIC(8,2),
    wind_speed_kmph    NUMERIC(6,2),
    gps_signal_quality VARCHAR(10),
    rotor_rpm_avg      NUMERIC(8,2),
    error_codes        VARCHAR(40),
    route_deviation_m  NUMERIC(8,2),
    maintenance_required BOOLEAN
);

CREATE TABLE maintenance_history (
    work_order_id      VARCHAR(12) PRIMARY KEY,
    vehicle_id         VARCHAR(10),
    service_date       DATE,
    service_type       VARCHAR(30),
    parts_replaced     VARCHAR(30),
    labour_hours       NUMERIC(6,1),
    cost_inr           NUMERIC(12,2),
    downtime_hours     NUMERIC(6,1),
    failure_reported   BOOLEAN,
    technician_id      VARCHAR(10)
);

CREATE TABLE customer_reviews (
review_id          VARCHAR(12) PRIMARY KEY,
order_id           VARCHAR(10),
product_id         VARCHAR(10),
customer_id        VARCHAR(10),
rating             SMALLINT CHECK (rating BETWEEN 1 AND 5),
review_title       VARCHAR(50),
review_text        TEXT,
review_date        TIMESTAMP,
verified_purchase  BOOLEAN,
helpful_votes      INTEGER,
delivery_mode_experienced VARCHAR(15),
sentiment_label    VARCHAR(5),
  sentiment_source   VARCHAR(10)
);

CREATE TABLE gps_routes (
route_id           VARCHAR(10) PRIMARY KEY,
vehicle_id         VARCHAR(10),
vehicle_type       VARCHAR(15),
route_date         DATE,
planned_distance_km NUMERIC(8,2),
actual_distance_km NUMERIC(8,2),
planned_duration_min NUMERIC(8,1),
actual_duration_min NUMERIC(8,1),
stops_planned      SMALLINT,
stops_completed    SMALLINT,
fuel_or_energy_used NUMERIC(10,2),
driver_id          VARCHAR(10),
fuel_or_energy_unit VARCHAR(3)
);

CREATE TABLE route_orders (
route_id           VARCHAR(10),
order_id           VARCHAR(10),
PRIMARY KEY (route_id, order_id)
);

CREATE TABLE route_waypoints (
route_id           VARCHAR(10),
seq                SMALLINT,
lat                NUMERIC(9,6),
lon                NUMERIC(9,6),
ts                 TIMESTAMP,
speed_kmph         NUMERIC(6,1),
PRIMARY KEY (route_id, seq)
);

CREATE TABLE traffic_data (
record_date        DATE,
hour_of_day        SMALLINT,
city               VARCHAR(30),
corridor           VARCHAR(30),
congestion_index   NUMERIC(4,3),
avg_speed_kmph     NUMERIC(6,1),
incident_reported  BOOLEAN,
road_closure       BOOLEAN,
PRIMARY KEY (record_date, hour_of_day, city, corridor)
);

CREATE TABLE weather_data (
weather_date       DATE,
city               VARCHAR(30),
temp_c             NUMERIC(5,1),
humidity_pct       NUMERIC(5,1),
precipitation_mm   NUMERIC(6,1),
wind_speed_kmph    NUMERIC(6,1),
visibility_km      NUMERIC(6,1),
condition          VARCHAR(20),
storm_alert        BOOLEAN,
PRIMARY KEY (weather_date, city)
);