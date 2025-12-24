# -*- coding: utf-8 -*-
"""
药典条目表连接与测试脚本

功能:
    - 测试连接到 PostgreSQL
    - 测试查询 pharmacopoeia_items
    - 测试更新（事务内回滚，不改变原值）
使用:
    python KnowledgeGraph/ConnectPostgres.py
环境变量:
    DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME
"""

import sys
from pathlib import Path

# 确保可导入 Postgres 包
BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(ROOT_DIR))

from Postgres.connection import get_connection, get_transaction_connection
from Postgres.pharmacopoeia import PharmacopoeiaService


def test_connection():
    print("开始测试数据库连接...")
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                print("连接正常，SELECT 1 返回:", cur.fetchone())
        return True
    except Exception as e:
        print("连接失败:", e)
        return False


def test_query():
    print("开始测试查询 pharmacopoeia_items...")
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM pharmacopoeia_items")
                total = cur.fetchone()[0]
                print(f"药典条目总数: {total}")
        # 试做一次模糊检索（示例：不限定关键字）
        items = PharmacopoeiaService.search(name_cn="", limit=5)
        print(f"示例检索返回 {len(items)} 条")
        for i, item in enumerate(items, 1):
            print(f"{i}. item_id={item.id}, name_cn={item.name_cn}")
        return True
    except Exception as e:
        print("查询失败:", e)
        return False


def test_update_dry_run():
    print("开始测试更新（事务回滚，不改变原值）...")
    try:
        # 如果已有数据，选取第一条做更新回滚验证
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT item_id, content FROM pharmacopoeia_items ORDER BY item_id LIMIT 1")
                row = cur.fetchone()
        
        if row:
            item_id, original_content = row
            new_content = (original_content or "") + " [DRY-RUN]"
            result = PharmacopoeiaService.update_content_dry_run(item_id, new_content)
            # 验证原值未改变
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT content FROM pharmacopoeia_items WHERE item_id = %s", (item_id,))
                    after = cur.fetchone()[0]
            print("更新预览返回 item_id=", result.id if result else None)
            print("原值是否未改变:", after == original_content)
            return True
        else:
            # 无数据场景：事务内插入、更新并回滚
            print("表中暂无数据，进行事务内插入/更新后回滚测试...")
            try:
                with get_transaction_connection() as conn:
                    with conn.cursor() as cur:
                        cur.execute("""
                            INSERT INTO pharmacopoeia_items (volume, doc_id, name_cn, category, content)
                            VALUES (1, 999999, '干测试项', '测试', '初始内容')
                            RETURNING item_id
                        """)
                        temp_id = cur.fetchone()[0]
                        cur.execute("UPDATE pharmacopoeia_items SET content = %s WHERE item_id = %s", ("更新后的内容", temp_id))
                        raise RuntimeError("Dry-Run rollback")
            except RuntimeError:
                # 回滚后验证该 doc_id 不存在
                with get_connection() as conn:
                    with conn.cursor() as cur:
                        cur.execute("SELECT COUNT(*) FROM pharmacopoeia_items WHERE doc_id = %s", (999999,))
                        count_after = cur.fetchone()[0]
                print("事务回滚验证，目标 doc_id 是否不存在:", count_after == 0)
                return True
    except Exception as e:
        print("更新测试失败:", e)
        return False


if __name__ == "__main__":
    ok_conn = test_connection()
    ok_query = test_query()
    ok_update = test_update_dry_run()
    print("测试结果汇总: ",
          {"connection": ok_conn, "query": ok_query, "dry_run_update": ok_update})
