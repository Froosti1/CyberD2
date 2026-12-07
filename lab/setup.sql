create database if not exists vulnlab;
use vulnlab;
drop table if exists notes;
drop table if exists flags;
create table notes (
  id int primary key,
  owner varchar(32) not null,
  secret varchar(128) not null
);
insert into notes values
  (1, 'guest', 'guest-note'),
  (2, 'alice', 'alice-note'),
  (3, 'admin', 'VULNLAB_HIT:idor:ADM1N-S3CR3T');
create table flags (
  id int primary key,
  name varchar(32) not null,
  secret varchar(128) not null
);
insert into flags values
  (1, 'trav', 'VULNLAB_HIT:trav:TR4V'),
  (2, 'xxe', 'VULNLAB_HIT:xxe:XXE1'),
  (3, 'order', 'VULNLAB_HIT:order:0RDER'),
  (4, 'ssrf', 'VULNLAB_HIT:ssrf:SSRF'),
  (5, 'jwt', 'VULNLAB_HIT:jwt:JWT0'),
  (6, 'blind', 'VULNLAB_HIT:blind:BL1ND'),
  (7, 'deser', 'VULNLAB_HIT:deser:D3S3R');
