# -*- coding: utf-8 -*-
"""
搜索和查询CRUD操作
提供知识图谱的高级搜索和查询功能，包括：
- 全文搜索
- 图遍历查询
- 路径查找
- 聚合查询
- 复杂条件查询
"""

import re
from typing import Dict, List, Optional, Any, Union, Tuple
import logging
from .base_crud import KnowledgeGraphCRUD, PostgresCRUD

logger = logging.getLogger(__name__)


class SearchCRUD(KnowledgeGraphCRUD):
    """搜索和查询CRUD类"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.postgres_crud = PostgresCRUD("pharmacopoeia_items")
    
    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """搜索功能不需要创建操作"""
        raise NotImplementedError("搜索功能不支持创建操作")
    
    def read(self, identifier: Union[str, int, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """搜索功能不需要单独的读取操作"""
        raise NotImplementedError("请使用具体的搜索方法")
    
    def update(self, identifier: Union[str, int, Dict[str, Any]], data: Dict[str, Any]) -> bool:
        """搜索功能不需要更新操作"""
        raise NotImplementedError("搜索功能不支持更新操作")
    
    def delete(self, identifier: Union[str, int, Dict[str, Any]]) -> bool:
        """搜索功能不需要删除操作"""
        raise NotImplementedError("搜索功能不支持删除操作")
    
    def list_all(self, limit: Optional[int] = None, offset: int = 0) -> List[Dict[str, Any]]:
        """列出所有搜索结果（通用搜索）"""
        return self.search_all(limit=limit, offset=offset)
    
    def search(self, conditions: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        通用搜索接口
        
        Args:
            conditions: 搜索条件
        
        Returns:
            搜索结果列表
        """
        return self.advanced_search(conditions)
    
    def full_text_search(self, query: str, search_fields: Optional[List[str]] = None, 
                        limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        全文搜索
        
        Args:
            query: 搜索查询字符串
            search_fields: 搜索字段列表，默认搜索name_cn和content
            limit: 限制返回数量
        
        Returns:
            搜索结果列表，包含相关度评分
        """
        try:
            if not query or not query.strip():
                return []
            
            query = query.strip()
            search_fields = search_fields or ['name_cn', 'content']
            
            # PostgreSQL全文搜索
            postgres_results = self._postgres_full_text_search(query, search_fields, limit)
            
            # Neo4j搜索（补充）
            neo4j_results = self._neo4j_full_text_search(query, search_fields, limit)
            
            # 合并和去重结果
            combined_results = self._merge_search_results(postgres_results, neo4j_results)
            
            # 按相关度排序
            combined_results.sort(key=lambda x: x.get('relevance_score', 0), reverse=True)
            
            if limit:
                combined_results = combined_results[:limit]
            
            logger.info(f"全文搜索 '{query}' 返回 {len(combined_results)} 个结果")
            return combined_results
            
        except Exception as e:
            logger.error(f"全文搜索失败: {e}")
            return []
    
    def search_by_category(self, category: str, volume: Optional[int] = None, 
                          limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        按分类搜索
        
        Args:
            category: 分类名称
            volume: 卷号（可选）
            limit: 限制返回数量
        
        Returns:
            搜索结果列表
        """
        try:
            conditions = {'category': category}
            if volume is not None:
                conditions['volume'] = volume
            
            # 使用PostgreSQL查询
            results = self.postgres_crud.select_records(conditions, limit=limit)
            
            # 添加Neo4j补充信息
            for result in results:
                neo4j_info = self._get_neo4j_node_info(result['doc_id'])
                if neo4j_info:
                    result['neo4j_info'] = neo4j_info
            
            logger.info(f"分类搜索 '{category}' 返回 {len(results)} 个结果")
            return results
            
        except Exception as e:
            logger.error(f"分类搜索失败: {e}")
            return []
    
    def search_by_common_rule(self, rule_code: str) -> List[Dict[str, Any]]:
        """
        按通则编号搜索相关药品
        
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
            MATCH (rule:Medicine)
            WHERE rule.name CONTAINS $rule_code 
               OR rule.name CONTAINS $rule_code_short
               OR rule.doc_id CONTAINS $rule_code
            WITH rule
            MATCH (medicine:Medicine)-[:REFER_TO]->(rule)
            RETURN DISTINCT medicine.doc_id as doc_id, medicine.name as name, 
                   medicine.category as category, medicine.edition as edition
            ORDER BY medicine.doc_id
            """
            
            params = {
                'rule_code': code_normalized,
                'rule_code_short': code_normalized.lstrip('0') or code_normalized
            }
            
            result = self.neo4j.execute_query(query, params)
            medicines = []
            
            if result:
                for record in result:
                    doc_id = record['doc_id']
                    # 获取完整的药品信息
                    medicine_info = self.postgres_crud.select_records({'doc_id': int(doc_id)}, limit=1)
                    if medicine_info:
                        medicine_data = medicine_info[0]
                        medicine_data['rule_reference'] = rule_code
                        medicines.append(medicine_data)
            
            logger.info(f"通则搜索 '{rule_code}' 返回 {len(medicines)} 个结果")
            return medicines
            
        except Exception as e:
            logger.error(f"通则搜索失败: {e}")
            return []
    
    def search_path(self, start_node: Dict[str, Any], end_node: Dict[str, Any], 
                   max_depth: int = 5, relationship_types: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        路径搜索
        
        Args:
            start_node: 起始节点信息 {label: str, properties: dict}
            end_node: 结束节点信息 {label: str, properties: dict}
            max_depth: 最大深度
            relationship_types: 关系类型限制
        
        Returns:
            路径列表
        """
        try:
            # 构建节点匹配条件
            start_match = self._build_node_match_clause('start', start_node)
            end_match = self._build_node_match_clause('end', end_node)
            
            # 构建关系类型过滤
            rel_filter = ""
            if relationship_types:
                rel_filter = ":" + "|".join(relationship_types)
            
            query = f"""
            MATCH (start:{start_node['label']}) WHERE {start_match}
            MATCH (end:{end_node['label']}) WHERE {end_match}
            MATCH path = (start)-[{rel_filter}*1..{max_depth}]->(end)
            RETURN path, length(path) as path_length
            ORDER BY path_length
            LIMIT 10
            """
            
            # 构建参数
            params = {}
            params.update(self._build_node_match_params('start', start_node))
            params.update(self._build_node_match_params('end', end_node))
            
            result = self.neo4j.execute_query(query, params)
            paths = []
            
            if result:
                for record in result:
                    path_data = self._extract_path_info(record['path'])
                    path_data['length'] = record['path_length']
                    paths.append(path_data)
            
            logger.info(f"路径搜索返回 {len(paths)} 条路径")
            return paths
            
        except Exception as e:
            logger.error(f"路径搜索失败: {e}")
            return []
    
    def search_neighbors(self, node_info: Dict[str, Any], depth: int = 1, 
                        relationship_types: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        邻居节点搜索
        
        Args:
            node_info: 中心节点信息 {label: str, properties: dict}
            depth: 搜索深度
            relationship_types: 关系类型限制
        
        Returns:
            邻居节点列表
        """
        try:
            # 构建节点匹配条件
            node_match = self._build_node_match_clause('center', node_info)
            
            # 构建关系类型过滤
            rel_filter = ""
            if relationship_types:
                rel_filter = ":" + "|".join(relationship_types)
            
            query = f"""
            MATCH (center:{node_info['label']}) WHERE {node_match}
            MATCH (center)-[{rel_filter}*1..{depth}]-(neighbor)
            WHERE neighbor <> center
            RETURN DISTINCT neighbor, labels(neighbor) as node_labels,
                   [(center)-[r*1..{depth}]-(neighbor) | type(r)] as relationship_path
            ORDER BY id(neighbor)
            """
            
            params = self._build_node_match_params('center', node_info)
            
            result = self.neo4j.execute_query(query, params)
            neighbors = []
            
            if result:
                for record in result:
                    neighbor_data = {
                        'node': dict(record['neighbor']),
                        'labels': record['node_labels'],
                        'relationship_path': record['relationship_path']
                    }
                    neighbors.append(neighbor_data)
            
            logger.info(f"邻居搜索返回 {len(neighbors)} 个节点")
            return neighbors
            
        except Exception as e:
            logger.error(f"邻居搜索失败: {e}")
            return []
    
    def advanced_search(self, conditions: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        高级搜索
        
        Args:
            conditions: 复杂搜索条件
                - text_query: 文本查询
                - volume: 卷号
                - category: 分类
                - date_range: 日期范围
                - has_relationships: 是否有特定关系
                - node_properties: 节点属性条件
                - limit: 结果限制
        
        Returns:
            搜索结果列表
        """
        try:
            results = []
            
            # 文本查询
            if 'text_query' in conditions:
                text_results = self.full_text_search(
                    conditions['text_query'], 
                    limit=conditions.get('limit')
                )
                results.extend(text_results)
            
            # 结构化查询
            structured_conditions = {}
            for key in ['volume', 'category', 'doc_id']:
                if key in conditions:
                    structured_conditions[key] = conditions[key]
            
            if structured_conditions:
                structured_results = self.postgres_crud.select_records(
                    structured_conditions, 
                    limit=conditions.get('limit')
                )
                results.extend(structured_results)
            
            # Neo4j图查询
            if 'has_relationships' in conditions or 'node_properties' in conditions:
                graph_results = self._neo4j_advanced_search(conditions)
                results.extend(graph_results)
            
            # 去重和合并
            unique_results = self._deduplicate_results(results)
            
            # 应用额外过滤
            filtered_results = self._apply_advanced_filters(unique_results, conditions)
            
            # 排序
            sorted_results = self._sort_results(filtered_results, conditions.get('sort_by', 'relevance'))
            
            # 限制结果数量
            if 'limit' in conditions:
                sorted_results = sorted_results[:conditions['limit']]
            
            logger.info(f"高级搜索返回 {len(sorted_results)} 个结果")
            return sorted_results
            
        except Exception as e:
            logger.error(f"高级搜索失败: {e}")
            return []
    
    def search_all(self, limit: Optional[int] = None, offset: int = 0) -> List[Dict[str, Any]]:
        """
        搜索所有记录（分页）
        
        Args:
            limit: 限制返回数量
            offset: 偏移量
        
        Returns:
            所有记录列表
        """
        try:
            return self.postgres_crud.select_records(limit=limit, offset=offset)
        except Exception as e:
            logger.error(f"搜索所有记录失败: {e}")
            return []
    
    def get_search_suggestions(self, query: str, limit: int = 10) -> List[str]:
        """
        获取搜索建议
        
        Args:
            query: 查询字符串
            limit: 建议数量限制
        
        Returns:
            搜索建议列表
        """
        try:
            if not query or len(query) < 2:
                return []
            
            suggestions = set()
            
            # 从药品名称获取建议
            name_query = """
            SELECT DISTINCT name_cn 
            FROM pharmacopoeia_items 
            WHERE name_cn ILIKE %s 
            ORDER BY name_cn 
            LIMIT %s
            """
            name_results = self.postgres_crud.execute_query(
                name_query, 
                (f"%{query}%", limit)
            )
            
            if name_results:
                for row in name_results:
                    suggestions.add(row[0])
            
            # 从分类获取建议
            category_query = """
            SELECT DISTINCT category 
            FROM pharmacopoeia_items 
            WHERE category ILIKE %s 
            ORDER BY category 
            LIMIT %s
            """
            category_results = self.postgres_crud.execute_query(
                category_query, 
                (f"%{query}%", limit)
            )
            
            if category_results:
                for row in category_results:
                    suggestions.add(row[0])
            
            return list(suggestions)[:limit]
            
        except Exception as e:
            logger.error(f"获取搜索建议失败: {e}")
            return []
    
    def _postgres_full_text_search(self, query: str, search_fields: List[str], 
                                  limit: Optional[int]) -> List[Dict[str, Any]]:
        """PostgreSQL全文搜索"""
        try:
            where_clauses = []
            params = []
            
            for field in search_fields:
                where_clauses.append(f"{field} ILIKE %s")
                params.append(f"%{query}%")
            
            sql = f"""
            SELECT *, 
                   CASE 
                       WHEN name_cn ILIKE %s THEN 10
                       WHEN name_cn ILIKE %s THEN 8
                       WHEN content ILIKE %s THEN 5
                       ELSE 1
                   END as relevance_score
            FROM pharmacopoeia_items 
            WHERE {' OR '.join(where_clauses)}
            ORDER BY relevance_score DESC, doc_id
            """
            
            # 添加相关度计算参数
            relevance_params = [f"{query}%", f"%{query}%", f"%{query}%"]
            all_params = relevance_params + params
            
            if limit:
                sql += f" LIMIT {limit}"
            
            result = self.postgres_crud.execute_query(sql, tuple(all_params))
            
            if not result:
                return []
            
            # 获取列名
            column_names = ['item_id', 'volume', 'doc_id', 'name_cn', 'name_pinyin', 
                           'name_en', 'category', 'content', 'created_at', 'relevance_score']
            
            return [dict(zip(column_names, row)) for row in result]
            
        except Exception as e:
            logger.error(f"PostgreSQL全文搜索失败: {e}")
            return []
    
    def _neo4j_full_text_search(self, query: str, search_fields: List[str], 
                               limit: Optional[int]) -> List[Dict[str, Any]]:
        """Neo4j全文搜索"""
        try:
            where_clauses = []
            
            if 'name_cn' in search_fields or 'name' in search_fields:
                where_clauses.append("m.name CONTAINS $query")
            
            if 'content' in search_fields:
                where_clauses.append("m.content CONTAINS $query")
            
            if not where_clauses:
                return []
            
            cypher = f"""
            MATCH (m:Medicine)
            WHERE {' OR '.join(where_clauses)}
            RETURN m, 
                   CASE 
                       WHEN m.name STARTS WITH $query THEN 10
                       WHEN m.name CONTAINS $query THEN 8
                       WHEN m.content CONTAINS $query THEN 5
                       ELSE 1
                   END as relevance_score
            ORDER BY relevance_score DESC
            """
            
            if limit:
                cypher += f" LIMIT {limit}"
            
            result = self.neo4j.execute_query(cypher, {'query': query})
            
            neo4j_results = []
            if result:
                for record in result:
                    node_data = dict(record['m'])
                    node_data['relevance_score'] = record['relevance_score']
                    node_data['source'] = 'neo4j'
                    neo4j_results.append(node_data)
            
            return neo4j_results
            
        except Exception as e:
            logger.error(f"Neo4j全文搜索失败: {e}")
            return []
    
    def _merge_search_results(self, postgres_results: List[Dict[str, Any]], 
                             neo4j_results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """合并PostgreSQL和Neo4j搜索结果"""
        try:
            merged = {}
            
            # 添加PostgreSQL结果
            for result in postgres_results:
                doc_id = str(result['doc_id'])
                result['source'] = 'postgres'
                merged[doc_id] = result
            
            # 合并Neo4j结果
            for result in neo4j_results:
                doc_id = result.get('doc_id')
                if doc_id:
                    doc_id = str(doc_id)
                    if doc_id in merged:
                        # 合并信息，保持更高的相关度分数
                        if result.get('relevance_score', 0) > merged[doc_id].get('relevance_score', 0):
                            merged[doc_id]['relevance_score'] = result['relevance_score']
                        merged[doc_id]['neo4j_info'] = result
                    else:
                        merged[doc_id] = result
            
            return list(merged.values())
            
        except Exception as e:
            logger.error(f"合并搜索结果失败: {e}")
            return postgres_results + neo4j_results
    
    def _get_neo4j_node_info(self, doc_id: Union[str, int]) -> Optional[Dict[str, Any]]:
        """获取Neo4j节点信息"""
        try:
            query = "MATCH (m:Medicine {doc_id: $doc_id}) RETURN m"
            result = self.neo4j.execute_query(query, {'doc_id': str(doc_id)})
            
            if result and len(result) > 0:
                return dict(result[0]['m'])
            return None
            
        except Exception as e:
            logger.warning(f"获取Neo4j节点信息失败: {e}")
            return None
    
    def _neo4j_advanced_search(self, conditions: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Neo4j高级搜索"""
        try:
            where_clauses = []
            params = {}
            
            # 节点属性条件
            if 'node_properties' in conditions:
                for key, value in conditions['node_properties'].items():
                    where_clauses.append(f"m.{key} = ${key}")
                    params[key] = value
            
            # 关系条件
            relationship_clause = ""
            if 'has_relationships' in conditions:
                rel_types = conditions['has_relationships']
                if isinstance(rel_types, str):
                    rel_types = [rel_types]
                
                rel_patterns = []
                for rel_type in rel_types:
                    rel_patterns.append(f"(m)-[:{rel_type}]-()")
                
                relationship_clause = f"AND ({' OR '.join(rel_patterns)})"
            
            query = f"""
            MATCH (m:Medicine)
            WHERE {"true" if not where_clauses else " AND ".join(where_clauses)}
            {relationship_clause}
            RETURN DISTINCT m
            ORDER BY m.doc_id
            """
            
            if 'limit' in conditions:
                query += f" LIMIT {conditions['limit']}"
            
            result = self.neo4j.execute_query(query, params)
            
            results = []
            if result:
                for record in result:
                    node_data = dict(record['m'])
                    node_data['source'] = 'neo4j_advanced'
                    results.append(node_data)
            
            return results
            
        except Exception as e:
            logger.error(f"Neo4j高级搜索失败: {e}")
            return []
    
    def _deduplicate_results(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """去重结果"""
        seen = set()
        unique_results = []
        
        for result in results:
            # 使用doc_id作为唯一标识
            doc_id = result.get('doc_id')
            if doc_id and doc_id not in seen:
                seen.add(doc_id)
                unique_results.append(result)
            elif not doc_id:
                # 如果没有doc_id，使用其他字段组合
                key = f"{result.get('name_cn', '')}-{result.get('category', '')}"
                if key not in seen:
                    seen.add(key)
                    unique_results.append(result)
        
        return unique_results
    
    def _apply_advanced_filters(self, results: List[Dict[str, Any]], 
                               conditions: Dict[str, Any]) -> List[Dict[str, Any]]:
        """应用高级过滤条件"""
        filtered = results
        
        # 日期范围过滤
        if 'date_range' in conditions:
            date_range = conditions['date_range']
            start_date = date_range.get('start')
            end_date = date_range.get('end')
            
            if start_date or end_date:
                filtered = [
                    r for r in filtered 
                    if self._date_in_range(r.get('created_at'), start_date, end_date)
                ]
        
        # 其他自定义过滤器可以在这里添加
        
        return filtered
    
    def _sort_results(self, results: List[Dict[str, Any]], sort_by: str) -> List[Dict[str, Any]]:
        """排序结果"""
        if sort_by == 'relevance':
            return sorted(results, key=lambda x: x.get('relevance_score', 0), reverse=True)
        elif sort_by == 'doc_id':
            return sorted(results, key=lambda x: x.get('doc_id', 0))
        elif sort_by == 'name':
            return sorted(results, key=lambda x: x.get('name_cn', ''))
        elif sort_by == 'category':
            return sorted(results, key=lambda x: x.get('category', ''))
        else:
            return results
    
    def _date_in_range(self, date_value: Any, start_date: Any, end_date: Any) -> bool:
        """检查日期是否在范围内"""
        # 这里可以根据实际的日期格式进行实现
        return True  # 简化实现
    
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
    
    def _extract_path_info(self, path) -> Dict[str, Any]:
        """提取路径信息"""
        try:
            # 这里需要根据Neo4j Python驱动的实际Path对象结构来实现
            # 简化实现
            return {
                'nodes': [],
                'relationships': [],
                'path_string': str(path)
            }
        except Exception as e:
            logger.warning(f"提取路径信息失败: {e}")
            return {'path_string': str(path)}
    
    def close(self):
        """关闭所有连接"""
        super().close()
        if hasattr(self, 'postgres_crud'):
            self.postgres_crud.close()
