# -*- coding: utf-8 -*-
"""
关系CRUD操作
处理知识图谱中各种关系的增删改查，包括：
- BELONGS_TO: 归属关系（药品->分类，分类->卷册，卷册->药典）
- REFER_TO: 引用关系（药品->通则）
- 其他自定义关系
"""

from typing import Dict, List, Optional, Any, Union, Tuple
import logging
from .base_crud import KnowledgeGraphCRUD

logger = logging.getLogger(__name__)


class RelationshipCRUD(KnowledgeGraphCRUD):
    """关系CRUD类"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
    
    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        创建关系
        
        Args:
            data: 包含关系信息的字典
                - from_node: 起始节点信息 {label: str, properties: dict}
                - to_node: 目标节点信息 {label: str, properties: dict}
                - relationship_type: 关系类型
                - properties: 关系属性 (可选)
        
        Returns:
            创建成功的关系信息字典
        """
        try:
            # 验证必需字段
            required_fields = ['from_node', 'to_node', 'relationship_type']
            for field in required_fields:
                if field not in data or data[field] is None:
                    raise ValueError(f"缺少必需字段: {field}")
            
            from_node = data['from_node']
            to_node = data['to_node']
            rel_type = data['relationship_type']
            rel_props = data.get('properties', {})
            
            # 验证节点信息
            if 'label' not in from_node or 'properties' not in from_node:
                raise ValueError("from_node必须包含label和properties")
            if 'label' not in to_node or 'properties' not in to_node:
                raise ValueError("to_node必须包含label和properties")
            
            # 检查关系是否已存在
            existing = self.read({
                'from_node': from_node,
                'to_node': to_node,
                'relationship_type': rel_type
            })
            if existing:
                logger.warning(f"关系已存在: {from_node['label']} -> {to_node['label']} ({rel_type})")
                return existing
            
            # 创建关系
            success = self._create_relationship(from_node, to_node, rel_type, rel_props)
            if not success:
                raise RuntimeError("创建关系失败")
            
            logger.info(f"成功创建关系: {from_node['label']} -> {to_node['label']} ({rel_type})")
            
            # 返回创建的关系信息
            return {
                'from_node': from_node,
                'to_node': to_node,
                'relationship_type': rel_type,
                'properties': rel_props
            }
            
        except Exception as e:
            logger.error(f"创建关系失败: {e}")
            raise
    
    def read(self, identifier: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        读取关系
        
        Args:
            identifier: 关系标识信息
                - from_node: 起始节点信息 (可选)
                - to_node: 目标节点信息 (可选)
                - relationship_type: 关系类型 (可选)
                - relationship_id: 关系ID (可选，如果支持)
        
        Returns:
            关系信息字典或None
        """
        try:
            relationships = self.search(identifier)
            return relationships[0] if relationships else None
            
        except Exception as e:
            logger.error(f"读取关系失败: {e}")
            return None
    
    def update(self, identifier: Dict[str, Any], data: Dict[str, Any]) -> bool:
        """
        更新关系属性
        
        Args:
            identifier: 关系标识信息
            data: 要更新的关系属性
        
        Returns:
            更新是否成功
        """
        try:
            # 获取现有关系
            existing = self.read(identifier)
            if not existing:
                logger.warning(f"未找到要更新的关系: {identifier}")
                return False
            
            # 构建更新查询
            from_node = identifier.get('from_node', existing['from_node'])
            to_node = identifier.get('to_node', existing['to_node'])
            rel_type = identifier.get('relationship_type', existing['relationship_type'])
            
            # 构建匹配条件
            from_match = self._build_node_match_clause('from', from_node)
            to_match = self._build_node_match_clause('to', to_node)
            
            # 构建SET子句
            set_clauses = []
            params = {}
            
            # 添加节点匹配参数
            params.update(self._build_node_match_params('from', from_node))
            params.update(self._build_node_match_params('to', to_node))
            
            # 添加更新参数
            for key, value in data.items():
                set_clauses.append(f"r.{key} = $update_{key}")
                params[f"update_{key}"] = value
            
            if not set_clauses:
                logger.warning("没有要更新的属性")
                return False
            
            query = f"""
            MATCH (from:{from_node['label']}) WHERE {from_match}
            MATCH (to:{to_node['label']}) WHERE {to_match}
            MATCH (from)-[r:{rel_type}]->(to)
            SET {', '.join(set_clauses)}
            RETURN r
            """
            
            result = self.neo4j.execute_query(query, params)
            success = result is not None and len(result) > 0
            
            if success:
                logger.info(f"成功更新关系: {from_node['label']} -> {to_node['label']} ({rel_type})")
            
            return success
            
        except Exception as e:
            logger.error(f"更新关系失败: {e}")
            return False
    
    def delete(self, identifier: Dict[str, Any]) -> bool:
        """
        删除关系
        
        Args:
            identifier: 关系标识信息
        
        Returns:
            删除是否成功
        """
        try:
            # 获取现有关系
            existing = self.read(identifier)
            if not existing:
                logger.warning(f"未找到要删除的关系: {identifier}")
                return False
            
            from_node = identifier.get('from_node', existing['from_node'])
            to_node = identifier.get('to_node', existing['to_node'])
            rel_type = identifier.get('relationship_type', existing['relationship_type'])
            
            # 构建删除查询
            from_match = self._build_node_match_clause('from', from_node)
            to_match = self._build_node_match_clause('to', to_node)
            
            params = {}
            params.update(self._build_node_match_params('from', from_node))
            params.update(self._build_node_match_params('to', to_node))
            
            query = f"""
            MATCH (from:{from_node['label']}) WHERE {from_match}
            MATCH (to:{to_node['label']}) WHERE {to_match}
            MATCH (from)-[r:{rel_type}]->(to)
            DELETE r
            RETURN COUNT(r) as deleted_count
            """
            
            result = self.neo4j.execute_query(query, params)
            deleted_count = result[0]['deleted_count'] if result else 0
            
            if deleted_count > 0:
                logger.info(f"成功删除 {deleted_count} 个关系: {from_node['label']} -> {to_node['label']} ({rel_type})")
                return True
            else:
                logger.warning("没有找到匹配的关系进行删除")
                return False
            
        except Exception as e:
            logger.error(f"删除关系失败: {e}")
            return False
    
    def list_all(self, limit: Optional[int] = None, offset: int = 0) -> List[Dict[str, Any]]:
        """
        列出所有关系
        
        Args:
            limit: 限制返回数量
            offset: 偏移量
        
        Returns:
            关系列表
        """
        try:
            query = """
            MATCH (from)-[r]->(to)
            RETURN from, r, to, type(r) as relationship_type
            ORDER BY type(r), id(r)
            """
            
            if limit:
                query += f" SKIP {offset} LIMIT {limit}"
            
            result = self.neo4j.execute_query(query)
            relationships = []
            
            if result:
                for record in result:
                    relationships.append({
                        'from_node': {
                            'label': list(record['from'].labels)[0] if record['from'].labels else 'Unknown',
                            'properties': dict(record['from'])
                        },
                        'to_node': {
                            'label': list(record['to'].labels)[0] if record['to'].labels else 'Unknown',
                            'properties': dict(record['to'])
                        },
                        'relationship_type': record['relationship_type'],
                        'properties': dict(record['r'])
                    })
            
            return relationships
            
        except Exception as e:
            logger.error(f"列出关系失败: {e}")
            return []
    
    def search(self, conditions: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        搜索关系
        
        Args:
            conditions: 搜索条件
                - from_node: 起始节点条件
                - to_node: 目标节点条件
                - relationship_type: 关系类型
                - properties: 关系属性条件
        
        Returns:
            匹配的关系列表
        """
        try:
            where_clauses = []
            params = {}
            
            # 构建查询条件
            from_label = "n"
            to_label = "m"
            
            if 'from_node' in conditions:
                from_node = conditions['from_node']
                from_label = from_node.get('label', 'n')
                if 'properties' in from_node:
                    from_props = from_node['properties']
                    for key, value in from_props.items():
                        where_clauses.append(f"from.{key} = $from_{key}")
                        params[f"from_{key}"] = value
            
            if 'to_node' in conditions:
                to_node = conditions['to_node']
                to_label = to_node.get('label', 'm')
                if 'properties' in to_node:
                    to_props = to_node['properties']
                    for key, value in to_props.items():
                        where_clauses.append(f"to.{key} = $to_{key}")
                        params[f"to_{key}"] = value
            
            # 关系属性条件
            if 'properties' in conditions:
                rel_props = conditions['properties']
                for key, value in rel_props.items():
                    where_clauses.append(f"r.{key} = $rel_{key}")
                    params[f"rel_{key}"] = value
            
            # 构建基础查询
            rel_type_clause = ""
            if 'relationship_type' in conditions:
                rel_type_clause = f":{conditions['relationship_type']}"
            
            query = f"""
            MATCH (from:{from_label})-[r{rel_type_clause}]->(to:{to_label})
            """
            
            if where_clauses:
                query += " WHERE " + " AND ".join(where_clauses)
            
            query += " RETURN from, r, to, type(r) as relationship_type"
            
            result = self.neo4j.execute_query(query, params)
            relationships = []
            
            if result:
                for record in result:
                    relationships.append({
                        'from_node': {
                            'label': list(record['from'].labels)[0] if record['from'].labels else 'Unknown',
                            'properties': dict(record['from'])
                        },
                        'to_node': {
                            'label': list(record['to'].labels)[0] if record['to'].labels else 'Unknown',
                            'properties': dict(record['to'])
                        },
                        'relationship_type': record['relationship_type'],
                        'properties': dict(record['r'])
                    })
            
            return relationships
            
        except Exception as e:
            logger.error(f"搜索关系失败: {e}")
            return []
    
    def get_node_relationships(self, node_info: Dict[str, Any], 
                              direction: str = 'both', 
                              relationship_types: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        获取节点的所有关系
        
        Args:
            node_info: 节点信息 {label: str, properties: dict}
            direction: 关系方向 ('incoming', 'outgoing', 'both')
            relationship_types: 关系类型列表，None表示所有类型
        
        Returns:
            关系列表
        """
        try:
            # 构建节点匹配条件
            node_match = self._build_node_match_clause('n', node_info)
            params = self._build_node_match_params('n', node_info)
            
            # 构建关系类型过滤
            rel_type_filter = ""
            if relationship_types:
                rel_type_filter = ":" + "|".join(relationship_types)
            
            # 根据方向构建查询
            if direction == 'incoming':
                query = f"""
                MATCH (n:{node_info['label']}) WHERE {node_match}
                MATCH (other)-[r{rel_type_filter}]->(n)
                RETURN other as related_node, r, type(r) as relationship_type, 'incoming' as direction
                """
            elif direction == 'outgoing':
                query = f"""
                MATCH (n:{node_info['label']}) WHERE {node_match}
                MATCH (n)-[r{rel_type_filter}]->(other)
                RETURN other as related_node, r, type(r) as relationship_type, 'outgoing' as direction
                """
            else:  # both
                query = f"""
                MATCH (n:{node_info['label']}) WHERE {node_match}
                MATCH (n)-[r{rel_type_filter}]-(other)
                RETURN other as related_node, r, type(r) as relationship_type,
                       CASE WHEN startNode(r) = n THEN 'outgoing' ELSE 'incoming' END as direction
                """
            
            result = self.neo4j.execute_query(query, params)
            relationships = []
            
            if result:
                for record in result:
                    rel_direction = record['direction']
                    if rel_direction == 'outgoing':
                        from_node = node_info
                        to_node = {
                            'label': list(record['related_node'].labels)[0] if record['related_node'].labels else 'Unknown',
                            'properties': dict(record['related_node'])
                        }
                    else:
                        from_node = {
                            'label': list(record['related_node'].labels)[0] if record['related_node'].labels else 'Unknown',
                            'properties': dict(record['related_node'])
                        }
                        to_node = node_info
                    
                    relationships.append({
                        'from_node': from_node,
                        'to_node': to_node,
                        'relationship_type': record['relationship_type'],
                        'properties': dict(record['r']),
                        'direction': rel_direction
                    })
            
            return relationships
            
        except Exception as e:
            logger.error(f"获取节点关系失败: {e}")
            return []
    
    def get_relationship_statistics(self) -> Dict[str, Any]:
        """
        获取关系统计信息
        
        Returns:
            统计信息字典
        """
        try:
            stats = {}
            
            # 总关系数
            total_query = "MATCH ()-[r]->() RETURN COUNT(r) as total"
            total_result = self.neo4j.execute_query(total_query)
            stats['total'] = total_result[0]['total'] if total_result else 0
            
            # 按关系类型统计
            type_query = """
            MATCH ()-[r]->()
            RETURN type(r) as relationship_type, COUNT(r) as count
            ORDER BY count DESC
            """
            type_result = self.neo4j.execute_query(type_query)
            stats['by_type'] = {}
            if type_result:
                for record in type_result:
                    stats['by_type'][record['relationship_type']] = record['count']
            
            # 按节点标签对统计
            label_query = """
            MATCH (from)-[r]->(to)
            RETURN labels(from)[0] as from_label, labels(to)[0] as to_label, 
                   type(r) as relationship_type, COUNT(r) as count
            ORDER BY count DESC
            """
            label_result = self.neo4j.execute_query(label_query)
            stats['by_node_labels'] = []
            if label_result:
                for record in label_result:
                    stats['by_node_labels'].append({
                        'from_label': record['from_label'],
                        'to_label': record['to_label'],
                        'relationship_type': record['relationship_type'],
                        'count': record['count']
                    })
            
            return stats
            
        except Exception as e:
            logger.error(f"获取关系统计信息失败: {e}")
            return {}
    
    def create_medicine_category_relationships(self) -> bool:
        """
        批量创建药品与分类的关系
        
        Returns:
            创建是否成功
        """
        try:
            # 根据药品的category和volume属性创建与Category节点的关系
            query = """
            MATCH (m:Medicine)
            MATCH (c:Category {name: m.category})
            WHERE NOT EXISTS((m)-[:BELONGS_TO]->(c))
            MERGE (m)-[:BELONGS_TO]->(c)
            RETURN COUNT(*) as created_count
            """
            
            result = self.neo4j.execute_query(query)
            created_count = result[0]['created_count'] if result else 0
            
            logger.info(f"成功创建 {created_count} 个药品-分类关系")
            return True
            
        except Exception as e:
            logger.error(f"批量创建药品-分类关系失败: {e}")
            return False
    
    def create_category_volume_relationships(self) -> bool:
        """
        批量创建分类与卷册的关系
        
        Returns:
            创建是否成功
        """
        try:
            # 根据分类的volume属性创建与Volume节点的关系
            query = """
            MATCH (c:Category)
            MATCH (v:Volume {volume_number: c.volume})
            WHERE NOT EXISTS((c)-[:BELONGS_TO]->(v))
            MERGE (c)-[:BELONGS_TO]->(v)
            RETURN COUNT(*) as created_count
            """
            
            result = self.neo4j.execute_query(query)
            created_count = result[0]['created_count'] if result else 0
            
            logger.info(f"成功创建 {created_count} 个分类-卷册关系")
            return True
            
        except Exception as e:
            logger.error(f"批量创建分类-卷册关系失败: {e}")
            return False
    
    def create_volume_pharmacopoeia_relationships(self) -> bool:
        """
        批量创建卷册与药典的关系
        
        Returns:
            创建是否成功
        """
        try:
            # 创建所有Volume与Pharmacopoeia的关系
            query = """
            MATCH (v:Volume)
            MATCH (p:Pharmacopoeia {name: '中华人民共和国药典2025版'})
            WHERE NOT EXISTS((v)-[:BELONGS_TO]->(p))
            MERGE (v)-[:BELONGS_TO]->(p)
            RETURN COUNT(*) as created_count
            """
            
            result = self.neo4j.execute_query(query)
            created_count = result[0]['created_count'] if result else 0
            
            logger.info(f"成功创建 {created_count} 个卷册-药典关系")
            return True
            
        except Exception as e:
            logger.error(f"批量创建卷册-药典关系失败: {e}")
            return False
    
    def _create_relationship(self, from_node: Dict[str, Any], to_node: Dict[str, Any], 
                           rel_type: str, rel_props: Optional[Dict[str, Any]] = None) -> bool:
        """创建关系的内部方法"""
        try:
            # 构建查询
            from_match = self._build_node_match_clause('from', from_node)
            to_match = self._build_node_match_clause('to', to_node)
            
            # 构建关系属性
            rel_props_str = ""
            if rel_props:
                rel_props_str = " {" + ", ".join([f"{k}: $rel_{k}" for k in rel_props.keys()]) + "}"
            
            query = f"""
            MATCH (from:{from_node['label']}) WHERE {from_match}
            MATCH (to:{to_node['label']}) WHERE {to_match}
            MERGE (from)-[r:{rel_type}{rel_props_str}]->(to)
            RETURN r
            """
            
            # 构建参数
            params = {}
            params.update(self._build_node_match_params('from', from_node))
            params.update(self._build_node_match_params('to', to_node))
            
            if rel_props:
                for k, v in rel_props.items():
                    params[f"rel_{k}"] = v
            
            result = self.neo4j.execute_query(query, params)
            return result is not None and len(result) > 0
            
        except Exception as e:
            logger.error(f"创建关系失败: {e}")
            return False
    
    def _build_node_match_clause(self, alias: str, node_info: Dict[str, Any]) -> str:
        """构建节点匹配子句"""
        if 'properties' not in node_info:
            return "true"
        
        clauses = []
        for key in node_info['properties'].keys():
            clauses.append(f"{alias}.{key} = ${alias}_{key}")
        
        return " AND ".join(clauses) if clauses else "true"
    
    def _build_node_match_params(self, alias: str, node_info: Dict[str, Any]) -> Dict[str, Any]:
        """构建节点匹配参数"""
        params = {}
        if 'properties' in node_info:
            for key, value in node_info['properties'].items():
                params[f"{alias}_{key}"] = value
        return params
