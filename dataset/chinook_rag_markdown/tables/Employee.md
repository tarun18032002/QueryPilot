# Table: Employee

## Purpose
Stores employee details and an internal reporting hierarchy. Employees may be assigned as customer support representatives.

## Key columns
| Column | Meaning |
|---|---|
| `EmployeeId` | Primary key identifying the employee |
| `LastName`, `FirstName` | Employee name |
| `Title` | Job title |
| `ReportsTo` | Self-referencing foreign key to `Employee.EmployeeId` |
| `BirthDate`, `HireDate` | Employee dates |
| `Address`, `City`, `State`, `Country`, `PostalCode` | Address information |
| `Phone`, `Fax`, `Email` | Contact information |

## Relationships
- Self-reference: `Employee.ReportsTo` → `Employee.EmployeeId`
- One-to-many: `Employee.EmployeeId` → `Customer.SupportRepId`

## Typical questions
- List employees and job titles.
- Find an employee's manager.
- Find customers assigned to an employee.
- Count customers supported by each employee.

## Join example: employee and manager
```sql
SELECT e."FirstName" AS employee_first_name,
       e."LastName" AS employee_last_name,
       m."FirstName" AS manager_first_name,
       m."LastName" AS manager_last_name
FROM "Employee" e
LEFT JOIN "Employee" m ON m."EmployeeId" = e."ReportsTo";
```
