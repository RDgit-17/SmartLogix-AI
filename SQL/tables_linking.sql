BEGIN;

UPDATE orders SET product_id = NULL
WHERE product_id IS NOT NULL AND product_id NOT IN (SELECT product_id FROM product_catalog);

UPDATE maintenance_history SET vehicle_id = NULL
WHERE vehicle_id IS NOT NULL AND vehicle_id NOT IN (SELECT vehicle_id FROM fleet_vehicles);

ALTER TABLE orders              ADD FOREIGN KEY (customer_id)         REFERENCES customers(customer_id);
ALTER TABLE orders              ADD FOREIGN KEY (product_id)          REFERENCES product_catalog(product_id);
ALTER TABLE orders              ADD FOREIGN KEY (assigned_vehicle_id) REFERENCES fleet_vehicles(vehicle_id);
ALTER TABLE delivery_logs       ADD FOREIGN KEY (order_id)            REFERENCES orders(order_id);
ALTER TABLE delivery_logs       ADD FOREIGN KEY (vehicle_id)          REFERENCES fleet_vehicles(vehicle_id);
ALTER TABLE drone_telemetry     ADD FOREIGN KEY (drone_id)            REFERENCES fleet_vehicles(vehicle_id);
ALTER TABLE maintenance_history ADD FOREIGN KEY (vehicle_id)          REFERENCES fleet_vehicles(vehicle_id);
ALTER TABLE customer_reviews    ADD FOREIGN KEY (order_id)            REFERENCES orders(order_id);
ALTER TABLE customer_reviews    ADD FOREIGN KEY (product_id)          REFERENCES product_catalog(product_id);
ALTER TABLE customer_reviews    ADD FOREIGN KEY (customer_id)         REFERENCES customers(customer_id);
ALTER TABLE gps_routes          ADD FOREIGN KEY (vehicle_id)          REFERENCES fleet_vehicles(vehicle_id);
ALTER TABLE route_orders        ADD FOREIGN KEY (route_id)            REFERENCES gps_routes(route_id);
ALTER TABLE route_orders        ADD FOREIGN KEY (order_id)            REFERENCES orders(order_id);
ALTER TABLE route_waypoints     ADD FOREIGN KEY (route_id)            REFERENCES gps_routes(route_id);

COMMIT;