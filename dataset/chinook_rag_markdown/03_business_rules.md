# Chinook Business Rules and Query Interpretation

## Catalogue
- An artist is connected to albums through `Album.ArtistId`.
- Tracks belong to albums through `Track.AlbumId`.
- Genre and media type labels are looked up through `Track.GenreId` and `Track.MediaTypeId`.
- A track may have nullable foreign-key values in some schema variants; use `LEFT JOIN` when preserving tracks with missing optional classifications matters.

## Playlists
- Playlist membership is stored in `PlaylistTrack`.
- A track can occur in more than one playlist.
- A playlist can contain many tracks.
- Use `COUNT(*)` over `PlaylistTrack` to count memberships, not unique tracks across all playlists.

## Customers and employees
- `Customer.SupportRepId` links a customer to an employee who supports them.
- `Employee.ReportsTo` links an employee to their manager in the same `Employee` table.
- Address fields are descriptive customer or employee contact data; they are not necessarily normalized into separate address tables.

## Invoices and revenue
- `Invoice` is the invoice header and includes customer, date, billing address fields, and total.
- `InvoiceLine` contains the individual purchased tracks, quantity, and unit price.
- For revenue by invoice, use `Invoice.Total` once per invoice.
- For revenue reconstructed from line items, use `SUM(InvoiceLine.UnitPrice * InvoiceLine.Quantity)`.
- In snake_case PostgreSQL schemas, that line-item revenue formula is `SUM(invoice_line.unit_price * invoice_line.quantity)`.
- “Tracks sold” / “units sold” means `SUM(InvoiceLine.Quantity)` (or `SUM(invoice_line.quantity)`), not `COUNT(*)` of invoice lines.
- Do not add both invoice totals and line totals together; they represent the same sale at different levels.
- When grouping sales by customer, join `Customer` to `Invoice`.
- When grouping sales by track, join `Invoice` → `InvoiceLine` → `Track`.
- When grouping sales by artist, join `Artist` → `Album` → `Track` → `InvoiceLine`.

## Date filtering
- Use a half-open date interval for timestamp/date ranges: `date_column >= start_date AND date_column < end_date`.
- For a calendar year, use January 1 inclusive and the following January 1 exclusive.
- Confirm the actual type of `InvoiceDate` before applying date functions.

## NULL handling
- A `NULL` foreign key means the relationship is not recorded; it is not the same as an empty string or zero.
- Use `IS NULL` or `IS NOT NULL`, not `= NULL`.
- `COUNT(column)` ignores NULL values; `COUNT(*)` counts rows.

## Currency
- Invoice and line-item monetary fields are stored as numeric values in the database. Do not assume a currency symbol or convert currencies unless the application defines a currency.
- Format currency only for presentation; preserve numeric values for calculations.

## Accuracy
- Do not invent missing customer, artist, track, or sales facts.
- For exact counts, rankings, and totals, query the database.
- If a user asks an ambiguous question such as “best artist,” clarify or define the metric (most tracks sold, highest revenue, most albums, etc.).
