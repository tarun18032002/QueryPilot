# Chinook Database Overview

## Purpose
Chinook models a digital music store. It contains music catalogue information, customers, employees, playlists, invoices, and invoice line items.

The database can support questions such as:
- Which albums belong to an artist?
- Which tracks are in a particular genre?
- Which playlists contain a track?
- Which customers made purchases?
- What did a customer purchase?
- Which employee supports a customer?
- What are the invoice totals over a period?

## Main subject areas

### Music catalogue
- `Artist`: artists or performers
- `Album`: albums released by artists
- `Track`: individual music tracks
- `Genre`: track genre/category
- `MediaType`: audio format or media type

### Playlists
- `Playlist`: named collections of tracks
- `PlaylistTrack`: many-to-many mapping between playlists and tracks

### Customers and staff
- `Customer`: people who purchase music
- `Employee`: staff members; employees may also have a reporting manager

### Sales
- `Invoice`: a purchase transaction made by a customer
- `InvoiceLine`: individual tracks included in an invoice

## High-level entity flow
An artist can have multiple albums. An album can contain multiple tracks. Each track can reference a genre and a media type. Playlists contain tracks through a junction table. Customers have invoices, and invoices contain invoice lines that identify purchased tracks.

## How to answer questions
1. Identify the entities and metrics requested.
2. Retrieve relevant schema and join guidance from this corpus.
3. Generate SQL using the actual database dialect (PostgreSQL in this project).
4. Execute the SQL against the live database.
5. Explain the result and include assumptions such as date range or aggregation level.

## Data versus documentation
This corpus describes what the tables mean. Exact catalogue, customer, playlist, and sales facts must come from SQL queries. For example, do not answer “how many tracks are in Jazz?” from a static Markdown count; query `Track` joined to `Genre`.
