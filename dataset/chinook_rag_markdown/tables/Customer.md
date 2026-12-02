# Table: Customer

## Purpose
Stores customer identity and contact/billing information. A customer can have multiple invoices and may be assigned a support representative.

## Key columns
| Column | Meaning |
|---|---|
| `CustomerId` | Primary key identifying the customer |
| `FirstName`, `LastName` | Customer name |
| `Company` | Company, when supplied |
| `Address`, `City`, `State`, `Country`, `PostalCode` | Address information |
| `Phone`, `Fax`, `Email` | Contact information |
| `SupportRepId` | Foreign key to `Employee.EmployeeId` |

## Relationships
- Many-to-one: `Customer.SupportRepId` → `Employee.EmployeeId`
- One-to-many: `Customer.CustomerId` → `Invoice.CustomerId`

## Typical questions
- Find a customer by name, ID, or email.
- Which invoices belong to a customer?
- Which employee supports a customer?
- Which customers have no purchases?

## Join example: customer and support representative
```sql
SELECT c."FirstName", c."LastName", e."FirstName" AS rep_first_name,
       e."LastName" AS rep_last_name
FROM "Customer" c
LEFT JOIN "Employee" e ON e."EmployeeId" = c."SupportRepId";
```

## Query guidance
Use `LEFT JOIN` for optional support representative data or when preserving customers without invoices.
