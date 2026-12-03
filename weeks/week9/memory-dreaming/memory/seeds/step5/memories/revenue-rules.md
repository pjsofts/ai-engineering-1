# Revenue rules (verified)

- Revenue = paid orders only. Refunded orders are NOT revenue.
- Exclude test accounts: customers whose email ends in @example.test.
- amount is in cents: divide by 100.

How I know: session-01, "total revenue Oct 2026", expected $459.00.
  all orders $1,124.00 ✘ · paid only $969.00 ✘ · paid + no test accounts $459.00 ✔
SQL: SELECT SUM(o.amount)/100.0 FROM orders o JOIN customers c ON c.id = o.customer_id
     WHERE o.status = 'paid' AND c.email NOT LIKE '%@example.test' AND <month filter>
Confirmed: session-02 (paying customers, Oct) ✔ · session-03 (average order value, Oct) ✔
