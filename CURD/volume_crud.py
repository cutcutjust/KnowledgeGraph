# -*- coding: utf-8 -*-
"""
卷册CRUD操作
处理药典卷册（第一部、第二部、第三部、第四部）的增删改查
"""

from typing import Dict, List, Optional, Any, Union
import logging
from .base_crud import Neo4jCRUD, KnowledgeGraphCRUD

logger = logging.getLogger(__name__)


class VolumeCRUD(KnowledgeGraphCRUD):
    """卷册CRUD类"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.neo4j_crud = Neo4jCRUD("Volume")
    
    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        创建卷册
        
        Args:
            data: 包含卷册信息的字典
                - name: 卷册名称（如"第一部"）
                - volume_number: 卷号 (1/2/3/4) (可选，从name推导)
                - description: 描述 (可选)
                - year: 年份 (可选，默认2025)
        
        Returns:
            创建成功的卷册信息字典
        """
        try:
            # 验证必需字段
            if 'name' not in data or not data['name']:
                raise ValueError("缺少必需字段: name")
            
            # 检查卷册是否已存在
            existing = self.read(data['name'])
            if existing:
                raise ValueError(f"卷册 {data['name']} 已存在")
            
            # 从名称推导卷号
            volume_number = data.get('volume_number')
            if not volume_number:
                volume_number = self._extract_volume_number(data['name'])
            
            if volume_number not in [1, 2, 3, 4]:
                raise ValueError(f"无效的卷号: {volume_number}")
            
            # 创建卷册节点
            volume_props = {
                'name': data['name'],
                'volume_number': volume_number,
                'year': data.get('year', 2025)
            }
            
            # 添加可选字段
            if 'description' in data and data['description']:
                volume_props['description'] = data['description']
            
            volume_node = self.neo4j_crud.create_node(volume_props)
            if not volume_node:
                raise RuntimeError("创建卷册节点失败")
            
            # 创建与药典根节点的关系
            self._create_pharmacopoeia_relationship(data['name'])
            
            logger.info(f"成功创建卷册: {data['name']}")
            return volume_node
            
        except Exception as e:
            logger.error(f"创建卷册失败: {e}")
            raise
    
    def read(self, identifier: Union[str, int, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """
        读取卷册
        
        Args:
            identifier: 可以是卷册名称、卷号或包含查询条件的字典
        
        Returns:
            卷册信息字典或None
        """
        try:
            if isinstance(identifier, str):
                # 按名称查找
                volume = self.neo4j_crud.find_node({'name': identifier})
                return volume
            elif isinstance(identifier, int):
                # 按卷号查找
                volume = self.neo4j_crud.find_node({'volume_number': identifier})
                return volume
            elif isinstance(identifier, dict):
                # 按条件查找
                volume = self.neo4j_crud.find_node(identifier)
                return volume
            else:
                raise ValueError("无效的标识符类型")
                
        except Exception as e:
            logger.error(f"读取卷册失败: {e}")
            return None
    
    def update(self, identifier: Union[str, int, Dict[str, Any]], data: Dict[str, Any]) -> bool:
        """
        更新卷册
        
        Args:
            identifier: 标识符（卷册名、卷号或查询条件）
            data: 要更新的数据
        
        Returns:
            更新是否成功
        """
        try:
            # 获取现有记录
            existing = self.read(identifier)
            if not existing:
                logger.warning(f"未找到要更新的卷册: {identifier}")
                return False
            
            # 构建匹配条件
            if isinstance(identifier, str):
                match_props = {'name': identifier}
            elif isinstance(identifier, int):
                match_props = {'volume_number': identifier}
            else:
                match_props = identifier
            
            # 更新Neo4j节点
            success = self.neo4j_crud.update_node(match_props, data)
            
            if success:
                logger.info(f"成功更新卷册: {identifier}")
                
                # 如果更新了名称，需要重新创建药典关系
                if 'name' in data:
                    self._create_pharmacopoeia_relationship(data['name'])
            
            return success
            
        except Exception as e:
            logger.error(f"更新卷册失败: {e}")
            return False
    
    def delete(self, identifier: Union[str, int, Dict[str, Any]]) -> bool:
        """
        删除卷册
        
        Args:
            identifier: 标识符（卷册名、卷号或查询条件）
        
        Returns:
            删除是否成功
        """
        try:
            # 获取现有记录
            existing = self.read(identifier)
            if not existing:
                logger.warning(f"未找到要删除的卷册: {identifier}")
                return False
            
            # 检查是否有分类属于此卷册
            categories_count = self.get_categories_count(identifier)
            if categories_count > 0:
                logger.warning(f"卷册 {identifier} 下还有 {categories_count} 个分类，无法删除")
                return False
            
            # 构建删除条件
            if isinstance(identifier, str):
                delete_props = {'name': identifier}
            elif isinstance(identifier, int):
                delete_props = {'volume_number': identifier}
            else:
                delete_props = identifier
            
            # 删除Neo4j节点（包括所有关系）
            success = self.neo4j_crud.delete_node(delete_props)
            
            if success:
                logger.info(f"成功删除卷册: {identifier}")
            
            return success
            
        except Exception as e:
            logger.error(f"删除卷册失败: {e}")
            return False
    
    def list_all(self, limit: Optional[int] = None, offset: int = 0) -> List[Dict[str, Any]]:
        """
        列出所有卷册
        
        Args:
            limit: 限制返回数量
            offset: 偏移量（Neo4j中使用SKIP）
        
        Returns:
            卷册列表
        """
        try:
            query = "MATCH (v:Volume) RETURN v ORDER BY v.volume_number"
            
            if limit:
                query += f" SKIP {offset} LIMIT {limit}"
            
            result = self.neo4j.execute_query(query)
            return [dict(record['v']) for record in result] if result else []
            
        except Exception as e:
            logger.error(f"列出卷册失败: {e}")
            return []
    
    def search(self, conditions: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        搜索卷册
        
        Args:
            conditions: 搜索条件
                - volume_number: 卷号
                - name_pattern: 名称模糊匹配
                - year: 年份
        
        Returns:
            匹配的卷册列表
        """
        try:
            where_clauses = []
            params = {}
            
            # 精确匹配条件
            if 'volume_number' in conditions:
                where_clauses.append("v.volume_number = $volume_number")
                params['volume_number'] = conditions['volume_number']
            
            if 'year' in conditions:
                where_clauses.append("v.year = $year")
                params['year'] = conditions['year']
            
            # 模糊匹配条件
            if 'name_pattern' in conditions:
                where_clauses.append("v.name CONTAINS $name_pattern")
                params['name_pattern'] = conditions['name_pattern']
            
            # 构建查询
            query = "MATCH (v:Volume)"
            if where_clauses:
                query += " WHERE " + " AND ".join(where_clauses)
            query += " RETURN v ORDER BY v.volume_number"
            
            result = self.neo4j.execute_query(query, params)
            return [dict(record['v']) for record in result] if result else []
            
        except Exception as e:
            logger.error(f"搜索卷册失败: {e}")
            return []
    
    def get_categories_count(self, identifier: Union[str, int, Dict[str, Any]]) -> int:
        """
        获取卷册下的分类数量
        
        Args:
            identifier: 卷册标识符
        
        Returns:
            分类数量
        """
        try:
            # 构建匹配条件
            if isinstance(identifier, str):
                match_props = "v.name = $name"
                params = {'name': identifier}
            elif isinstance(identifier, int):
                match_props = "v.volume_number = $volume_number"
                params = {'volume_number': identifier}
            else:
                match_clauses = []
                params = {}
                for key, value in identifier.items():
                    match_clauses.append(f"v.{key} = ${key}")
                    params[key] = value
                match_props = " AND ".join(match_clauses)
            
            query = f"""
            MATCH (v:Volume) WHERE {match_props}
            MATCH (c:Category)-[:BELONGS_TO]->(v)
            RETURN COUNT(c) as count
            """
            
            result = self.neo4j.execute_query(query, params)
            return result[0]['count'] if result else 0
            
        except Exception as e:
            logger.error(f"获取卷册分类数量失败: {e}")
            return 0
    
    def get_categories(self, identifier: Union[str, int, Dict[str, Any]], 
                      limit: Optional[int] = None, offset: int = 0) -> List[Dict[str, Any]]:
        """
        获取卷册下的分类列表
        
        Args:
            identifier: 卷册标识符
            limit: 限制返回数量
            offset: 偏移量
        
        Returns:
            分类列表
        """
        try:
            # 构建匹配条件
            if isinstance(identifier, str):
                match_props = "v.name = $name"
                params = {'name': identifier}
            elif isinstance(identifier, int):
                match_props = "v.volume_number = $volume_number"
                params = {'volume_number': identifier}
            else:
                match_clauses = []
                params = {}
                for key, value in identifier.items():
                    match_clauses.append(f"v.{key} = ${key}")
                    params[key] = value
                match_props = " AND ".join(match_clauses)
            
            query = f"""
            MATCH (v:Volume) WHERE {match_props}
            MATCH (c:Category)-[:BELONGS_TO]->(v)
            RETURN c ORDER BY c.name
            """
            
            if limit:
                query += f" SKIP {offset} LIMIT {limit}"
            
            result = self.neo4j.execute_query(query, params)
            return [dict(record['c']) for record in result] if result else []
            
        except Exception as e:
            logger.error(f"获取卷册分类列表失败: {e}")
            return []
    
    def get_medicines_count(self, identifier: Union[str, int, Dict[str, Any]]) -> int:
        """
        获取卷册下的药品总数量
        
        Args:
            identifier: 卷册标识符
        
        Returns:
            药品数量
        """
        try:
            # 构建匹配条件
            if isinstance(identifier, str):
                match_props = "v.name = $name"
                params = {'name': identifier}
            elif isinstance(identifier, int):
                match_props = "v.volume_number = $volume_number"
                params = {'volume_number': identifier}
            else:
                match_clauses = []
                params = {}
                for key, value in identifier.items():
                    match_clauses.append(f"v.{key} = ${key}")
                    params[key] = value
                match_props = " AND ".join(match_clauses)
            
            query = f"""
            MATCH (v:Volume) WHERE {match_props}
            MATCH (c:Category)-[:BELONGS_TO]->(v)
            MATCH (m:Medicine)-[:BELONGS_TO]->(c)
            RETURN COUNT(m) as count
            """
            
            result = self.neo4j.execute_query(query, params)
            return result[0]['count'] if result else 0
            
        except Exception as e:
            logger.error(f"获取卷册药品数量失败: {e}")
            return 0
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取卷册统计信息
        
        Returns:
            统计信息字典
        """
        try:
            stats = {}
            
            # 总卷册数
            total_query = "MATCH (v:Volume) RETURN COUNT(v) as total"
            total_result = self.neo4j.execute_query(total_query)
            stats['total'] = total_result[0]['total'] if total_result else 0
            
            # 每个卷册的详细统计
            detail_query = """
            MATCH (v:Volume)
            OPTIONAL MATCH (c:Category)-[:BELONGS_TO]->(v)
            OPTIONAL MATCH (m:Medicine)-[:BELONGS_TO]->(c)
            RETURN v.name as volume_name, 
                   v.volume_number as volume_number,
                   COUNT(DISTINCT c) as category_count,
                   COUNT(DISTINCT m) as medicine_count
            ORDER BY v.volume_number
            """
            detail_result = self.neo4j.execute_query(detail_query)
            stats['volumes'] = []
            if detail_result:
                for record in detail_result:
                    stats['volumes'].append({
                        'name': record['volume_name'],
                        'volume_number': record['volume_number'],
                        'category_count': record['category_count'],
                        'medicine_count': record['medicine_count']
                    })
            
            return stats
            
        except Exception as e:
            logger.error(f"获取卷册统计信息失败: {e}")
            return {}
    
    def create_predefined_volumes(self) -> bool:
        """
        创建预定义的卷册（第一部、第二部、第三部、第四部）
        
        Returns:
            创建是否成功
        """
        try:
            # 预定义的卷册
            predefined_volumes = [
                {
                    'name': '第一部',
                    'volume_number': 1,
                    'description': '中药材和饮片、植物油脂和提取物、成方制剂和单味制剂',
                    'year': 2025
                },
                {
                    'name': '第二部',
                    'volume_number': 2,
                    'description': '化学药品',
                    'year': 2025
                },
                {
                    'name': '第三部',
                    'volume_number': 3,
                    'description': '生物制品、通则与指导原则',
                    'year': 2025
                },
                {
                    'name': '第四部',
                    'volume_number': 4,
                    'description': '通用技术要求和指导原则、药用辅料',
                    'year': 2025
                }
            ]
            
            created_count = 0
            for volume_data in predefined_volumes:
                try:
                    # 检查是否已存在
                    existing = self.read(volume_data['name'])
                    if existing:
                        logger.info(f"卷册已存在，跳过: {volume_data['name']}")
                        continue
                    
                    # 创建卷册
                    self.create(volume_data)
                    created_count += 1
                    
                except Exception as e:
                    logger.warning(f"创建卷册失败: {volume_data['name']} - {e}")
            
            logger.info(f"成功创建 {created_count} 个预定义卷册")
            return True
            
        except Exception as e:
            logger.error(f"创建预定义卷册失败: {e}")
            return False
    
    def create_pharmacopoeia_root(self) -> bool:
        """
        创建药典根节点
        
        Returns:
            创建是否成功
        """
        try:
            # 检查根节点是否已存在
            root_query = "MATCH (r:Pharmacopoeia {name: '中华人民共和国药典2025版'}) RETURN r"
            existing = self.neo4j.execute_query(root_query)
            
            if existing:
                logger.info("药典根节点已存在")
                return True
            
            # 创建根节点
            create_query = """
            CREATE (r:Pharmacopoeia {
                name: '中华人民共和国药典2025版',
                year: 2025,
                edition: '2025版',
                description: '中华人民共和国药典2025版，包含四部内容'
            })
            RETURN r
            """
            
            result = self.neo4j.execute_query(create_query)
            if result:
                logger.info("成功创建药典根节点")
                return True
            else:
                logger.error("创建药典根节点失败")
                return False
                
        except Exception as e:
            logger.error(f"创建药典根节点失败: {e}")
            return False
    
    def _extract_volume_number(self, name: str) -> int:
        """从卷册名称提取卷号"""
        volume_mapping = {
            '第一部': 1, '一部': 1, '1部': 1,
            '第二部': 2, '二部': 2, '2部': 2,
            '第三部': 3, '三部': 3, '3部': 3,
            '第四部': 4, '四部': 4, '4部': 4
        }
        
        for key, value in volume_mapping.items():
            if key in name:
                return value
        
        # 尝试从数字提取
        import re
        match = re.search(r'(\d+)', name)
        if match:
            num = int(match.group(1))
            if 1 <= num <= 4:
                return num
        
        raise ValueError(f"无法从名称 '{name}' 提取有效的卷号")
    
    def _create_pharmacopoeia_relationship(self, volume_name: str):
        """创建与药典根节点的关系"""
        try:
            # 确保药典根节点存在
            self.create_pharmacopoeia_root()
            
            # 删除现有的BELONGS_TO关系
            delete_query = """
            MATCH (v:Volume {name: $name})-[r:BELONGS_TO]->()
            DELETE r
            """
            self.neo4j.execute_query(delete_query, {'name': volume_name})
            
            # 创建新的关系
            create_query = """
            MATCH (v:Volume {name: $name})
            MATCH (r:Pharmacopoeia {name: '中华人民共和国药典2025版'})
            MERGE (v)-[:BELONGS_TO]->(r)
            """
            self.neo4j.execute_query(create_query, {'name': volume_name})
            
        except Exception as e:
            logger.warning(f"创建药典关系失败: {e}")
    
    def close(self):
        """关闭所有连接"""
        super().close()
        if hasattr(self, 'neo4j_crud'):
            self.neo4j_crud.close()
