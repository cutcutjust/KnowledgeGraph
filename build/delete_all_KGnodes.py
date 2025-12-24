# -*- coding: utf-8 -*-
"""
删除知识图谱中的全部节点与关系
"""

import sys
from pathlib import Path
import os

# 允许导入 ConnectNeo4j.py 与上级模块
KG_DIR = Path(__file__).resolve().parent
ROOT_DIR = KG_DIR.parent
if str(KG_DIR) not in sys.path:
    sys.path.insert(0, str(KG_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ConnectNeo4j import Neo4jConnection


def main():
    uri = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
    user = os.environ.get("NEO4J_USERNAME", "neo4j")
    password = os.environ.get("NEO4J_PASSWORD", "1768157228ABC")
    conn = Neo4jConnection(uri, user, password)
    try:
        if not conn.connect():
            raise RuntimeError("无法连接到 Neo4j")
        conn.execute_query("MATCH (n) DETACH DELETE n")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
