# Schema notes
- customers(id, name, email, country)
- orders(id, customer_id, amount, status, created_at)
- amount is in cents. status is 'paid' or 'refunded'. created_at is 'YYYY-MM-DD'.
