## This are the tables 

 Schema |      Name      | Type  | Owner 
--------+----------------+-------+-------
 public | album          | table | admin
 public | artist         | table | admin
 public | customer       | table | admin
 public | employee       | table | admin
 public | genre          | table | admin
 public | invoice        | table | admin
 public | invoice_line   | table | admin
 public | media_type     | table | admin
 public | playlist       | table | admin
 public | playlist_track | table | admin
 public | track          | table | admin


### Table 1 : album

column_name |     data_type     | is_nullable | column_default 
-------------+-------------------+-------------+----------------
 album_id    | integer           | NO          | 
 title       | character varying | NO          | 
 artist_id   | integer           | NO          | 

### Table 2 : artist 

column_name |     data_type     | is_nullable | column_default 
-------------+-------------------+-------------+----------------
 artist_id   | integer           | NO          | 
 name        | character varying | YES         | 

### Table 3 : track

column_name  |     data_type     | is_nullable | column_default 
---------------+-------------------+-------------+----------------
 track_id      | integer           | NO          | 
 name          | character varying | NO          | 
 album_id      | integer           | YES         | 
 media_type_id | integer           | NO          | 
 genre_id      | integer           | YES         | 
 composer      | character varying | YES         | 
 milliseconds  | integer           | NO          | 
 bytes         | integer           | YES         | 
 unit_price    | numeric           | NO          | 


### Table 4 : media_type

### Table 5 : playlist

### Table 6 : playlist_track

### Table 7 : genre

### Table 8 : invoice_line

### Table 9 : invoice

### Table 10: customer

### Table 11: employee

