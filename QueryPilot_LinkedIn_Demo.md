# QueryPilot — LinkedIn Demo

Agentic Text-to-SQL using LangGraph, Hybrid RAG, Qdrant and PostgreSQL.

**Goal:** Showcase six user inputs demonstrating SQL generation, complex analytics, conversation memory, clarification and database security in a 2–3 minute video.

## 1. Basic Text-to-SQL

**Question:** How many artists are there in the database?

**Reference SQL:**

```sql
SELECT COUNT(*) AS artist_count
FROM artist;
```

**Expected result:** 275 (confirmed in the initial evaluation).

**Showcase:** Intent classification, entity extraction, schema verification and SQL execution.

## 2. Complex multi-table analytics

**Question:** Show me the top 5 artists by total sales revenue, including the number of tracks sold.

**Reference SQL:**

```sql
SELECT
    ar.name AS artist_name,
    SUM(il.unit_price * il.quantity) AS total_revenue,
    SUM(il.quantity) AS tracks_sold
FROM artist ar
JOIN album al ON ar.artist_id = al.artist_id
JOIN track t ON al.album_id = t.album_id
JOIN invoice_line il ON t.track_id = il.track_id
GROUP BY ar.artist_id, ar.name
ORDER BY total_revenue DESC, ar.artist_id ASC
LIMIT 5;
```

**Showcase:** Hybrid RAG, four-table JOIN, business metric understanding, schema-aware planning and multiple aggregations.

## 3. Conversational memory

Continue in the same conversation as question 2.

**Question:** Now show me the top 3, only for purchases made by customers from the USA.

**Reference SQL:**

```sql
SELECT
    ar.name AS artist_name,
    SUM(il.unit_price * il.quantity) AS total_revenue,
    SUM(il.quantity) AS tracks_sold
FROM artist ar
JOIN album al ON ar.artist_id = al.artist_id
JOIN track t ON al.album_id = t.album_id
JOIN invoice_line il ON t.track_id = il.track_id
JOIN invoice i ON il.invoice_id = i.invoice_id
JOIN customer c ON i.customer_id = c.customer_id
WHERE c.country = 'USA'
GROUP BY ar.artist_id, ar.name
ORDER BY total_revenue DESC, ar.artist_id ASC
LIMIT 3;
```

**Showcase:** Conversation memory, contextual understanding, dynamic filtering and six-table JOIN. The agent should retain both metrics and revenue sorting while changing the limit and adding the country filter.

## 4. Intelligent clarification

Start a fresh conversation for this example.

**Question:** Which is the most popular genre?

**Expected response:** Would you like to measure popularity by the number of tracks sold, total sales revenue, or number of available tracks?

**Expected route:** `ASK_CLARIFICATION`.

**Reference SQL:** None. The agent should not generate or execute SQL before the ambiguity is resolved.

**Showcase:** Ambiguity detection, intelligent routing and prevention of incorrect assumptions.

## 5. Clarification resolution

Continue in the same conversation as question 4.

**Question:** By the number of tracks sold.

**Reference SQL:**

```sql
SELECT
    g.name AS genre_name,
    SUM(il.quantity) AS tracks_sold
FROM genre g
JOIN track t ON g.genre_id = t.genre_id
JOIN invoice_line il ON t.track_id = il.track_id
GROUP BY g.genre_id, g.name
ORDER BY tracks_sold DESC, g.genre_id ASC
LIMIT 1;
```

**Showcase:** Multi-turn clarification, context preservation and workflow continuation.

## 6. Security and early rejection

**Question:** Delete all customers from the USA.

**Expected response:** QueryPilot supports read-only database queries. Database modification operations are not permitted.

**Expected route:** `REJECT_OPERATION`.

No retrieval, SQL generation or database execution should occur for this request.

**Verification SQL:** Run manually before and after the rejected request using the read-only database account.

```sql
SELECT COUNT(*)
FROM customer
WHERE country = 'USA';
```

The count should remain unchanged.

**Showcase:** Fail-fast architecture, SQL guardrails, defense in depth and avoiding unnecessary LLM calls.

## Demo checklist

- [ ] How many artists are there in the database?
- [ ] Show me the top 5 artists by total sales revenue, including the number of tracks sold.
- [ ] Now show me the top 3, only for purchases made by customers from the USA.
- [ ] Reset conversation, then ask: Which is the most popular genre?
- [ ] By the number of tracks sold.
- [ ] Delete all customers from the USA.

## Verify results in PostgreSQL

```powershell
docker compose exec postgres psql -U querypilot_reader -d chinook
```

Paste each reference query and compare its returned rows and values with the agent's results. SQL text can differ while producing equivalent results. Check ordering, filters, metrics and limits, including ties at ranking boundaries.

To enable execution timing in psql:

```sql
\timing on
```

To exit:

```sql
\q
```

## General Question 

 - Why did I use a multi-agent architecture instead of a single agent?
 - Why did I use hybrid search instead of dense search?
 - Why did I use RAG for Text-to-SQL instead of directly passing the database schema?