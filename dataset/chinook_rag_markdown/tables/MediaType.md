# Table: MediaType

## Purpose
Stores media-format descriptions for tracks.

## Key columns
| Column | Meaning |
|---|---|
| `MediaTypeId` | Primary key identifying the media type |
| `Name` | Media type or format description |

## Relationships
- One-to-many: `MediaType.MediaTypeId` → `Track.MediaTypeId`

## Typical questions
- Which media types are available?
- How many tracks use each media type?
- Which tracks use a particular format?

## Join example
```sql
SELECT m."Name" AS media_type, t."Name" AS track_name
FROM "MediaType" m
JOIN "Track" t ON t."MediaTypeId" = m."MediaTypeId";
```
