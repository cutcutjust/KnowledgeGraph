# -*- coding: utf-8 -*-
"""
分类CRUD操作
处理药典中的分类节点（如药材和饮片、化学药品等）的增删改查
"""

from typing import Dict, List, Optional, Any, Union
import logging
from .base_crud import Neo4jCRUD, KnowledgeGraphCRUD

logger = logging.getLogger(__name__)


class CategoryCRUD(KnowledgeGraphCRUD):
    """分类CRUD类"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.neo4j_crud = Neo4jCRUD("Category")
    
    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        创建分类
        
        Args:
            data: 包含分类信息的字典
                - name: 分类名称
                - volume: 所属卷号 (1/2/3/4)
                - range_start: 起始doc_id (可选)
                - range_end: 结束doc_id (可选)
                - description: 描述 (可选)
        
        Returns:
            创建成功的分类信息字典
        """
        try:
            # 验证必需字段
            required_fields = ['name', 'volume']
            for field in required_fields:
                if field not in data or data[field] is None:
                    raise ValueError(f"缺少必需字段: {field}")
            
            # 检查分类是否已存在
            existing = self.read({'name': data['name'], 'volume': data['volume']})
            if existing:
                raise ValueError(f"分类 {data['name']} (第{data['volume']}部) 已存在")
            
            # 验证卷号
            if data['volume'] not in [1, 2, 3, 4]:
                raise ValueError(f"无效的卷号: {data['volume']}")
            
            # 创建分类节点
            category_props = {
                'name': data['name'],
                'volume': data['volume']
            }
            
            # 添加可选字段
            if 'range_start' in data and data['range_start'] is not None:
                category_props['range_start'] = data['range_start']
            if 'range_end' in data and data['range_end'] is not None:
                category_props['range_end'] = data['range_end']
            if 'description' in data and data['description']:
                category_props['description'] = data['description']
            
            category_node = self.neo4j_crud.create_node(category_props)
            if not category_node:
                raise RuntimeError("创建分类节点失败")
            
            # 创建与卷的关系
            self._create_volume_relationship(data['name'], data['volume'])
            
            logger.info(f"成功创建分类: {data['name']} (第{data['volume']}部)")
            return category_node
            
        except Exception as e:
            logger.error(f"创建分类失败: {e}")
            raise
    
    def read(self, identifier: Union[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """
        读取分类
        
        Args:
            identifier: 可以是分类名称或包含查询条件的字典
        
        Returns:
            分类信息字典或None
        """
        try:
            if isinstance(identifier, str):
                # 按名称查找（可能有多个卷的同名分类）
                categories = self.neo4j_crud.find_nodes({'name': identifier})
                return categories[0] if categories else None
            elif isinstance(identifier, dict):
                # 按条件查找
                category = self.neo4j_crud.find_node(identifier)
                return category
            else:
                raise ValueError("无效的标识符类型")
                
        except Exception as e:
            logger.error(f"读取分类失败: {e}")
            return None
    
    def update(self, identifier: Union[str, Dict[str, Any]], data: Dict[str, Any]) -> bool:
        """
        更新分类
        
        Args:
            identifier: 标识符（分类名或查询条件）
            data: 要更新的数据
        
        Returns:
            更新是否成功
        """
        try:
            # 获取现有记录
            existing = self.read(identifier)
            if not existing:
                logger.warning(f"未找到要更新的分类: {identifier}")
                return False
            
            # 构建匹配条件
            if isinstance(identifier, str):
                match_props = {'name': identifier}
            else:
                match_props = identifier
            
            # 更新Neo4j节点
            success = self.neo4j_crud.update_node(match_props, data)
            
            if success:
                logger.info(f"成功更新分类: {identifier}")
                
                # 如果更新了卷号，需要重新创建卷关系
                if 'volume' in data:
                    updated_category = self.read(identifier)
                    if updated_category:
                        self._create_volume_relationship(
                            updated_category['name'], 
                            updated_category['volume']
                        )
            
            return success
            
        except Exception as e:
            logger.error(f"更新分类失败: {e}")
            return False
    
    def delete(self, identifier: Union[str, Dict[str, Any]]) -> bool:
        """
        删除分类
        
        Args:
            identifier: 标识符（分类名或查询条件）
        
        Returns:
            删除是否成功
        """
        try:
            # 获取现有记录
            existing = self.read(identifier)
            if not existing:
                logger.warning(f"未找到要删除的分类: {identifier}")
                return False
            
            # 检查是否有药品属于此分类
            medicines_count = self.get_medicines_count(identifier)
            if medicines_count > 0:
                logger.warning(f"分类 {identifier} 下还有 {medicines_count} 个药品，无法删除")
                return False
            
            # 构建删除条件
            if isinstance(identifier, str):
                delete_props = {'name': identifier}
            else:
                delete_props = identifier
            
            # 删除Neo4j节点（包括所有关系）
            success = self.neo4j_crud.delete_node(delete_props)
            
            if success:
                logger.info(f"成功删除分类: {identifier}")
            
            return success
            
        except Exception as e:
            logger.error(f"删除分类失败: {e}")
            return False
    
    def list_all(self, limit: Optional[int] = None, offset: int = 0) -> List[Dict[str, Any]]:
        """
        列出所有分类
        
        Args:
            limit: 限制返回数量
            offset: 偏移量（Neo4j中使用SKIP）
        
        Returns:
            分类列表
        """
        try:
            query = "MATCH (c:Category) RETURN c ORDER BY c.volume, c.name"
            
            if limit:
                query += f" SKIP {offset} LIMIT {limit}"
            
            result = self.neo4j.execute_query(query)
            return [dict(record['c']) for record in result] if result else []
            
        except Exception as e:
            logger.error(f"列出分类失败: {e}")
            return []
    
    def search(self, conditions: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        搜索分类
        
        Args:
            conditions: 搜索条件
                - volume: 卷号
                - name_pattern: 名称模糊匹配
                - has_range: 是否有范围设置
        
        Returns:
            匹配的分类列表
        """
        try:
            where_clauses = []
            params = {}
            
            # 精确匹配条件
            if 'volume' in conditions:
                where_clauses.append("c.volume = $volume")
                params['volume'] = conditions['volume']
            
            # 模糊匹配条件
            if 'name_pattern' in conditions:
                where_clauses.append("c.name CONTAINS $name_pattern")
                params['name_pattern'] = conditions['name_pattern']
            
            # 范围条件
            if 'has_range' in conditions:
                if conditions['has_range']:
                    where_clauses.append("EXISTS(c.range_start) AND EXISTS(c.range_end)")
                else:
                    where_clauses.append("NOT EXISTS(c.range_start) OR NOT EXISTS(c.range_end)")
            
            # 构建查询
            query = "MATCH (c:Category)"
            if where_clauses:
                query += " WHERE " + " AND ".join(where_clauses)
            query += " RETURN c ORDER BY c.volume, c.name"
            
            result = self.neo4j.execute_query(query, params)
            return [dict(record['c']) for record in result] if result else []
            
        except Exception as e:
            logger.error(f"搜索分类失败: {e}")
            return []
    
    def get_by_volume(self, volume: int) -> List[Dict[str, Any]]:
        """
        获取指定卷的所有分类
        
        Args:
            volume: 卷号 (1/2/3/4)
        
        Returns:
            该卷的分类列表
        """
        try:
            return self.search({'volume': volume})
        except Exception as e:
            logger.error(f"获取第{volume}部分类失败: {e}")
            return []
    
    def get_medicines_count(self, identifier: Union[str, Dict[str, Any]]) -> int:
        """
        获取分类下的药品数量
        
        Args:
            identifier: 分类标识符
        
        Returns:
            药品数量
        """
        try:
            # 构建匹配条件
            if isinstance(identifier, str):
                match_props = "c.name = $name"
                params = {'name': identifier}
            else:
                match_clauses = []
                params = {}
                for key, value in identifier.items():
                    match_clauses.append(f"c.{key} = ${key}")
                    params[key] = value
                match_props = " AND ".join(match_clauses)
            
            query = f"""
            MATCH (c:Category) WHERE {match_props}
            MATCH (m:Medicine)-[:BELONGS_TO]->(c)
            RETURN COUNT(m) as count
            """
            
            result = self.neo4j.execute_query(query, params)
            return result[0]['count'] if result else 0
            
        except Exception as e:
            logger.error(f"获取分类药品数量失败: {e}")
            return 0
    
    def get_medicines(self, identifier: Union[str, Dict[str, Any]], 
                     limit: Optional[int] = None, offset: int = 0) -> List[Dict[str, Any]]:
        """
        获取分类下的药品列表
        
        Args:
            identifier: 分类标识符
            limit: 限制返回数量
            offset: 偏移量
        
        Returns:
            药品列表
        """
        try:
            # 构建匹配条件
            if isinstance(identifier, str):
                match_props = "c.name = $name"
                params = {'name': identifier}
            else:
                match_clauses = []
                params = {}
                for key, value in identifier.items():
                    match_clauses.append(f"c.{key} = ${key}")
                    params[key] = value
                match_props = " AND ".join(match_clauses)
            
            query = f"""
            MATCH (c:Category) WHERE {match_props}
            MATCH (m:Medicine)-[:BELONGS_TO]->(c)
            RETURN m ORDER BY m.doc_id
            """
            
            if limit:
                query += f" SKIP {offset} LIMIT {limit}"
            
            result = self.neo4j.execute_query(query, params)
            return [dict(record['m']) for record in result] if result else []
            
        except Exception as e:
            logger.error(f"获取分类药品列表失败: {e}")
            return []
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取分类统计信息
        
        Returns:
            统计信息字典
        """
        try:
            stats = {}
            
            # 总分类数
            total_query = "MATCH (c:Category) RETURN COUNT(c) as total"
            total_result = self.neo4j.execute_query(total_query)
            stats['total'] = total_result[0]['total'] if total_result else 0
            
            # 按卷统计分类数
            volume_query = """
            MATCH (c:Category)
            RETURN c.volume as volume, COUNT(c) as count
            ORDER BY c.volume
            """
            volume_result = self.neo4j.execute_query(volume_query)
            stats['by_volume'] = {}
            if volume_result:
                for record in volume_result:
                    volume = record['volume']
                    count = record['count']
                    stats['by_volume'][f"第{volume}部"] = count
            
            # 每个分类的药品数量
            category_query = """
            MATCH (c:Category)
            OPTIONAL MATCH (m:Medicine)-[:BELONGS_TO]->(c)
            RETURN c.name as category, c.volume as volume, COUNT(m) as medicine_count
            ORDER BY c.volume, c.name
            """
            category_result = self.neo4j.execute_query(category_query)
            stats['categories'] = []
            if category_result:
                for record in category_result:
                    stats['categories'].append({
                        'name': record['category'],
                        'volume': record['volume'],
                        'medicine_count': record['medicine_count']
                    })
            
            return stats
            
        except Exception as e:
            logger.error(f"获取分类统计信息失败: {e}")
            return {}
    
    def create_predefined_categories(self) -> bool:
        """
        创建预定义的分类（基于文档中的分类信息）
        
        Returns:
            创建是否成功
        """
        try:
            # 预定义的分类映射
            predefined_categories = {
                1: [
                    ("药材和饮片", 49155, 49770),
                    ("植物油脂和提取物", 49771, 49817),
                    ("成方制剂和单味制剂", 49818, 51433),
                ],
                2: [
                    ("化学药品第一部分", 51439, 54183),
                    ("化学药品第二部分", 54184, 54215),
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
            
            created_count = 0
            for volume, categories in predefined_categories.items():
                for name, range_start, range_end in categories:
                    try:
                        # 检查是否已存在
                        existing = self.read({'name': name, 'volume': volume})
                        if existing:
                            logger.info(f"分类已存在，跳过: {name} (第{volume}部)")
                            continue
                        
                        # 创建分类
                        data = {
                            'name': name,
                            'volume': volume,
                            'range_start': range_start,
                            'range_end': range_end,
                            'description': f"第{volume}部 {name} (doc_id: {range_start}-{range_end})"
                        }
                        
                        self.create(data)
                        created_count += 1
                        
                    except Exception as e:
                        logger.warning(f"创建分类失败: {name} (第{volume}部) - {e}")
            
            logger.info(f"成功创建 {created_count} 个预定义分类")
            return True
            
        except Exception as e:
            logger.error(f"创建预定义分类失败: {e}")
            return False
    
    def _create_volume_relationship(self, category_name: str, volume: int):
        """创建与卷的关系"""
        try:
            # 删除现有的BELONGS_TO关系
            delete_query = """
            MATCH (c:Category {name: $name, volume: $volume})-[r:BELONGS_TO]->()
            DELETE r
            """
            self.neo4j.execute_query(delete_query, {'name': category_name, 'volume': volume})
            
            # 创建新的关系
            volume_name = self._get_volume_name(volume)
            create_query = """
            MATCH (c:Category {name: $name, volume: $volume})
            MATCH (v:Volume {name: $volume_name})
            MERGE (c)-[:BELONGS_TO]->(v)
            """
            self.neo4j.execute_query(create_query, {
                'name': category_name,
                'volume': volume,
                'volume_name': volume_name
            })
            
        except Exception as e:
            logger.warning(f"创建卷关系失败: {e}")
    
    def _get_volume_name(self, volume: int) -> str:
        """获取卷名"""
        volume_names = {1: "第一部", 2: "第二部", 3: "第三部", 4: "第四部"}
        return volume_names.get(volume, f"第{volume}部")
    
    def close(self):
        """关闭所有连接"""
        super().close()
        if hasattr(self, 'neo4j_crud'):
            self.neo4j_crud.close()
