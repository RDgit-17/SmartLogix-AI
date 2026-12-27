SELECT 'customers' AS tbl, COUNT(*) FROM customers UNION ALL
SELECT 'product_catalog', COUNT(*) FROM product_catalog UNION ALL
SELECT 'fleet_vehicles', COUNT(*) FROM fleet_vehicles UNION ALL
SELECT 'orders', COUNT(*) FROM orders UNION ALL
SELECT 'delivery_logs', COUNT(*) FROM delivery_logs UNION ALL
SELECT 'drone_telemetry', COUNT(*) FROM drone_telemetry UNION ALL
SELECT 'maintenance_history', COUNT(*) FROM maintenance_history UNION ALL
SELECT 'customer_reviews', COUNT(*) FROM customer_reviews UNION ALL
SELECT 'gps_routes', COUNT(*) FROM gps_routes UNION ALL
SELECT 'route_orders', COUNT(*) FROM route_orders UNION ALL
SELECT 'route_waypoints', COUNT(*) FROM route_waypoints UNION ALL
SELECT 'traffic_data', COUNT(*) FROM traffic_data UNION ALL
SELECT 'weather_data', COUNT(*) FROM weather_data;