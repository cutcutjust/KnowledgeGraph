/*
药典数据库表结构定义脚本(Database Schema)

本脚本仅包含“药典条目表 pharmacopoeia_items”的结构定义。

使用方法:
    1. 在 PostgreSQL 中执行本脚本创建表结构
    2. 可以通过以下方式执行:
    
       -- 使用数据库客户端工具
       psql -h hostname -d dbname -U username -f schema.sql
       
       -- 使用代码执行（参见 Postgres.connection）
       from Postgres.connection import execute_script_file
       execute_script_file('KnowledgeGraph/Postgres/schema.sql')
*/

-- 药典条目表
CREATE TABLE pharmacopoeia_items (
    item_id SERIAL PRIMARY KEY,
    volume INT NOT NULL,                    -- 药典卷号 (1/2/3/4)
    doc_id INT NOT NULL,                    -- 文档ID
    name_cn VARCHAR(200) NOT NULL,          -- 中文名
    name_pinyin VARCHAR(200),               -- 拼音名
    name_en VARCHAR(200),                   -- 英文名
    category VARCHAR(100),                  -- 分类（药材/制剂/辅料等）
    content TEXT,                           -- 详细内容
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(volume, doc_id)
);
