# -*- coding: utf-8 -*-
"""
药品条目CRUD操作
处理药典中的药品、制剂、辅料等条目的增删改查
"""

import re
from typing import Dict, List, Optional, Any, Union
import logging
from .base_crud import Neo4jCRUD, PostgresCRUD, KnowledgeGraphCRUD

logger = logging.getLogger(__name__)


class MedicineCRUD(KnowledgeGraphCRUD):
    """药品条目CRUD类"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.postgres_crud = PostgresCRUD("pharmacopoeia_items")
        self.neo4j_crud = Neo4jCRUD("Medicine")
    
    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        创建药品条目
        
        Args:
            data: 包含药品信息的字典
                - volume: 卷号 (1/2/3/4)
                - doc_id: 文档ID
                - name_cn: 中文名
                - name_pinyin: 拼音名 (可选)
                - name_en: 英文名 (可选)
                - category: 分类
                - content: 详细内容 (可选)
        
        Returns:
            创建成功的药品信息字典
        """
        try:
            # 验证必需字段
            required_fields = ['volume', 'doc_id', 'name_cn', 'category']
            for field in required_fields:
                if field not in data or data[field] is None:
                    raise ValueError(f"缺少必需字段: {field}")
            
            # 检查doc_id是否已存在
            existing = self.read(data['doc_id'])
            if existing:
                raise ValueError(f"doc_id {data['doc_id']} 已存在")
            
            # 插入到PostgreSQL
            postgres_id = self.postgres_crud.insert_record(data)
            if not postgres_id:
                raise RuntimeError("插入PostgreSQL失败")
            
            # 确保数据已提交（添加小延迟）
            import time
            time.sleep(0.1)
            
            # 创建Neo4j节点
            neo4j_props = {
                'doc_id': str(data['doc_id']),
                'name': data['name_cn'],
                'edition': self._get_volume_name(data['volume']),
                'category': data['category']
            }
            
            # 添加可选字段
            if data.get('name_pinyin'):
                neo4j_props['name_pinyin'] = data['name_pinyin']
            if data.get('name_en'):
                neo4j_props['name_en'] = data['name_en']
            if data.get('content'):
                neo4j_props['content'] = data['content']
            
            neo4j_node = self.neo4j_crud.create_node(neo4j_props)
            if not neo4j_node:
                # 回滚PostgreSQL插入
                self.postgres_crud.delete_records({'item_id': postgres_id})
                raise RuntimeError("创建Neo4j节点失败")
            
            # 创建与分类的关系
            self._create_category_relationship(data['doc_id'], data['volume'], data['category'])
            
            # 处理通则关联
            if data.get('content'):
                self._process_common_rules(data['doc_id'], data['content'])
            
            logger.info(f"成功创建药品条目: {data['name_cn']} (doc_id: {data['doc_id']})")
            
            # 尝试读取创建的记录，如果失败则返回原始数据
            try:
                created_record = self.read(data['doc_id'])
                if created_record:
                    return created_record
                else:
                    logger.warning(f"读取新创建的药品失败，返回原始数据: doc_id={data['doc_id']}")
                    return data
            except Exception as e:
                logger.warning(f"读取新创建的药品时出错: {e}，返回原始数据")
                return data
            
        except Exception as e:
            logger.error(f"创建药品条目失败: {e}")
            raise
    
    def read(self, identifier: Union[str, int, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """
        读取药品条目
        
        Args:
            identifier: 可以是doc_id、item_id或包含查询条件的字典
        
        Returns:
            药品信息字典或None
        """
        try:
            if isinstance(identifier, (str, int)):
                # 尝试按doc_id查找
                conditions = {'doc_id': int(identifier)}
            elif isinstance(identifier, dict):
                conditions = identifier
            else:
                raise ValueError("无效的标识符类型")
            
            records = self.postgres_crud.select_records(conditions, limit=1)
            if not records:
                return None
            
            record = records[0]
            
            # 获取Neo4j节点信息（可选，用于获取额外属性）
            neo4j_node = self.neo4j_crud.find_node({'doc_id': str(record['doc_id'])})
            if neo4j_node:
                # 合并Neo4j的额外信息
                record['neo4j_properties'] = neo4j_node
            
            return record
            
        except Exception as e:
            logger.error(f"读取药品条目失败: {e}")
            return None
    
    def update(self, identifier: Union[str, int, Dict[str, Any]], data: Dict[str, Any]) -> bool:
        """
        更新药品条目
        
        Args:
            identifier: 标识符（doc_id或查询条件）
            data: 要更新的数据
        
        Returns:
            更新是否成功
        """
        try:
            # 获取现有记录
            existing = self.read(identifier)
            if not existing:
                logger.warning(f"未找到要更新的记录: {identifier}")
                return False
            
            doc_id = existing['doc_id']
            
            # 更新PostgreSQL
            if isinstance(identifier, (str, int)):
                conditions = {'doc_id': int(identifier)}
            else:
                conditions = identifier
            
            postgres_success = self.postgres_crud.update_records(conditions, data)
            if not postgres_success:
                return False
            
            # 更新Neo4j节点
            neo4j_updates = {}
            if 'name_cn' in data:
                neo4j_updates['name'] = data['name_cn']
            if 'volume' in data:
                neo4j_updates['edition'] = self._get_volume_name(data['volume'])
            if 'category' in data:
                neo4j_updates['category'] = data['category']
            if 'name_pinyin' in data:
                neo4j_updates['name_pinyin'] = data['name_pinyin']
            if 'name_en' in data:
                neo4j_updates['name_en'] = data['name_en']
            if 'content' in data:
                neo4j_updates['content'] = data['content']
            
            if neo4j_updates:
                neo4j_success = self.neo4j_crud.update_node(
                    {'doc_id': str(doc_id)}, 
                    neo4j_updates
                )
                if not neo4j_success:
                    logger.warning(f"Neo4j节点更新失败，但PostgreSQL更新成功: doc_id={doc_id}")
            
            # 如果更新了分类，需要重新创建分类关系
            if 'category' in data or 'volume' in data:
                updated_record = self.read(doc_id)
                if updated_record:
                    self._create_category_relationship(
                        doc_id, 
                        updated_record['volume'], 
                        updated_record['category']
                    )
            
            # 如果更新了内容，重新处理通则关联
            if 'content' in data:
                self._process_common_rules(doc_id, data['content'])
            
            logger.info(f"成功更新药品条目: doc_id={doc_id}")
            return True
            
        except Exception as e:
            logger.error(f"更新药品条目失败: {e}")
            return False
    
    def delete(self, identifier: Union[str, int, Dict[str, Any]]) -> bool:
        """
        删除药品条目
        
        Args:
            identifier: 标识符（doc_id或查询条件）
        
        Returns:
            删除是否成功
        """
        try:
            # 获取现有记录
            existing = self.read(identifier)
            if not existing:
                logger.warning(f"未找到要删除的记录: {identifier}")
                return False
            
            doc_id = existing['doc_id']
            
            # 删除Neo4j节点（包括所有关系）
            neo4j_success = self.neo4j_crud.delete_node({'doc_id': str(doc_id)})
            
            # 删除PostgreSQL记录
            if isinstance(identifier, (str, int)):
                conditions = {'doc_id': int(identifier)}
            else:
                conditions = identifier
            
            postgres_success = self.postgres_crud.delete_records(conditions)
            
            if postgres_success:
                logger.info(f"成功删除药品条目: doc_id={doc_id}")
                if not neo4j_success:
                    logger.warning(f"PostgreSQL删除成功，但Neo4j节点删除失败: doc_id={doc_id}")
                return True
            else:
                return False
            
        except Exception as e:
            logger.error(f"删除药品条目失败: {e}")
            return False
    
    def list_all(self, limit: Optional[int] = None, offset: int = 0) -> List[Dict[str, Any]]:
        """
        列出所有药品条目
        
        Args:
            limit: 限制返回数量
            offset: 偏移量
        
        Returns:
            药品条目列表
        """
        try:
            return self.postgres_crud.select_records(limit=limit, offset=offset)
        except Exception as e:
            logger.error(f"列出药品条目失败: {e}")
            return []
    
    def search(self, conditions: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        搜索药品条目
        
        Args:
            conditions: 搜索条件
                - volume: 卷号
                - category: 分类
                - name_pattern: 名称模糊匹配
                - content_pattern: 内容模糊匹配
        
        Returns:
            匹配的药品条目列表
        """
        try:
            # 构建基础查询条件
            base_conditions = {}
            for key in ['volume', 'category', 'doc_id']:
                if key in conditions:
                    base_conditions[key] = conditions[key]
            
            # 如果有模糊匹配条件，需要使用原始SQL
            if 'name_pattern' in conditions or 'content_pattern' in conditions:
                return self._search_with_patterns(conditions)
            else:
                return self.postgres_crud.select_records(base_conditions)
                
        except Exception as e:
            logger.error(f"搜索药品条目失败: {e}")
            return []
    
    def search_by_common_rule(self, rule_code: str) -> List[Dict[str, Any]]:
        """
        根据通则编号搜索相关药品
        
        Args:
            rule_code: 通则编号（如"0238", "3124"）
        
        Returns:
            引用该通则的药品列表
        """
        try:
            # 标准化通则编号
            code_normalized = rule_code.zfill(4)
            
            # 使用Neo4j查询关系
            query = """
            MATCH (rule:Medicine)-[:REFER_TO]-(medicine:Medicine)
            WHERE rule.name CONTAINS $rule_code OR rule.doc_id CONTAINS $rule_code
            RETURN DISTINCT medicine.doc_id as doc_id
            """
            
            result = self.neo4j.execute_query(query, {'rule_code': code_normalized})
            if not result:
                return []
            
            # 获取详细信息
            medicines = []
            for record in result:
                doc_id = record['doc_id']
                medicine = self.read(doc_id)
                if medicine:
                    medicines.append(medicine)
            
            return medicines
            
        except Exception as e:
            logger.error(f"根据通则搜索药品失败: {e}")
            return []
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取药品条目统计信息
        
        Returns:
            统计信息字典
        """
        try:
            stats = {}
            
            # 总数统计
            total_query = "SELECT COUNT(*) as total FROM pharmacopoeia_items"
            total_result = self.postgres_crud.execute_query(total_query)
            stats['total'] = total_result[0][0] if total_result else 0
            
            # 按卷分组统计
            volume_query = """
            SELECT volume, COUNT(*) as count 
            FROM pharmacopoeia_items 
            GROUP BY volume 
            ORDER BY volume
            """
            volume_result = self.postgres_crud.execute_query(volume_query)
            stats['by_volume'] = {f"第{row[0]}部": row[1] for row in volume_result} if volume_result else {}
            
            # 按分类统计
            category_query = """
            SELECT category, COUNT(*) as count 
            FROM pharmacopoeia_items 
            GROUP BY category 
            ORDER BY count DESC
            """
            category_result = self.postgres_crud.execute_query(category_query)
            stats['by_category'] = {row[0]: row[1] for row in category_result} if category_result else {}
            
            return stats
            
        except Exception as e:
            logger.error(f"获取统计信息失败: {e}")
            return {}
    
    def _get_volume_name(self, volume: int) -> str:
        """获取卷名"""
        volume_names = {1: "第一部", 2: "第二部", 3: "第三部", 4: "第四部"}
        return volume_names.get(volume, f"第{volume}部")
    
    def _create_category_relationship(self, doc_id: int, volume: int, category: str):
        """创建与分类的关系"""
        try:
            # 删除现有的BELONGS_TO关系
            delete_query = """
            MATCH (m:Medicine {doc_id: $doc_id})-[r:BELONGS_TO]->()
            DELETE r
            """
            self.neo4j.execute_query(delete_query, {'doc_id': str(doc_id)})
            
            # 创建新的关系
            create_query = """
            MATCH (m:Medicine {doc_id: $doc_id})
            MATCH (c:Category {name: $category, volume: $volume})
            MERGE (m)-[:BELONGS_TO]->(c)
            """
            self.neo4j.execute_query(create_query, {
                'doc_id': str(doc_id),
                'category': category,
                'volume': volume
            })
            
        except Exception as e:
            logger.warning(f"创建分类关系失败: {e}")
    
    def _process_common_rules(self, doc_id: int, content: str):
        """处理通则关联"""
        try:
            if not content:
                return
            
            # 删除现有的REFER_TO关系
            delete_query = """
            MATCH (m:Medicine {doc_id: $doc_id})-[r:REFER_TO]->()
            DELETE r
            """
            self.neo4j.execute_query(delete_query, {'doc_id': str(doc_id)})
            
            # 查找通则引用
            codes = set(re.findall(r"通则[\s\u3000]*([0-9０-９]{3,4})", content))
            
            for raw_code in codes:
                # 标准化编号
                code = str(raw_code).translate(str.maketrans("０１２３４５６７８９", "0123456789"))
                code4 = code.zfill(4)
                
                # 查找对应的通则节点
                rule_query = """
                MATCH (rule:Medicine)
                WHERE rule.name =~ $pattern AND (rule.category CONTAINS '通则' OR rule.category CONTAINS '指导原则')
                RETURN rule.doc_id as rule_doc_id
                LIMIT 1
                """
                pattern = f".*{code4}.*|.*{code4.lstrip('0')}.*"
                
                rule_result = self.neo4j.execute_query(rule_query, {'pattern': pattern})
                
                if rule_result:
                    rule_doc_id = rule_result[0]['rule_doc_id']
                    
                    # 创建引用关系
                    create_rel_query = """
                    MATCH (m:Medicine {doc_id: $doc_id})
                    MATCH (r:Medicine {doc_id: $rule_doc_id})
                    MERGE (m)-[:REFER_TO]->(r)
                    """
                    self.neo4j.execute_query(create_rel_query, {
                        'doc_id': str(doc_id),
                        'rule_doc_id': rule_doc_id
                    })
                    
        except Exception as e:
            logger.warning(f"处理通则关联失败: {e}")
    
    def _search_with_patterns(self, conditions: Dict[str, Any]) -> List[Dict[str, Any]]:
        """使用模糊匹配进行搜索"""
        try:
            where_clauses = []
            params = []
            
            # 精确匹配条件
            for key in ['volume', 'category', 'doc_id']:
                if key in conditions:
                    where_clauses.append(f"{key} = %s")
                    params.append(conditions[key])
            
            # 模糊匹配条件
            if 'name_pattern' in conditions:
                where_clauses.append("name_cn ILIKE %s")
                params.append(f"%{conditions['name_pattern']}%")
            
            if 'content_pattern' in conditions:
                where_clauses.append("content ILIKE %s")
                params.append(f"%{conditions['content_pattern']}%")
            
            # 构建查询
            query = "SELECT * FROM pharmacopoeia_items"
            if where_clauses:
                query += " WHERE " + " AND ".join(where_clauses)
            
            query += " ORDER BY doc_id"
            
            # 添加限制
            if 'limit' in conditions:
                query += f" LIMIT {conditions['limit']}"
            
            result = self.postgres_crud.execute_query(query, tuple(params))
            if not result:
                return []
            
            # 获取列名并转换为字典
            from Postgres.connection import get_connection
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT * FROM pharmacopoeia_items LIMIT 0")
                    column_names = [desc[0] for desc in cur.description]
            
            return [dict(zip(column_names, row)) for row in result]
            
        except Exception as e:
            logger.error(f"模糊搜索失败: {e}")
            return []
    
    def close(self):
        """关闭所有连接"""
        super().close()
        if hasattr(self, 'postgres_crud'):
            self.postgres_crud.close()
        if hasattr(self, 'neo4j_crud'):
            self.neo4j_crud.close()
