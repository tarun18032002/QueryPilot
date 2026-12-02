# Table: InvoiceLine

## Purpose
Stores individual items purchased on an invoice. Each row connects one invoice to one track and records quantity and unit price.

## Key columns
| Column | Meaning |
|---|---|
| `InvoiceLineId` | Primary key identifying the invoice line |
| `InvoiceId` | Foreign key to `Invoice.InvoiceId` |
| `TrackId` | Foreign key to `Track.TrackId` |
| `UnitPrice` | Unit price charged for the track |
| `Quantity` | Number of units purchased |

## Relationships
- Many-to-one: `InvoiceLine.InvoiceId` → `Invoice.InvoiceId`
- Many-to-one: `InvoiceLine.TrackId` → `Track.TrackId`

## Typical questions
- Which tracks were purchased on an invoice?
- Which tracks sell the most units?
- How much revenue came from a track, genre, or artist?
- What items did a customer purchase?

## Revenue calculation
For line-item revenue, calculate `UnitPrice * Quantity`, then aggregate.

```sql
SELECT SUM(il."UnitPrice" * il."Quantity") AS line_revenue
FROM "InvoiceLine" il;
```

## Join example: purchased tracks
```sql
SELECT i."InvoiceId", t."Name" AS track_name,
       il."Quantity", il."UnitPrice"
FROM "InvoiceLine" il
JOIN "Invoice" i ON i."InvoiceId" = il."InvoiceId"
JOIN "Track" t ON t."TrackId" = il."TrackId";
```

## Query guidance
This table is the correct source for item-level purchase analysis. Use `Invoice.Total` for invoice-level totals and `InvoiceLine` for track-level sales.
