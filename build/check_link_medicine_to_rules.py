import os
import sys
import re
from pathlib import Path
from typing import Dict, Set, List, Tuple
from datetime import datetime
# 允许导入包内与上级模块
KG_DIR = Path(__file__).resolve().parent
ROOT_DIR = KG_DIR.parent
if str(KG_DIR) not in sys.path:
    sys.path.insert(0, str(KG_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ConnectNeo4j import Neo4jConnection
from Postgres.connection import get_connection


def build_rule_index() -> Dict[str, List[Dict]]:
    sql = """
    SELECT doc_id, name_cn, volume, category
    FROM pharmacopoeia_items
    WHERE category LIKE %s
    ORDER BY doc_id
    """
    index: Dict[str, List[Dict]] = {}
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, ("%通则%",))
            rows = cur.fetchall()
            for doc_id, name_cn, volume, category in rows:
                m = re.match(r"^\s*(\d{3,4})\s+(.+)$", name_cn or "")
                if not m:
                    continue
                code = m.group(1)
                rule_name = m.group(2)
                code4 = str(code).zfill(4)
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
                code_trim = code4.lstrip("0")
                if code_trim and code_trim != code4:
                    if code_trim not in index:
                        index[code_trim] = []
                    index[code_trim].append(data)
    return index


def build_expected_refs() -> Dict[str, Set[str]]:
    sql = """
    SELECT doc_id, content
    FROM pharmacopoeia_items
    WHERE category NOT LIKE %s
    ORDER BY doc_id
    """
    expected: Dict[str, Set[str]] = {}
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, ("%通则%",))
            for doc_id, content in cur.fetchall():
                doc_id_s = str(doc_id)
                text = content or ""
                raw_codes = set(re.findall(r"通则\s*([0-9]{3,4})", text))
                if raw_codes:
                    # 统一编号到四位（不足左侧补零），兼容文本中出现的三位编号
                    codes4 = set(c.zfill(4) for c in raw_codes)
                    expected[doc_id_s] = codes4
    return expected


def get_existing_rule_doc_ids(neo4j: Neo4jConnection) -> Set[str]:
    ids: Set[str] = set()
    r1 = neo4j.execute_query("MATCH (t:TechnicalRequirement) RETURN collect(t.doc_id) as ids")
    if r1 and r1[0].get("ids"):
        for i in r1[0]["ids"]:
            if i is not None:
                ids.add(str(i))
    r2 = neo4j.execute_query(
        "MATCH (r:Medicine) WHERE r.name =~ '^[0-9]{3,4}[\\s\\u3000].*' OR r.category CONTAINS '通则' OR r.category = '指导原则' RETURN collect(r.doc_id) as ids"
    )
    if r2 and r2[0].get("ids"):
        for i in r2[0]["ids"]:
            if i is not None:
                ids.add(str(i))
    return ids


def get_actual_pairs(neo4j: Neo4jConnection) -> Set[Tuple[str, str]]:
    pairs: Set[Tuple[str, str]] = set()
    r1 = neo4j.execute_query(
        """
        MATCH (m:Medicine)-[:REFER_TO]->(tr:TechnicalRequirement)
        RETURN m.doc_id as mdoc, tr.doc_id as rdoc
        """
    )
    if r1:
        for rec in r1:
            pairs.add((str(rec["mdoc"]), str(rec["rdoc"])))
    r2 = neo4j.execute_query(
        """
        MATCH (m:Medicine)-[:REFER_TO]->(r:Medicine)
        RETURN m.doc_id as mdoc, r.doc_id as rdoc
        """
    )
    if r2:
        for rec in r2:
            pairs.add((str(rec["mdoc"]), str(rec["rdoc"])))
    return pairs


def stats_counts(neo4j: Neo4jConnection) -> Dict[str, int]:
    cnt_m = neo4j.execute_query("MATCH (m:Medicine) RETURN count(m) as c")
    cnt_tr = neo4j.execute_query("MATCH (t:TechnicalRequirement) RETURN count(t) as c")
    cnt_rule_like_med = neo4j.execute_query("MATCH (r:Medicine) WHERE r.name =~ '^[0-9]{3,4}[\\s\\u3000].*' RETURN count(r) as c")
    cnt_rel = neo4j.execute_query("MATCH (:Medicine)-[r:REFER_TO]->() RETURN count(r) as c")
    return {
        "medicine_nodes": (cnt_m or [{"c": 0}])[0]["c"],
        "rule_nodes_total": (cnt_tr or [{"c": 0}])[0]["c"] + (cnt_rule_like_med or [{"c": 0}])[0]["c"],
        "refer_to_rels": (cnt_rel or [{"c": 0}])[0]["c"],
    }

def _fetch_meta(doc_ids: Set[str]) -> Dict[str, Dict]:
    if not doc_ids:
        return {}
    ids_int: List[int] = []
    for i in doc_ids:
        try:
            ids_int.append(int(i))
        except Exception:
            continue
    if not ids_int:
        return {}
    sql = """
    SELECT doc_id, name_cn, volume
    FROM pharmacopoeia_items
    WHERE doc_id = ANY(%s)
    """
    meta: Dict[str, Dict] = {}
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (ids_int,))
            rows = cur.fetchall()
            for doc_id, name_cn, volume in rows:
                meta[str(doc_id)] = {"name_cn": name_cn or "", "volume": volume}
    return meta

def _vol_name(v: int) -> str:
    try:
        names = ["第一部", "第二部", "第三部", "第四部"]
        if 1 <= v <= 4:
            return names[v - 1]
        return str(v)
    except Exception:
        return ""


def verify(expected: Dict[str, Set[str]], actual_pairs: Set[Tuple[str, str]], rule_index: Dict[str, List[Dict]], existing_rule_ids: Set[str]) -> Dict[str, List]:
    expected_pairs: Set[Tuple[str, str]] = set()
    missing_rules: List[Dict] = []
    for m_doc_id, codes in expected.items():
        for code in codes:
            if code in rule_index:
                candidates = rule_index[code]
                chosen = None
                for cand in candidates:
                    if str(cand["doc_id"]) in existing_rule_ids:
                        chosen = str(cand["doc_id"])
                        break
                if chosen is not None:
                    expected_pairs.add((m_doc_id, chosen))
                else:
                    missing_rules.append({"doc_id": m_doc_id, "code": code})
            else:
                missing_rules.append({"doc_id": m_doc_id, "code": code})
    missing_links = [{"doc_id": m, "rule_doc_id": r} for (m, r) in sorted(expected_pairs - actual_pairs)]
    extra_links = [{"doc_id": m, "rule_doc_id": r} for (m, r) in sorted(actual_pairs - expected_pairs)]
    return {
        "missing_links": missing_links,
        "extra_links": extra_links,
        "missing_rules": missing_rules,
    }


def main():
    uri = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
    user = os.environ.get("NEO4J_USERNAME", "neo4j")
    password = os.environ.get("NEO4J_PASSWORD", "1768157228ABC")
    neo4j = Neo4jConnection(uri, user, password)
    if not neo4j.connect():
        raise RuntimeError("无法连接到 Neo4j")
    try:
        rule_index = build_rule_index()
        expected = build_expected_refs()
        actual_pairs = get_actual_pairs(neo4j)
        counts = stats_counts(neo4j)
        existing_rule_ids = get_existing_rule_doc_ids(neo4j)
        report = verify(expected, actual_pairs, rule_index, existing_rule_ids)
        total_expected_pairs = sum(len(v) for v in expected.values())
        total_actual_pairs = len(actual_pairs)
        print("=== KG 校验报告 ===")
        print(f"Medicine 节点: {counts['medicine_nodes']}")
        print(f"TechnicalRequirement 节点: {counts['rule_nodes_total']}")
        print(f"REFER_TO 关系: {counts['refer_to_rels']}")
        print(f"Postgres 解析期望关系数: {total_expected_pairs}")
        print(f"Neo4j 实际关系数(按 m 聚合): {total_actual_pairs}")
        print(f"缺失关系条目数: {len(report['missing_links'])}")
        print(f"多余关系条目数: {len(report['extra_links'])}")
        print(f"缺失通则节点引用数: {len(report['missing_rules'])}")
        def preview(items: List[Dict], limit: int = 10) -> List[Dict]:
            return items[:limit]
        print("缺失关系示例:", preview(report["missing_links"]))
        print("多余关系示例:", preview(report["extra_links"]))
        print("缺失通则节点示例:", preview(report["missing_rules"]))
        log_dir = ROOT_DIR / "log"
        log_dir.mkdir(parents=True, exist_ok=True)
        now = datetime.now()
        date_str = now.strftime("%Y%m%d")
        time_str = now.strftime("%H:%M:%S")
        log_path = log_dir / f"check_log_{now.strftime('%Y%m%d_%H%M%S')}.log"
        missing_pairs = report["missing_links"]
        m_ids = {i["doc_id"] for i in missing_pairs}
        r_ids = {i["rule_doc_id"] for i in missing_pairs}
        meta_map = _fetch_meta(m_ids | r_ids)
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("=== KG 校验日志 ===\n")
            f.write(f"日期: {date_str}\n")
            f.write(f"时间: {time_str}\n")
            f.write(f"Medicine 节点: {counts['medicine_nodes']}\n")
            f.write(f"TechnicalRequirement 节点: {counts['rule_nodes_total']}\n")
            f.write(f"REFER_TO 关系: {counts['refer_to_rels']}\n")
            f.write(f"Postgres 解析期望关系数: {total_expected_pairs}\n")
            f.write(f"Neo4j 实际关系数(按 m 聚合): {total_actual_pairs}\n")
            f.write(f"缺失关系条目数: {len(report['missing_links'])}\n")
            f.write("缺失关系明细:\n")
            for item in missing_pairs:
                md = meta_map.get(item["doc_id"], {})
                rd = meta_map.get(item["rule_doc_id"], {})
                mv = _vol_name(md.get("volume")) if md else ""
                rv = _vol_name(rd.get("volume")) if rd else ""
                mn = md.get("name_cn", "") if md else ""
                rn = rd.get("name_cn", "") if rd else ""
                f.write(f"{item['doc_id']} [{mv}] {mn} -> {item['rule_doc_id']} [{rv}] {rn}\n")
    finally:
        neo4j.close()


if __name__ == "__main__":
    main()
