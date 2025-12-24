# -*- coding: utf-8 -*-
"""
根据 KG-创建基础条目的点和边.md 构建基础知识图谱
"""

import os
import sys
import re
from pathlib import Path
from typing import Dict, List, Tuple

# 允许导入包内与上级模块
KG_DIR = Path(__file__).resolve().parent
ROOT_DIR = KG_DIR.parent
if str(KG_DIR) not in sys.path:
    sys.path.insert(0, str(KG_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ConnectNeo4j import Neo4jConnection
from Postgres.connection import get_connection


class KGBuilder:
    def __init__(self, neo4j_uri=None, neo4j_user=None, neo4j_password=None):
        self.neo4j_uri = neo4j_uri or os.environ.get("NEO4J_URI", "bolt://localhost:7687")
        self.neo4j_user = neo4j_user or os.environ.get("NEO4J_USERNAME", "neo4j")
        self.neo4j_password = neo4j_password or os.environ.get("NEO4J_PASSWORD", "1768157228ABC")
        self.neo4j = Neo4jConnection(self.neo4j_uri, self.neo4j_user, self.neo4j_password)
        if not self.neo4j.connect():
            raise RuntimeError("无法连接到 Neo4j")

    def close(self):
        self.neo4j.close()

    def ensure_constraints(self):
        self.neo4j.execute_query("CREATE CONSTRAINT IF NOT EXISTS FOR (m:Medicine) REQUIRE m.doc_id IS UNIQUE")
        self.neo4j.execute_query("CREATE CONSTRAINT IF NOT EXISTS FOR (v:Volume) REQUIRE v.name IS UNIQUE")
        self.neo4j.execute_query("CREATE CONSTRAINT IF NOT EXISTS FOR (r:Pharmacopoeia) REQUIRE r.name IS UNIQUE")
        self.neo4j.execute_query("CREATE INDEX IF NOT EXISTS FOR (c:Category) ON (c.name)")

    def build_root_and_volumes(self):
        self.neo4j.execute_query(
            "MERGE (r:Pharmacopoeia {name: '中华人民共和国药典2025版'}) RETURN r"
        )
        for name in ["第一部", "第二部", "第三部", "第四部"]:
            self.neo4j.execute_query(
                "MERGE (v:Volume {name: $name}) "
                "WITH v "
                "MATCH (r:Pharmacopoeia {name: '中华人民共和国药典2025版'}) "
                "MERGE (v)-[:BELONGS_TO]->(r) RETURN v",
                {"name": name},
            )

    def build_categories(self):
        mapping = {
            1: [
                ("药材和饮片", 49155, 49770),
                ("植物油脂和提取物", 49771, 49817),
                ("成方制剂和单味制剂", 49818, 51433),
            ],
            2: [
                ("第一部分", 51439, 54183),
                ("第二部分", 54184, 54215),
            ],
            3: [
                ("生物制品", 54231, 54383),
                ("通则与指导原则", 54384, 54599),
            ],
            4: [
                ("通用技术要求和指导原则", 54610, 55082),
                ("药用辅料", 55083, 55469),
            ],
        }
        for vol, cats in mapping.items():
            vol_name = ["第一部", "第二部", "第三部", "第四部"][vol - 1]
            for cat_name, start_id, end_id in cats:
                self.neo4j.execute_query(
                    "MERGE (c:Category {name: $name, volume: $volume, range_start: $start_id, range_end: $end_id}) "
                    "WITH c "
                    "MATCH (v:Volume {name: $vol_name}) "
                    "MERGE (c)-[:BELONGS_TO]->(v) "
                    "RETURN c",
                    {
                        "name": cat_name,
                        "volume": vol,
                        "start_id": start_id,
                        "end_id": end_id,
                        "vol_name": vol_name,
                    },
                )

    def _fetch_items(self, volume: int, start_id: int, end_id: int) -> List[Dict]:
        sql = """
        SELECT item_id, volume, doc_id, name_cn, name_pinyin, name_en, category, content
        FROM pharmacopoeia_items
        WHERE volume = %s AND doc_id BETWEEN %s AND %s
        ORDER BY doc_id
        """
        items: List[Dict] = []
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (volume, start_id, end_id))
                for row in cur.fetchall():
                    items.append(
                        {
                            "item_id": row[0],
                            "volume": row[1],
                            "doc_id": row[2],
                            "name_cn": row[3],
                            "name_pinyin": row[4],
                            "name_en": row[5],
                            "category": row[6],
                            "content": row[7],
                        }
                    )
        return items

    def import_items(self):
        mapping = {
            1: [
                ("药材和饮片", 49155, 49770),
                ("植物油脂和提取物", 49771, 49817),
                ("成方制剂和单味制剂", 49818, 51433),
            ],
            2: [
                ("第一部分", 51439, 54183),
                ("第二部分", 54184, 54215),
            ],
            3: [
                ("生物制品", 54231, 54383),
                ("通则与指导原则", 54384, 54599),
            ],
            4: [
                ("通用技术要求和指导原则", 54610, 55082),
                ("药用辅料", 55083, 55469),
            ],
        }
        for vol, cats in mapping.items():
            vol_name = ["第一部", "第二部", "第三部", "第四部"][vol - 1]
            for cat_name, start_id, end_id in cats:
                items = self._fetch_items(vol, start_id, end_id)
                if not items:
                    continue
                for itm in items:
                    params = {
                        "doc_id": str(itm["doc_id"]),
                        "name": itm["name_cn"],
                        "edition": vol_name,
                        "category": cat_name,
                        "name_pinyin": itm["name_pinyin"],
                        "name_en": itm["name_en"],
                        "content": itm["content"],
                    }
                    self.neo4j.execute_query(
                        """
                        MERGE (m:Medicine {doc_id: $doc_id})
                        ON CREATE SET 
                            m.name = $name,
                            m.edition = $edition,
                            m.category = $category,
                            m.name_pinyin = $name_pinyin,
                            m.name_en = $name_en,
                            m.content = $content
                        ON MATCH SET
                            m.name = $name,
                            m.edition = $edition,
                            m.category = $category,
                            m.name_pinyin = $name_pinyin,
                            m.name_en = $name_en,
                            m.content = $content
                        WITH m
                        MATCH (c:Category {name: $category, volume: $volume})
                        MERGE (m)-[:BELONGS_TO]->(c)
                        """,
                        {**params, "volume": vol},
                    )

    def _build_common_rule_index(self) -> Dict[str, List[Dict]]:
        sql = """
        SELECT doc_id, name_cn, volume, category
        FROM pharmacopoeia_items
        WHERE (volume = 3 AND category = '通则与指导原则')
           OR (volume = 4 AND category = '通用技术要求和指导原则')
        ORDER BY doc_id
        """
        index: Dict[str, List[Dict]] = {}
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                rows = cur.fetchall()
                for doc_id, name_cn, volume, category in rows:
                    m = re.match(r"^\s*([0-9０-９]{3,4})[\s\u3000]+(.+)$", name_cn or "")
                    if not m:
                        continue
                    raw_code = m.group(1)
                    code = str(raw_code).translate(str.maketrans("０１２３４５６７８９", "0123456789"))
                    code4 = code.zfill(4)
                    rule_name = m.group(2)
                    data = {
                        "code": code4,
                        "name": rule_name,
                        "doc_id": str(doc_id),
                        "volume": volume,
                        "category": category,
                    }
                    if code4 not in index:
                        index[code4] = []
                    index[code4].append(data)
                    code_trim = code4.lstrip("0") or code4
                    if code_trim not in index:
                        index[code_trim] = []
                    index[code_trim].append(data)
        return index

    def import_common_rules(self):
        index = self._build_common_rule_index()
        return index

    def _fetch_all_medicine_items(self) -> List[Dict]:
        sql = """
        SELECT doc_id, content
        FROM pharmacopoeia_items
        WHERE category NOT LIKE %s
        ORDER BY doc_id
        """
        items: List[Dict] = []
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, ("%通则%",))
                for doc_id, content in cur.fetchall():
                    items.append({"doc_id": str(doc_id), "content": content or ""})
        return items

    def link_medicine_to_rules(self, rule_index: Dict[str, List[Dict]]):
        items = self._fetch_all_medicine_items()
        for itm in items:
            doc_id = itm["doc_id"]
            content = itm["content"]
            if not content:
                continue
            codes = set(re.findall(r"通则[\s\u3000]*([0-9０-９]{3,4})", content))
            for raw_code in codes:
                code = str(raw_code).translate(str.maketrans("０１２３４５６７８９", "0123456789"))
                code4 = code.zfill(4)
                key = code4 if code4 in rule_index else (code4.lstrip("0") if code4.lstrip("0") in rule_index else None)
                if not key:
                    continue
                candidates = rule_index[key]
                chosen = None
                for cand in candidates:
                    if cand.get("volume") == 3 and cand.get("category") == "通则与指导原则":
                        chosen = cand
                        break
                if not chosen:
                    continue
                rule_doc_id = chosen["doc_id"]
                self.neo4j.execute_query(
                    """
                    MATCH (m:Medicine {doc_id: $doc_id})
                    MATCH (r:Medicine {doc_id: $rule_doc_id})
                    MERGE (m)-[:REFER_TO]->(r)
                    """,
                    {"doc_id": doc_id, "rule_doc_id": rule_doc_id},
                )

def main():
    builder = KGBuilder()
    try:
        builder.ensure_constraints()
        builder.build_root_and_volumes()
        builder.build_categories()
        builder.import_items()
        rule_index = builder.import_common_rules()
        builder.link_medicine_to_rules(rule_index)
    finally:
        builder.close()


if __name__ == "__main__":
    main()
