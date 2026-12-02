# Table: Genre

## Purpose
Stores genre labels used to classify tracks.

## Key columns
| Column | Meaning |
|---|---|
| `GenreId` | Primary key identifying the genre |
| `Name` | Genre name |

## Relationships
- One-to-many: `Genre.GenreId` → `Track.GenreId`

## Typical questions
- What genres exist?
- Which tracks belong to a genre?
- How many tracks are in each genre?

## Join example
```sql
SELECT g."Name" AS genre_name, t."Name" AS track_name
FROM "Genre" g
JOIN "Track" t ON t."GenreId" = g."GenreId";
```
