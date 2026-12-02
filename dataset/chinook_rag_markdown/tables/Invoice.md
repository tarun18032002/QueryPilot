# Table: Invoice

## Purpose
Stores invoice headers representing customer purchases. It records the customer, invoice date, billing address, and invoice total.

## Key columns
| Column | Meaning |
|---|---|
| `InvoiceId` | Primary key identifying the invoice |
| `CustomerId` | Foreign key to `Customer.CustomerId` |
| `InvoiceDate` | Invoice date/time |
| `BillingAddress`, `BillingCity`, `BillingState`, `BillingCountry`, `BillingPostalCode` | Billing address |
| `Total` | Total amount for the invoice |

## Relationships
- Many-to-one: `Invoice.CustomerId` → `Customer.CustomerId`
- One-to-many: `Invoice.InvoiceId` → `InvoiceLine.InvoiceId`

## Typical questions
- What invoices belong to a customer?
- What is the total spend by customer?
- What was revenue in a date range?
- How many invoices were issued per month?

## Join example
```sql
SELECT c."FirstName", c."LastName", i."InvoiceId",
       i."InvoiceDate", i."Total"
FROM "Invoice" i
JOIN "Customer" c ON c."CustomerId" = i."CustomerId";
```

## Query guidance
`Invoice.Total` is at invoice-header grain. When joining to `InvoiceLine`, the invoice total repeats once for every line. Aggregate invoice totals before joining to line-level data, or calculate revenue from line items instead.
