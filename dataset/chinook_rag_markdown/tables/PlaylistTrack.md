# Table: PlaylistTrack

## Purpose
Bridge table that represents membership of tracks in playlists. It implements the many-to-many relationship between `Playlist` and `Track`.

## Key columns
| Column | Meaning |
|---|---|
| `PlaylistId` | Foreign key to `Playlist.PlaylistId` |
| `TrackId` | Foreign key to `Track.TrackId` |

## Relationships
- Many-to-one: `PlaylistTrack.PlaylistId` → `Playlist.PlaylistId`
- Many-to-one: `PlaylistTrack.TrackId` → `Track.TrackId`
- The pair (`PlaylistId`, `TrackId`) commonly identifies a membership row.

## Typical questions
- Which tracks belong to a playlist?
- Which playlists contain a track?
- How many track memberships does each playlist have?

## Join example
```sql
SELECT p."Name" AS playlist_name, t."Name" AS track_name
FROM "PlaylistTrack" pt
JOIN "Playlist" p ON p."PlaylistId" = pt."PlaylistId"
JOIN "Track" t ON t."TrackId" = pt."TrackId";
```
