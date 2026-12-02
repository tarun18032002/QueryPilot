# Table: Artist

## Purpose
Stores artist or performer names. An artist can be associated with multiple albums.

## Key columns
| Column | Meaning |
|---|---|
| `ArtistId` | Primary key identifying the artist |
| `Name` | Artist or performer name |

## Relationships
- One-to-many: `Artist.ArtistId` → `Album.ArtistId`
- An artist's tracks are reached through `Artist` → `Album` → `Track`.

## Typical questions
- Find an artist by name or ID.
- List all albums by an artist.
- Count albums per artist.
- Find tracks recorded by an artist.

## Join example
```sql
SELECT ar."Name", al."Title"
FROM "Artist" ar
JOIN "Album" al ON al."ArtistId" = ar."ArtistId";
```

## Query guidance
Use `Artist` for artist identity and names. Do not expect track-level details directly in this table.
