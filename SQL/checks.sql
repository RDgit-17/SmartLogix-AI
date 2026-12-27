SELECT COUNT(*) FROM pg_constraint WHERE contype = 'f';

SELECT c.customer_segment, COUNT(*) AS orders, ROUND(AVG(o.delivery_cost_inr), 2) AS avg_cost
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
GROUP BY c.customer_segment;