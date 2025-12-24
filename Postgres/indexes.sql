/*
数据库索引创建脚本(Database Indexes)

本脚本仅为“药典条目表 pharmacopoeia_items”创建必要索引，
用于优化基于分类、中文名与拼音名的检索性能。

使用方法:
    1. 先执行 schema.sql 创建表结构，再执行本脚本
    2. 执行方式:
    
       -- 数据库客户端工具
       psql -h hostname -d dbname -U username -f indexes.sql
       
       -- 代码执行（参见 Postgres.connection）
       from Postgres.connection import execute_script_file
       execute_script_file('KnowledgeGraph/Postgres/indexes.sql')

索引:
    - idx_item_category: 按分类快速查询药典条目
    - idx_item_name:     按中文名检索药品
    - idx_item_pinyin:   按拼音名检索药品
*/

-- 药典条目表索引
CREATE INDEX idx_item_category ON pharmacopoeia_items(category);
CREATE INDEX idx_item_name ON pharmacopoeia_items(name_cn);
CREATE INDEX idx_item_pinyin ON pharmacopoeia_items(name_pinyin);
