# Chinook Relationships and Join Guide

## Catalogue relationships

### Artist → Album
One artist can have many albums. Each album references one artist.

```sql
SELECT ar."Name" AS artist_name, al."Title" AS album_title
FROM "Artist" AS ar
JOIN "Album" AS al ON al."ArtistId" = ar."ArtistId";
```

### Album → Track
One album can contain many tracks. Each track references an album.

```sql
SELECT al."Title" AS album_title, t."Name" AS track_name
FROM "Album" AS al
JOIN "Track" AS t ON t."AlbumId" = al."AlbumId";
```

### Track → Genre and MediaType
A track may reference a genre and a media type. These are lookup tables that provide readable labels for IDs.

```sql
SELECT t."Name" AS track_name,
       g."Name" AS genre_name,
       m."Name" AS media_type
FROM "Track" AS t
LEFT JOIN "Genre" AS g ON g."GenreId" = t."GenreId"
LEFT JOIN "MediaType" AS m ON m."MediaTypeId" = t."MediaTypeId";
```

## Playlist relationship

`Playlist` and `Track` are many-to-many. `PlaylistTrack` is the bridge:
- One playlist can contain many tracks.
- One track can appear in many playlists.

```sql
SELECT p."Name" AS playlist_name, t."Name" AS track_name
FROM "Playlist" AS p
JOIN "PlaylistTrack" AS pt ON pt."PlaylistId" = p."PlaylistId"
JOIN "Track" AS t ON t."TrackId" = pt."TrackId";
```

Do not join `Playlist` directly to `Track`; use `PlaylistTrack`.

## Customer and employee relationship

`Customer.SupportRepId` identifies the employee assigned to support that customer.

```sql
SELECT c."FirstName", c."LastName",
       e."FirstName" AS support_rep_first_name,
       e."LastName" AS support_rep_last_name
FROM "Customer" AS c
LEFT JOIN "Employee" AS e
  ON e."EmployeeId" = c."SupportRepId";
```

`Employee.ReportsTo` is a self-referencing relationship. It identifies the employee's manager.

```sql
SELECT employee."FirstName" || ' ' || employee."LastName" AS employee_name,
       manager."FirstName" || ' ' || manager."LastName" AS manager_name
FROM "Employee" AS employee
LEFT JOIN "Employee" AS manager
  ON employee."ReportsTo" = manager."EmployeeId";
```

## Sales relationships

### Customer → Invoice
One customer can have many invoices. Each invoice belongs to a customer.

```sql
SELECT c."CustomerId", c."FirstName", c."LastName",
       i."InvoiceId", i."InvoiceDate", i."Total"
FROM "Customer" AS c
JOIN "Invoice" AS i ON i."CustomerId" = c."CustomerId";
```

### Invoice → InvoiceLine
One invoice can contain multiple invoice lines. Each line belongs to one invoice.

```sql
SELECT i."InvoiceId", i."InvoiceDate",
       il."InvoiceLineId", il."Quantity", il."UnitPrice"
FROM "Invoice" AS i
JOIN "InvoiceLine" AS il ON il."InvoiceId" = i."InvoiceId";
```

### InvoiceLine → Track
Each invoice line identifies a purchased track.

```sql
SELECT i."InvoiceId", t."Name" AS track_name,
       il."Quantity", il."UnitPrice"
FROM "Invoice" AS i
JOIN "InvoiceLine" AS il ON il."InvoiceId" = i."InvoiceId"
JOIN "Track" AS t ON t."TrackId" = il."TrackId";
```

## Choosing JOIN type
- `INNER JOIN`: keep only rows that have a matching record on both sides. Use when the question requires a related record to exist.
- `LEFT JOIN`: keep every row from the left table, even when the right side has no match. Right-side columns become `NULL`. Use for “all customers, including those without invoices” or optional relationships.
- `RIGHT JOIN`: keeps every row from the right table. Usually rewrite as a `LEFT JOIN` by swapping table order for readability.
- `FULL OUTER JOIN`: keeps matched and unmatched rows from both sides. Use for reconciliation tasks, not ordinary catalogue lookups.
- `CROSS JOIN`: creates every possible combination of rows. Avoid unless a Cartesian product is intentional.

## Avoiding duplicate-count mistakes
Joining a customer to invoices and invoice lines multiplies a customer row by the number of matching lines. When counting customers, use `COUNT(DISTINCT c."CustomerId")` if the joins can produce multiple rows per customer. When calculating invoice totals, do not sum `Invoice.Total` after joining to multiple invoice lines unless you first deduplicate invoices; the invoice total repeats for each line.
