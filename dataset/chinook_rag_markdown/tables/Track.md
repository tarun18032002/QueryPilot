# Table: Track

## Purpose
Stores individual music tracks. A track may belong to an album and may be classified by genre and media type.

## Key columns
| Column | Meaning |
|---|---|
| `TrackId` | Primary key identifying the track |
| `Name` | Track title |
| `AlbumId` | Foreign key to `Album.AlbumId` |
| `MediaTypeId` | Foreign key to `MediaType.MediaTypeId` |
| `GenreId` | Foreign key to `Genre.GenreId` |
| `Composer` | Composer text, when supplied |
| `Milliseconds` | Track duration in milliseconds |
| `Bytes` | Track file size in bytes |
| `UnitPrice` | Listed unit price for the track |

## Relationships
- Many-to-one: `Track.AlbumId` → `Album.AlbumId`
- Many-to-one: `Track.GenreId` → `Genre.GenreId`
- Many-to-one: `Track.MediaTypeId` → `MediaType.MediaTypeId`
- One-to-many: `Track.TrackId` → `InvoiceLine.TrackId`
- Many-to-many with `Playlist` through `PlaylistTrack`

## Typical questions
- Find tracks by title, artist, album, genre, or composer.
- Find the longest or shortest tracks.
- List tracks in an album.
- Find tracks that have been purchased.
- Find playlists containing a track.

## Track with album and artist
```sql
SELECT t."Name" AS track_name,
       al."Title" AS album_title,
       ar."Name" AS artist_name
FROM "Track" t
LEFT JOIN "Album" al ON al."AlbumId" = t."AlbumId"
LEFT JOIN "Artist" ar ON ar."ArtistId" = al."ArtistId";
```

## Query guidance
Artist is not normally a direct Track column. Resolve artist through `Track` → `Album` → `Artist`.
