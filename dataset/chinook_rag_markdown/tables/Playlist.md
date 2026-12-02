# Table: Playlist

## Purpose
Stores named collections of tracks.

## Key columns
| Column | Meaning |
|---|---|
| `PlaylistId` | Primary key identifying the playlist |
| `Name` | Playlist name |

## Relationships
- Many-to-many with `Track` through `PlaylistTrack`

## Typical questions
- What playlists exist?
- Which tracks are in a playlist?
- How many tracks are in each playlist?

## Join example
```sql
SELECT p."Name" AS playlist_name, t."Name" AS track_name
FROM "Playlist" p
JOIN "PlaylistTrack" pt ON pt."PlaylistId" = p."PlaylistId"
JOIN "Track" t ON t."TrackId" = pt."TrackId";
```

## Query guidance
Do not join `Playlist` directly to `Track`; use the `PlaylistTrack` bridge table.
