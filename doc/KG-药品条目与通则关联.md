通则的编号有：0001--9901

我需要关联知识图谱间的节点:
例如：在postgresql数据库中，某条数据的【content】中有"通则0238","通则 3124"（文中可能会有空格、分隔符、换行符等等需要处理）
则分别对应：
"通则0238"-->【name_cn】0238 生物制品病毒安全性控制
"通则 3124"-->【name_cn】3124 人粒细胞刺激因子蛋白质含量测定法

则在知识图谱中，这两个节点之间需要有一个关系，则需要找到这两个节点，并创建一个关系，例如：
"通则0238"--【关联】-->【name_cn】0238 生物制品病毒安全性控制
"通则 3124"--【关联】-->【name_cn】3124 人粒细胞刺激因子蛋白质含量测定法

药品条目和通则是N-M关系，即一个药品条目可以对应多个通则，一个通则也可以对应多个药品条目。
需要创建一个中间表，例如：
```sql
CREATE TABLE drug_common_rule (
    drug_id INT REFERENCES drug_entries(id),
    common_rule_id INT REFERENCES common_rules(id),
    PRIMARY KEY (drug_id, common_rule_id)
);
```