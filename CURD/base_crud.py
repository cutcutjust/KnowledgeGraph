# -*- coding: utf-8 -*-
"""
知识图谱CRUD基础类
提供Neo4j和PostgreSQL的基础操作接口
"""

import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from abc import ABC, abstractmethod
import logging

# 允许导入包内与上级模块
KG_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = KG_DIR.parent
if str(KG_DIR) not in sys.path:
    sys.path.insert(0, str(KG_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from build.ConnectNeo4j import Neo4jConnection
from Postgres.connection import get_connection

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class BaseCRUD(ABC):
    """CRUD基础抽象类"""
    
    def __init__(self, neo4j_uri=None, neo4j_user=None, neo4j_password=None):
        """初始化数据库连接"""
        self.neo4j_uri = neo4j_uri or os.environ.get("NEO4J_URI", "bolt://localhost:7687")
        self.neo4j_user = neo4j_user or os.environ.get("NEO4J_USERNAME", "neo4j")
        self.neo4j_password = neo4j_password or os.environ.get("NEO4J_PASSWORD", "1768157228ABC")
        
        # 初始化Neo4j连接
        self.neo4j = Neo4jConnection(self.neo4j_uri, self.neo4j_user, self.neo4j_password)
        if not self.neo4j.connect():
            raise RuntimeError("无法连接到 Neo4j")
    
    def close(self):
        """关闭数据库连接"""
        if hasattr(self, 'neo4j') and self.neo4j:
            self.neo4j.close()
    
    @abstractmethod
    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """创建操作"""
        pass
    
    @abstractmethod
    def read(self, identifier: Union[str, int, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """读取操作"""
        pass
    
    @abstractmethod
    def update(self, identifier: Union[str, int, Dict[str, Any]], data: Dict[str, Any]) -> bool:
        """更新操作"""
        pass
    
    @abstractmethod
    def delete(self, identifier: Union[str, int, Dict[str, Any]]) -> bool:
        """删除操作"""
        pass
    
    @abstractmethod
    def list_all(self, limit: Optional[int] = None, offset: int = 0) -> List[Dict[str, Any]]:
        """列出所有记录"""
        pass
    
    def search(self, conditions: Dict[str, Any]) -> List[Dict[str, Any]]:
        """搜索操作（可选实现）"""
        return []


class Neo4jCRUD(BaseCRUD):
    """Neo4j CRUD基础类"""
    
    def __init__(self, node_label: str, **kwargs):
        super().__init__(**kwargs)
        self.node_label = node_label
    
    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """创建操作的默认实现"""
        result = self.create_node(data)
        if result:
            return result
        raise RuntimeError("创建节点失败")
    
    def read(self, identifier: Union[str, int, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """读取操作的默认实现"""
        if isinstance(identifier, dict):
            return self.find_node(identifier)
        else:
            # 假设identifier是某个属性值，需要子类重写
            return None
    
    def update(self, identifier: Union[str, int, Dict[str, Any]], data: Dict[str, Any]) -> bool:
        """更新操作的默认实现"""
        if isinstance(identifier, dict):
            return self.update_node(identifier, data)
        else:
            # 需要子类重写具体的标识符处理
            return False
    
    def delete(self, identifier: Union[str, int, Dict[str, Any]]) -> bool:
        """删除操作的默认实现"""
        if isinstance(identifier, dict):
            return self.delete_node(identifier)
        else:
            # 需要子类重写具体的标识符处理
            return False
    
    def list_all(self, limit: Optional[int] = None, offset: int = 0) -> List[Dict[str, Any]]:
        """列出所有记录的默认实现"""
        return self.find_nodes(limit=limit)
    
    def create_node(self, properties: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """创建节点"""
        try:
            # 构建属性字符串
            prop_string = ", ".join([f"{k}: ${k}" for k in properties.keys()])
            query = f"CREATE (n:{self.node_label} {{{prop_string}}}) RETURN n"
            
            result = self.neo4j.execute_query(query, properties)
            if result and len(result) > 0:
                node_data = dict(result[0]['n'])
                logger.info(f"成功创建{self.node_label}节点: {node_data}")
                return node_data
            return None
        except Exception as e:
            logger.error(f"创建{self.node_label}节点失败: {e}")
            return None
    
    def find_node(self, properties: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """查找单个节点"""
        try:
            prop_string = " AND ".join([f"n.{k} = ${k}" for k in properties.keys()])
            query = f"MATCH (n:{self.node_label}) WHERE {prop_string} RETURN n LIMIT 1"
            
            result = self.neo4j.execute_query(query, properties)
            if result and len(result) > 0:
                return dict(result[0]['n'])
            return None
        except Exception as e:
            logger.error(f"查找{self.node_label}节点失败: {e}")
            return None
    
    def find_nodes(self, properties: Optional[Dict[str, Any]] = None, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """查找多个节点"""
        try:
            if properties:
                prop_string = " AND ".join([f"n.{k} = ${k}" for k in properties.keys()])
                query = f"MATCH (n:{self.node_label}) WHERE {prop_string} RETURN n"
            else:
                query = f"MATCH (n:{self.node_label}) RETURN n"
                properties = {}
            
            if limit:
                query += f" LIMIT {limit}"
            
            result = self.neo4j.execute_query(query, properties)
            return [dict(record['n']) for record in result] if result else []
        except Exception as e:
            logger.error(f"查找{self.node_label}节点失败: {e}")
            return []
    
    def update_node(self, match_properties: Dict[str, Any], update_properties: Dict[str, Any]) -> bool:
        """更新节点"""
        try:
            match_string = " AND ".join([f"n.{k} = $match_{k}" for k in match_properties.keys()])
            set_string = ", ".join([f"n.{k} = $update_{k}" for k in update_properties.keys()])
            
            query = f"MATCH (n:{self.node_label}) WHERE {match_string} SET {set_string} RETURN n"
            
            # 合并参数
            params = {}
            for k, v in match_properties.items():
                params[f"match_{k}"] = v
            for k, v in update_properties.items():
                params[f"update_{k}"] = v
            
            result = self.neo4j.execute_query(query, params)
            success = result is not None and len(result) > 0
            if success:
                logger.info(f"成功更新{self.node_label}节点")
            return success
        except Exception as e:
            logger.error(f"更新{self.node_label}节点失败: {e}")
            return False
    
    def delete_node(self, properties: Dict[str, Any]) -> bool:
        """删除节点"""
        try:
            prop_string = " AND ".join([f"n.{k} = ${k}" for k in properties.keys()])
            query = f"MATCH (n:{self.node_label}) WHERE {prop_string} DETACH DELETE n"
            
            result = self.neo4j.execute_query(query, properties)
            success = result is not None
            if success:
                logger.info(f"成功删除{self.node_label}节点")
            return success
        except Exception as e:
            logger.error(f"删除{self.node_label}节点失败: {e}")
            return False
    
    def create_relationship(self, from_node_props: Dict[str, Any], to_node_props: Dict[str, Any], 
                          relationship_type: str, relationship_props: Optional[Dict[str, Any]] = None) -> bool:
        """创建关系"""
        try:
            from_match = " AND ".join([f"from.{k} = $from_{k}" for k in from_node_props.keys()])
            to_match = " AND ".join([f"to.{k} = $to_{k}" for k in to_node_props.keys()])
            
            # 构建关系属性
            rel_props_str = ""
            if relationship_props:
                rel_props_str = " {" + ", ".join([f"{k}: $rel_{k}" for k in relationship_props.keys()]) + "}"
            
            query = f"""
            MATCH (from:{self.node_label}) WHERE {from_match}
            MATCH (to) WHERE {to_match}
            MERGE (from)-[r:{relationship_type}{rel_props_str}]->(to)
            RETURN r
            """
            
            # 合并参数
            params = {}
            for k, v in from_node_props.items():
                params[f"from_{k}"] = v
            for k, v in to_node_props.items():
                params[f"to_{k}"] = v
            if relationship_props:
                for k, v in relationship_props.items():
                    params[f"rel_{k}"] = v
            
            result = self.neo4j.execute_query(query, params)
            success = result is not None and len(result) > 0
            if success:
                logger.info(f"成功创建{relationship_type}关系")
            return success
        except Exception as e:
            logger.error(f"创建{relationship_type}关系失败: {e}")
            return False


class PostgresCRUD(BaseCRUD):
    """PostgreSQL CRUD基础类"""
    
    def __init__(self, table_name: str, **kwargs):
        super().__init__(**kwargs)
        self.table_name = table_name
    
    def create(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """创建操作的默认实现"""
        record_id = self.insert_record(data)
        if record_id:
            # 返回创建的记录
            records = self.select_records({'id': record_id}, limit=1)
            if records:
                return records[0]
        raise RuntimeError("创建记录失败")
    
    def read(self, identifier: Union[str, int, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """读取操作的默认实现"""
        if isinstance(identifier, dict):
            records = self.select_records(identifier, limit=1)
            return records[0] if records else None
        else:
            # 假设identifier是主键值
            records = self.select_records({'id': identifier}, limit=1)
            return records[0] if records else None
    
    def update(self, identifier: Union[str, int, Dict[str, Any]], data: Dict[str, Any]) -> bool:
        """更新操作的默认实现"""
        if isinstance(identifier, dict):
            return self.update_records(identifier, data)
        else:
            return self.update_records({'id': identifier}, data)
    
    def delete(self, identifier: Union[str, int, Dict[str, Any]]) -> bool:
        """删除操作的默认实现"""
        if isinstance(identifier, dict):
            return self.delete_records(identifier)
        else:
            return self.delete_records({'id': identifier})
    
    def list_all(self, limit: Optional[int] = None, offset: int = 0) -> List[Dict[str, Any]]:
        """列出所有记录的默认实现"""
        return self.select_records(limit=limit, offset=offset)
    
    def execute_query(self, query: str, params: Optional[tuple] = None, fetch: bool = True) -> Optional[List[tuple]]:
        """执行SQL查询"""
        try:
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(query, params or ())
                    if fetch:
                        return cur.fetchall()
                    return []
        except Exception as e:
            logger.error(f"执行SQL查询失败: {e}")
            return None
    
    def insert_record(self, data: Dict[str, Any]) -> Optional[int]:
        """插入记录"""
        try:
            columns = list(data.keys())
            placeholders = ', '.join(['%s'] * len(columns))
            column_names = ', '.join(columns)
            
            query = f"INSERT INTO {self.table_name} ({column_names}) VALUES ({placeholders}) RETURNING *"
            values = tuple(data.values())
            
            result = self.execute_query(query, values)
            if result and len(result) > 0:
                logger.info(f"成功插入{self.table_name}记录")
                return result[0][0]  # 返回第一列（通常是ID）
            return None
        except Exception as e:
            logger.error(f"插入{self.table_name}记录失败: {e}")
            return None
    
    def select_records(self, conditions: Optional[Dict[str, Any]] = None, 
                      limit: Optional[int] = None, offset: int = 0) -> List[Dict[str, Any]]:
        """查询记录"""
        try:
            query = f"SELECT * FROM {self.table_name}"
            params = []
            
            if conditions:
                where_clauses = []
                for key, value in conditions.items():
                    where_clauses.append(f"{key} = %s")
                    params.append(value)
                query += " WHERE " + " AND ".join(where_clauses)
            
            if limit:
                query += f" LIMIT {limit}"
            if offset > 0:
                query += f" OFFSET {offset}"
            
            result = self.execute_query(query, tuple(params))
            if result is None:
                return []
            
            # 获取列名
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(f"SELECT * FROM {self.table_name} LIMIT 0")
                    column_names = [desc[0] for desc in cur.description]
            
            # 转换为字典列表
            return [dict(zip(column_names, row)) for row in result]
        except Exception as e:
            logger.error(f"查询{self.table_name}记录失败: {e}")
            return []
    
    def update_records(self, conditions: Dict[str, Any], updates: Dict[str, Any]) -> bool:
        """更新记录"""
        try:
            set_clauses = []
            params = []
            
            for key, value in updates.items():
                set_clauses.append(f"{key} = %s")
                params.append(value)
            
            where_clauses = []
            for key, value in conditions.items():
                where_clauses.append(f"{key} = %s")
                params.append(value)
            
            query = f"UPDATE {self.table_name} SET {', '.join(set_clauses)} WHERE {' AND '.join(where_clauses)}"
            
            result = self.execute_query(query, tuple(params), fetch=False)
            success = result is not None
            if success:
                logger.info(f"成功更新{self.table_name}记录")
            return success
        except Exception as e:
            logger.error(f"更新{self.table_name}记录失败: {e}")
            return False
    
    def delete_records(self, conditions: Dict[str, Any]) -> bool:
        """删除记录"""
        try:
            where_clauses = []
            params = []
            
            for key, value in conditions.items():
                where_clauses.append(f"{key} = %s")
                params.append(value)
            
            query = f"DELETE FROM {self.table_name} WHERE {' AND '.join(where_clauses)}"
            
            result = self.execute_query(query, tuple(params), fetch=False)
            success = result is not None
            if success:
                logger.info(f"成功删除{self.table_name}记录")
            return success
        except Exception as e:
            logger.error(f"删除{self.table_name}记录失败: {e}")
            return False


class KnowledgeGraphCRUD:
    """知识图谱综合CRUD类，同时操作Neo4j和PostgreSQL"""
    
    def __init__(self, neo4j_uri=None, neo4j_user=None, neo4j_password=None):
        self.neo4j_uri = neo4j_uri or os.environ.get("NEO4J_URI", "bolt://localhost:7687")
        self.neo4j_user = neo4j_user or os.environ.get("NEO4J_USERNAME", "neo4j")
        self.neo4j_password = neo4j_password or os.environ.get("NEO4J_PASSWORD", "1768157228ABC")
        
        # 初始化Neo4j连接
        self.neo4j = Neo4jConnection(self.neo4j_uri, self.neo4j_user, self.neo4j_password)
        if not self.neo4j.connect():
            raise RuntimeError("无法连接到 Neo4j")
    
    def close(self):
        """关闭所有连接"""
        if hasattr(self, 'neo4j') and self.neo4j:
            self.neo4j.close()
    
    def sync_postgres_to_neo4j(self, table_name: str, node_label: str, 
                              id_field: str = 'doc_id', batch_size: int = 100) -> bool:
        """将PostgreSQL数据同步到Neo4j"""
        try:
            postgres_crud = PostgresCRUD(table_name)
            neo4j_crud = Neo4jCRUD(node_label)
            
            # 分批获取数据
            offset = 0
            total_synced = 0
            
            while True:
                records = postgres_crud.select_records(limit=batch_size, offset=offset)
                if not records:
                    break
                
                for record in records:
                    # 检查节点是否已存在
                    existing = neo4j_crud.find_node({id_field: str(record[id_field])})
                    
                    # 准备节点属性
                    node_props = {}
                    for key, value in record.items():
                        if value is not None:
                            node_props[key] = str(value) if not isinstance(value, (str, int, float, bool)) else value
                    
                    if existing:
                        # 更新现有节点
                        neo4j_crud.update_node({id_field: str(record[id_field])}, node_props)
                    else:
                        # 创建新节点
                        neo4j_crud.create_node(node_props)
                    
                    total_synced += 1
                
                offset += batch_size
                logger.info(f"已同步 {total_synced} 条记录")
            
            logger.info(f"同步完成，共同步 {total_synced} 条记录")
            return True
            
        except Exception as e:
            logger.error(f"同步数据失败: {e}")
            return False
        finally:
            if 'postgres_crud' in locals():
                postgres_crud.close()
            if 'neo4j_crud' in locals():
                neo4j_crud.close()
