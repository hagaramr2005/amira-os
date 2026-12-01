-- Operator only. Run on the authorized source as its grant administrator.
-- Do not run if amira_reader has inherited/table-wide privileges. Review those separately.
BEGIN;
DO $$
BEGIN
    IF current_database() NOT IN ('amira_training_lab', 'amira_training_restore_test') THEN
        RAISE EXCEPTION 'Run this grant script on the approved AMIRA source, not the results database';
    END IF;
END
$$;
GRANT USAGE ON SCHEMA public TO amira_reader;
GRANT SELECT (id,sku,name,sale_price,cost_price,category_id) ON public.products TO amira_reader;
GRANT SELECT (id,name) ON public.categories TO amira_reader;
GRANT SELECT (id,number,created_at,total,paid_amount,customer_id,sales_person_id,branch_id,status,is_draft) ON public.invoices TO amira_reader;
GRANT SELECT (id) ON public.sales_people TO amira_reader;
GRANT SELECT (id,name) ON public.branches TO amira_reader;
GRANT SELECT (id,invoice_id,product_id,product_name,manual_product,quantity,unit_sale_price,unit_cost_price,line_total) ON public.invoice_items TO amira_reader;
GRANT SELECT (id,invoice_id,amount) ON public.payments,public.refunds TO amira_reader;
GRANT SELECT (id,product_id,quantity,reserved_quantity) ON public.inventory_stocks TO amira_reader;
COMMIT;
