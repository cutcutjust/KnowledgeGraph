# -*- coding: utf-8 -*-
"""
知识图谱CRUD模块
提供完整的知识图谱增删改查功能

主要组件：
- BaseCRUD: 基础CRUD抽象类
- MedicineCRUD: 药品条目CRUD
- CategoryCRUD: 分类CRUD
- VolumeCRUD: 卷册CRUD
- RelationshipCRUD: 关系CRUD
- SearchCRUD: 搜索和查询CRUD
- KnowledgeGraphManager: 统一管理接口
"""

from .base_crud import BaseCRUD, Neo4jCRUD, PostgresCRUD, KnowledgeGraphCRUD
from .medicine_crud import MedicineCRUD
from .category_crud import CategoryCRUD
from .volume_crud import VolumeCRUD
from .relationship_crud import RelationshipCRUD
from .search_crud import SearchCRUD

__all__ = [
    'BaseCRUD',
    'Neo4jCRUD', 
    'PostgresCRUD',
    'KnowledgeGraphCRUD',
    'MedicineCRUD',
    'CategoryCRUD',
    'VolumeCRUD',
    'RelationshipCRUD',
    'SearchCRUD',
    'KnowledgeGraphManager'
]


class KnowledgeGraphManager:
    """
    知识图谱统一管理器
    提供所有CRUD功能的统一入口
    """
    
    def __init__(self, neo4j_uri=None, neo4j_user=None, neo4j_password=None):
        """
        初始化知识图谱管理器
        
        Args:
            neo4j_uri: Neo4j连接URI
            neo4j_user: Neo4j用户名
            neo4j_password: Neo4j密码
        """
        self.connection_params = {
            'neo4j_uri': neo4j_uri,
            'neo4j_user': neo4j_user,
            'neo4j_password': neo4j_password
        }
        
        # 初始化各个CRUD组件
        self._medicine = None
        self._category = None
        self._volume = None
        self._relationship = None
        self._search = None
    
    @property
    def medicine(self) -> MedicineCRUD:
        """药品条目CRUD"""
        if self._medicine is None:
            self._medicine = MedicineCRUD(**self.connection_params)
        return self._medicine
    
    @property
    def category(self) -> CategoryCRUD:
        """分类CRUD"""
        if self._category is None:
            self._category = CategoryCRUD(**self.connection_params)
        return self._category
    
    @property
    def volume(self) -> VolumeCRUD:
        """卷册CRUD"""
        if self._volume is None:
            self._volume = VolumeCRUD(**self.connection_params)
        return self._volume
    
    @property
    def relationship(self) -> RelationshipCRUD:
        """关系CRUD"""
        if self._relationship is None:
            self._relationship = RelationshipCRUD(**self.connection_params)
        return self._relationship
    
    @property
    def search(self) -> SearchCRUD:
        """搜索CRUD"""
        if self._search is None:
            self._search = SearchCRUD(**self.connection_params)
        return self._search
    
    def initialize_knowledge_graph(self) -> bool:
        """
        初始化知识图谱基础结构
        创建药典根节点、卷册、分类等基础节点
        
        Returns:
            初始化是否成功
        """
        try:
            # 1. 创建药典根节点
            if not self.volume.create_pharmacopoeia_root():
                return False
            
            # 2. 创建预定义卷册
            if not self.volume.create_predefined_volumes():
                return False
            
            # 3. 创建预定义分类
            if not self.category.create_predefined_categories():
                return False
            
            # 4. 创建基础关系
            if not self.relationship.create_volume_pharmacopoeia_relationships():
                return False
            
            if not self.relationship.create_category_volume_relationships():
                return False
            
            return True
            
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"初始化知识图谱失败: {e}")
            return False
    
    def sync_data_from_postgres(self) -> bool:
        """
        从PostgreSQL同步数据到Neo4j
        
        Returns:
            同步是否成功
        """
        try:
            # 同步药品条目数据
            success = self.medicine.sync_postgres_to_neo4j(
                table_name="pharmacopoeia_items",
                node_label="Medicine",
                id_field="doc_id"
            )
            
            if success:
                # 创建药品与分类的关系
                self.relationship.create_medicine_category_relationships()
            
            return success
            
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"同步数据失败: {e}")
            return False
    
    def get_overall_statistics(self) -> dict:
        """
        获取知识图谱整体统计信息
        
        Returns:
            统计信息字典
        """
        try:
            stats = {
                'medicines': self.medicine.get_statistics(),
                'categories': self.category.get_statistics(),
                'volumes': self.volume.get_statistics(),
                'relationships': self.relationship.get_relationship_statistics()
            }
            return stats
            
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"获取统计信息失败: {e}")
            return {}
    
    def close_all(self):
        """关闭所有连接"""
        components = [self._medicine, self._category, self._volume, 
                     self._relationship, self._search]
        
        for component in components:
            if component is not None:
                try:
                    component.close()
                except Exception as e:
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.warning(f"关闭组件连接时出错: {e}")
    
    def __enter__(self):
        """上下文管理器入口"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close_all()
