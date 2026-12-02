# Chinook SQL Query Patterns (PostgreSQL)

> These examples use quoted PascalCase identifiers, as found in common Chinook PostgreSQL installations. If your local schema uses lowercase identifiers, adapt the casing. Confirm with `information_schema`.

## Find an artist for an album ID
```sql
SELECT ar."ArtistId", ar."Name" AS artist_name,
       al."AlbumId", al."Title" AS album_title
FROM "Album" AS al
JOIN "Artist" AS ar
  ON ar."ArtistId" = al."ArtistId"
WHERE al."AlbumId" = 10;
```

## List all albums by an artist
```sql
SELECT ar."Name" AS artist_name, al."Title" AS album_title
FROM "Artist" AS ar
JOIN "Album" AS al ON al."ArtistId" = ar."ArtistId"
WHERE ar."Name" ILIKE '%metallica%'
ORDER BY al."Title";
```

## Find tracks for a genre
```sql
SELECT t."Name" AS track_name, g."Name" AS genre_name
FROM "Track" AS t
JOIN "Genre" AS g ON g."GenreId" = t."GenreId"
WHERE g."Name" = 'Rock'
ORDER BY t."Name";
```

## Count tracks per genre
```sql
SELECT g."Name" AS genre_name, COUNT(t."TrackId") AS track_count
FROM "Genre" AS g
LEFT JOIN "Track" AS t ON t."GenreId" = g."GenreId"
GROUP BY g."GenreId", g."Name"
ORDER BY track_count DESC;
```

## Find playlists containing a track
```sql
SELECT t."Name" AS track_name, p."Name" AS playlist_name
FROM "Track" AS t
JOIN "PlaylistTrack" AS pt ON pt."TrackId" = t."TrackId"
JOIN "Playlist" AS p ON p."PlaylistId" = pt."PlaylistId"
WHERE t."Name" ILIKE '%song title%';
```

## Find a customer's invoices
```sql
SELECT c."CustomerId", c."FirstName", c."LastName",
       i."InvoiceId", i."InvoiceDate", i."Total"
FROM "Customer" AS c
JOIN "Invoice" AS i ON i."CustomerId" = c."CustomerId"
WHERE c."CustomerId" = 1
ORDER BY i."InvoiceDate" DESC;
```

## Top customers by invoice revenue
```sql
SELECT c."CustomerId", c."FirstName", c."LastName",
       SUM(i."Total") AS total_spent
FROM "Customer" AS c
JOIN "Invoice" AS i ON i."CustomerId" = c."CustomerId"
GROUP BY c."CustomerId", c."FirstName", c."LastName"
ORDER BY total_spent DESC
LIMIT 10;
```

## Best-selling tracks by quantity
```sql
SELECT t."TrackId", t."Name" AS track_name,
       SUM(il."Quantity") AS units_sold
FROM "Track" AS t
JOIN "InvoiceLine" AS il ON il."TrackId" = t."TrackId"
GROUP BY t."TrackId", t."Name"
ORDER BY units_sold DESC
LIMIT 10;
```

## Revenue by artist
```sql
SELECT ar."ArtistId", ar."Name" AS artist_name,
       SUM(il."UnitPrice" * il."Quantity") AS line_revenue
FROM "Artist" AS ar
JOIN "Album" AS al ON al."ArtistId" = ar."ArtistId"
JOIN "Track" AS t ON t."AlbumId" = al."AlbumId"
JOIN "InvoiceLine" AS il ON il."TrackId" = t."TrackId"
GROUP BY ar."ArtistId", ar."Name"
ORDER BY line_revenue DESC;
```

## Customers with no invoices
```sql
SELECT c."CustomerId", c."FirstName", c."LastName"
FROM "Customer" AS c
LEFT JOIN "Invoice" AS i ON i."CustomerId" = c."CustomerId"
WHERE i."InvoiceId" IS NULL;
```

## Inspect columns in PostgreSQL
```sql
SELECT table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;
```
