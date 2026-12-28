SELECT 'credit_overapplication' AS violation,c.id FROM erp.credit_notes c JOIN erp.credit_applications a ON a.credit_id=c.id GROUP BY c.id,c.amount HAVING SUM(a.amount)>c.amount;
SELECT 'credit_wrong_supplier' AS violation,a.id FROM erp.credit_applications a JOIN erp.credit_notes c ON c.id=a.credit_id JOIN erp.invoices i ON i.id=a.invoice_id JOIN erp.purchase_orders p ON p.id=i.po_id WHERE c.supplier_id<>p.supplier_id OR a.applied_on<c.issued_on;
SELECT 'settlement_overissue' AS violation,s.id FROM erp.settlement_agreements s JOIN erp.credit_notes c ON c.settlement_id=s.id GROUP BY s.id,s.agreed_amount HAVING SUM(c.amount)>s.agreed_amount;
SELECT 'claim_overagreement' AS violation,c.id FROM erp.claims c JOIN erp.settlement_agreements s ON s.claim_id=c.id GROUP BY c.id,c.approved_amount HAVING c.approved_amount IS NULL OR SUM(s.agreed_amount)>c.approved_amount;
WITH a AS (SELECT invoice_id,amount FROM erp.payment_applications UNION ALL SELECT invoice_id,amount FROM erp.credit_applications)
SELECT 'invoice_overapplication' AS violation,i.id FROM erp.invoices i JOIN a ON a.invoice_id=i.id GROUP BY i.id,i.total HAVING SUM(a.amount)>i.total;
