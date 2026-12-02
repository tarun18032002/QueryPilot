# Chinook Schema Catalog

## Tables

| Table | Purpose | Key relationships |
|---|---|---|
| `Artist` | Music artists | One-to-many with `Album` |
| `Album` | Albums | Many-to-one with `Artist`; one-to-many with `Track` |
| `Track` | Individual tracks | References `Album`, `Genre`, and `MediaType`; appears in `InvoiceLine` and `PlaylistTrack` |
| `Genre` | Track genres | One-to-many with `Track` |
| `MediaType` | Track media formats | One-to-many with `Track` |
| `Playlist` | Named playlists | Many-to-many with `Track` through `PlaylistTrack` |
| `PlaylistTrack` | Playlist-to-track bridge | References `Playlist` and `Track` |
| `Customer` | Store customers | References a support representative in `Employee`; one-to-many with `Invoice` |
| `Employee` | Store employees | Self-reference for reporting hierarchy; supports customers |
| `Invoice` | Customer purchase headers | References `Customer`; one-to-many with `InvoiceLine` |
| `InvoiceLine` | Tracks purchased on an invoice | References `Invoice` and `Track` |

## Common primary keys
- `Artist.ArtistId`
- `Album.AlbumId`
- `Track.TrackId`
- `Genre.GenreId`
- `MediaType.MediaTypeId`
- `Playlist.PlaylistId`
- `Customer.CustomerId`
- `Employee.EmployeeId`
- `Invoice.InvoiceId`
- `InvoiceLine.InvoiceLineId`

`PlaylistTrack` is a junction table and commonly uses the pair (`PlaylistId`, `TrackId`) as its identifying key.

## Common foreign keys
- `Album.ArtistId` → `Artist.ArtistId`
- `Track.AlbumId` → `Album.AlbumId`
- `Track.GenreId` → `Genre.GenreId`
- `Track.MediaTypeId` → `MediaType.MediaTypeId`
- `PlaylistTrack.PlaylistId` → `Playlist.PlaylistId`
- `PlaylistTrack.TrackId` → `Track.TrackId`
- `Customer.SupportRepId` → `Employee.EmployeeId`
- `Employee.ReportsTo` → `Employee.EmployeeId`
- `Invoice.CustomerId` → `Customer.CustomerId`
- `InvoiceLine.InvoiceId` → `Invoice.InvoiceId`
- `InvoiceLine.TrackId` → `Track.TrackId`

## Naming and dialect notes
The original Chinook schema commonly uses PascalCase identifiers such as `ArtistId` and `TrackId`. PostgreSQL folds unquoted identifiers to lowercase, so inspect your installed schema. If the tables and columns were created with quoted mixed-case names, quote them exactly (for example, `"Artist"` and `"ArtistId"`). If they were created unquoted, use lowercase names (for example, `artist` and `artistid`).

Always inspect `information_schema.columns` rather than assuming casing or types.
