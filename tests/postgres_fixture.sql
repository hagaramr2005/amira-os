-- Fictional fixture for a fresh disposable local cluster.
CREATE ROLE amira_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE ROLE amira_migrator LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE ROLE amira_writer LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE DATABASE amira_training_restore_test;
CREATE DATABASE amira_local_target;
\connect amira_local_target
CREATE SCHEMA amira_clean AUTHORIZATION amira_migrator;
CREATE SCHEMA amira_audit AUTHORIZATION amira_migrator;
\connect amira_training_restore_test
REVOKE TEMP ON DATABASE amira_training_restore_test FROM PUBLIC;
CREATE TABLE categories(id int PRIMARY KEY,name text);
CREATE TABLE branches(id int PRIMARY KEY,name text);
CREATE TABLE sales_people(id int PRIMARY KEY,name text);
CREATE TABLE products(id int PRIMARY KEY,sku text,name text,sale_price numeric,cost_price numeric,category_id int REFERENCES categories);
CREATE TABLE invoices(id int PRIMARY KEY,number text,created_at timestamptz,total numeric,paid_amount numeric,customer_id int,sales_person_id int REFERENCES sales_people,branch_id int REFERENCES branches,status text,is_draft boolean);
CREATE TABLE invoice_items(id int PRIMARY KEY,invoice_id int REFERENCES invoices,product_id int REFERENCES products,product_name text,manual_product boolean,quantity numeric,unit_sale_price numeric,unit_cost_price numeric,line_total numeric);
CREATE TABLE payments(id int PRIMARY KEY,invoice_id int REFERENCES invoices,amount numeric);
CREATE TABLE refunds(id int PRIMARY KEY,invoice_id int REFERENCES invoices,amount numeric);
CREATE TABLE inventory_stocks(id int PRIMARY KEY,product_id int REFERENCES products,quantity numeric,reserved_quantity numeric);
INSERT INTO categories VALUES (1,'هدايا');
INSERT INTO branches VALUES (1,'فرع اصطناعي');
INSERT INTO sales_people VALUES (1,'موظف اصطناعي');
INSERT INTO products VALUES (1,'SYN-1','دبدوب وردي',100,40,1);
INSERT INTO invoices VALUES (1,'SYN-1','2026-09-01T11:00:00+03:00',100,90,1,1,1,'DELIVERED',false);
INSERT INTO invoice_items VALUES (1,1,NULL,'دبدوب وردى',false,1,100,40,100);
INSERT INTO payments VALUES (1,1,90);
INSERT INTO inventory_stocks VALUES (1,1,9,1);
