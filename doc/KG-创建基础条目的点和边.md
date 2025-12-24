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

用现成代码模块，连接postgres和neo4j。
1层节点是2025版药典
2层节点是第一部、第二部、第三部、第四部
接下来按照这个下面的层次，依次构建知识图谱节点：
【volume】=1 2025药典第一部
【category】药材和饮片:
【doc_id】=49155...【doc_id】=49770

【category】植物油脂和提取物:
【doc_id】=49771...【doc_id】=49817

【category】成方制剂和单味制剂:
【doc_id】=49818...【doc_id】=51433
一共2278个条目


【volume】=2 2025药典第二部
【category】化学药品
第一部分:
【doc_id】=51439...【doc_id】=54183

第二部分
【doc_id】=54184...【doc_id】=54215
一共2776个条目


【volume】=3 2025药典第三部
【category】生物制品
【doc_id】=54231...【doc_id】=54383

【category】通则与指导原则
【doc_id】=54384....【doc_id】=54599
一共368个条目


【volume】=4 2025药典第四部
【category】通用技术要求和指导原则
【doc_id】=54610..【doc_id】=55082
一共472个条目

【category】药用辅料:
【doc_id】=55083...【doc_id】=55469
一共859个条目
