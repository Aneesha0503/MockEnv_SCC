-- Run on verified mock PostgreSQL after migration 001+002 and seed.
-- Every row returned by a violation SELECT is a test failure.
SELECT 'invoice_total' AS violation,i.id FROM erp.invoices i
LEFT JOIN erp.invoice_lines l ON l.invoice_id=i.id GROUP BY i.id,i.total
HAVING i.total<>COALESCE(SUM(l.line_total),0) OR COUNT(l.id)=0;
SELECT 'wrong_po' AS violation,l.id FROM erp.invoice_lines l JOIN erp.invoices i ON i.id=l.invoice_id JOIN erp.po_lines p ON p.id=l.po_line_id WHERE p.po_id<>i.po_id;
SELECT 'po_contract_context' AS violation,p.id FROM erp.purchase_orders p JOIN clm.contract_versions v ON v.id=p.cited_version_id JOIN clm.contracts c ON c.id=v.contract_id WHERE c.supplier_id<>p.supplier_id OR c.plant_id<>p.plant_id;
SELECT 'receipt_qty_or_date' AS violation,q.id FROM qms.inspections q JOIN erp.receipts r ON r.id=q.receipt_id WHERE q.inspected_quantity<>r.quantity OR q.inspected_on<r.received_on;
SELECT 'replacement_overfill' AS violation,rr.id FROM qms.replacement_requests rr JOIN qms.replacement_receipts l ON l.request_id=rr.id JOIN qms.inspections q ON q.receipt_id=l.receipt_id GROUP BY rr.id,rr.requested_quantity HAVING SUM(q.accepted_quantity)>rr.requested_quantity;
SELECT 'payment_overapplication' AS violation,p.id FROM erp.payments p JOIN erp.payment_applications a ON a.payment_id=p.id GROUP BY p.id,p.amount HAVING SUM(a.amount)>p.amount;
SELECT 'payment_context' AS violation,a.id FROM erp.payment_applications a JOIN erp.payments p ON p.id=a.payment_id JOIN erp.invoices i ON i.id=a.invoice_id JOIN erp.purchase_orders o ON o.id=i.po_id WHERE p.supplier_id<>o.supplier_id OR a.applied_on<p.paid_on OR a.applied_on<i.invoice_on;
