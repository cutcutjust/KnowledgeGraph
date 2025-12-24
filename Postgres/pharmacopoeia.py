"""
药典条目模块(Pharmacopoeia Item Module)

本模块聚焦“药典条目表 pharmacopoeia_items”，提供：
    1) 轻量模型类 PharmacopoeiaItem
    2) 查询与更新服务 PharmacopoeiaService（面向外部调用）

说明:
    - 删除了对外部 BaseModel 的依赖，保留必要注释并简化实现
    - 服务接口使用连接池中的连接（参见 Postgres.connection）
"""

from dataclasses import dataclass
from typing import Optional, List, Tuple
from .connection import get_connection, get_transaction_connection

@dataclass
class PharmacopoeiaItem:
    """
    药典条目模型类，对应数据库中的pharmacopoeia_items表。
    """
    
    def __init__(self, volume, doc_id, name_cn, name_pinyin=None, name_en=None, 
                 category=None, content=None, id=None):
        """
        初始化药典条目对象。
        
        Args:
            volume: 药典卷号（1/2/3/4）
            doc_id: 文档ID
            name_cn: 中文名称
            name_pinyin: 拼音名称，可选
            name_en: 英文名称，可选
            category: 分类（药材/制剂/辅料等），可选
            content: 详细内容，可选
            id: 数据库记录ID，可选
        """
        self.volume = volume
        self.doc_id = doc_id
        self.name_cn = name_cn
        self.name_pinyin = name_pinyin
        self.name_en = name_en
        self.category = category
        self.content = content
        self.id = id
    
    def update_content(self, new_content):
        """
        更新条目内容文本。
        
        Args:
            new_content: 新的内容文本
            
        Returns:
            PharmacopoeiaItem: 返回自身，支持链式调用
        """
        self.content = new_content
        return self
    
    def get_volume_text(self):
        """
        获取药典卷号的文本描述。
        
        Returns:
            str: 卷号文本描述（第一部/第二部/第三部/第四部）
        """
        volume_texts = {
            1: "第一部",
            2: "第二部",
            3: "第三部",
            4: "第四部"
        }
        return volume_texts.get(self.volume, f"未知卷号({self.volume})")
    
    def get_doc_url(self):
        """
        获取条目的文档URL链接。
        
        Returns:
            str: 文档URL
        """
        return f"https://www.chp.org.cn/view?id={self.volume}&docid={self.doc_id}"
    
    def to_dict(self):
        """
        转换为字典，便于数据库写入或序列化。
        """
        return {
            'id': self.id,
            'volume': self.volume,
            'doc_id': self.doc_id,
            'name_cn': self.name_cn,
            'name_pinyin': self.name_pinyin,
            'name_en': self.name_en,
            'category': self.category,
            'content': self.content
        }
    
    @classmethod
    def from_db_record(cls, record):
        """
        从数据库记录创建药典条目对象。
        
        数据库记录格式:
        (item_id, volume, doc_id, name_cn, name_pinyin, name_en, category, content, created_at)
        
        Args:
            record: 数据库查询结果元组
            
        Returns:
            PharmacopoeiaItem: 新创建的药典条目对象实例
        """
        if record is None or len(record) < 8:
            raise ValueError("无效的数据库记录格式")
        
        # 创建PharmacopoeiaItem实例
        return cls(
            id=record[0],
            volume=record[1],
            doc_id=record[2],
            name_cn=record[3],
            name_pinyin=record[4],
            name_en=record[5],
            category=record[6],
            content=record[7]
        )

class PharmacopoeiaService:
    """
    药典条目服务（面向外部调用）
    
    提供常用查询与更新接口，默认使用连接池。
    """
    @staticmethod
    def get_item(volume: int, doc_id: int) -> Optional[PharmacopoeiaItem]:
        """
        根据卷号与文档ID获取单条记录。
        """
        sql = """
        SELECT item_id, volume, doc_id, name_cn, name_pinyin, name_en, category, content, created_at
        FROM pharmacopoeia_items
        WHERE volume = %s AND doc_id = %s
        LIMIT 1
        """
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (volume, doc_id))
                row = cur.fetchone()
                return PharmacopoeiaItem.from_db_record(row) if row else None
    
    @staticmethod
    def search(name_cn: Optional[str] = None, name_pinyin: Optional[str] = None, limit: int = 20) -> List[PharmacopoeiaItem]:
        """
        支持按中文名或拼音模糊检索。
        """
        clauses = []
        params: Tuple = ()
        if name_cn:
            clauses.append("name_cn ILIKE %s")
            params += (f"%{name_cn}%",)
        if name_pinyin:
            clauses.append("name_pinyin ILIKE %s")
            params += (f"%{name_pinyin}%",)
        where = " AND ".join(clauses) if clauses else "TRUE"
        sql = f"""
        SELECT item_id, volume, doc_id, name_cn, name_pinyin, name_en, category, content, created_at
        FROM pharmacopoeia_items
        WHERE {where}
        ORDER BY item_id
        LIMIT %s
        """
        params += (limit,)
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                rows = cur.fetchall()
                return [PharmacopoeiaItem.from_db_record(r) for r in rows]
    
    @staticmethod
    def update_content(item_id: int, new_content: str) -> Optional[PharmacopoeiaItem]:
        """
        更新指定条目的 content 字段（提交）。
        """
        update_sql = "UPDATE pharmacopoeia_items SET content = %s WHERE item_id = %s RETURNING item_id, volume, doc_id, name_cn, name_pinyin, name_en, category, content, created_at"
        with get_transaction_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(update_sql, (new_content, item_id))
                row = cur.fetchone()
                return PharmacopoeiaItem.from_db_record(row) if row else None
    
    @staticmethod
    def update_content_dry_run(item_id: int, new_content: str) -> Optional[PharmacopoeiaItem]:
        """
        事务内更新并回滚，不改变原值，用于测试更新。
        """
        try:
            with get_transaction_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE pharmacopoeia_items SET content = %s WHERE item_id = %s RETURNING item_id, volume, doc_id, name_cn, name_pinyin, name_en, category, content, created_at",
                        (new_content, item_id)
                    )
                    row = cur.fetchone()
                    # 模拟异常以触发回滚
                    raise RuntimeError("Dry-Run rollback")
        except RuntimeError:
            # 回滚后再查询原值返回
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT item_id, volume, doc_id, name_cn, name_pinyin, name_en, category, content, created_at FROM pharmacopoeia_items WHERE item_id = %s",
                        (item_id,)
                    )
                    row = cur.fetchone()
                    return PharmacopoeiaItem.from_db_record(row) if row else None
