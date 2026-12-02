# Table: Album

## Purpose
Stores album records and associates each album with an artist.

## Key columns
| Column | Meaning |
|---|---|
| `AlbumId` | Primary key identifying the album |
| `Title` | Album title |
| `ArtistId` | Foreign key to `Artist.ArtistId` |

## Relationships
- Many-to-one: `Album.ArtistId` → `Artist.ArtistId`
- One-to-many: `Album.AlbumId` → `Track.AlbumId`

## Typical questions
- Which artist created an album?
- Which albums belong to an artist?
- Which tracks are on an album?
- How many albums does each artist have?

## Join example: album to artist
```sql
SELECT al."AlbumId", al."Title", ar."Name" AS artist_name
FROM "Album" al
JOIN "Artist" ar ON ar."ArtistId" = al."ArtistId";
```

## Join example: album to tracks
```sql
SELECT al."Title", t."Name" AS track_name
FROM "Album" al
JOIN "Track" t ON t."AlbumId" = al."AlbumId";
```

## Query guidance
To obtain an artist from an album ID, filter `Album` by `AlbumId` and join to `Artist` using `ArtistId`.
