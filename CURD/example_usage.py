# -*- coding: utf-8 -*-
"""
知识图谱CRUD使用示例
展示如何使用各种CRUD功能
"""

import os
import sys
import logging
from pathlib import Path

# 添加路径
KG_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = KG_DIR.parent
if str(KG_DIR) not in sys.path:
    sys.path.insert(0, str(KG_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from CURD import KnowledgeGraphManager

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def example_basic_operations():
    """基础操作示例"""
    print("\n=== 基础操作示例 ===")
    
    # 使用上下文管理器确保连接正确关闭
    with KnowledgeGraphManager() as kg:
        
        # 1. 初始化知识图谱基础结构
        print("1. 初始化知识图谱...")
        if kg.initialize_knowledge_graph():
            print("   ✓ 知识图谱初始化成功")
        else:
            print("   ✗ 知识图谱初始化失败")
        
        # 2. 查看统计信息
        print("\n2. 获取统计信息...")
        stats = kg.get_overall_statistics()
        print(f"   药品总数: {stats.get('medicines', {}).get('total', 0)}")
        print(f"   分类总数: {stats.get('categories', {}).get('total', 0)}")
        print(f"   卷册总数: {stats.get('volumes', {}).get('total', 0)}")
        print(f"   关系总数: {stats.get('relationships', {}).get('total', 0)}")


def example_medicine_operations():
    """药品操作示例"""
    print("\n=== 药品操作示例 ===")
    
    with KnowledgeGraphManager() as kg:
        medicine_crud = kg.medicine
        
        # 1. 创建药品
        print("1. 创建药品...")
        new_medicine = {
            'volume': 1,
            'doc_id': 888888,
            'name_cn': '示例中药材',
            'name_pinyin': 'shili zhongyaocai',
            'name_en': 'Example Herbal Medicine',
            'category': '药材和饮片',
            'content': '这是一个示例中药材，用于演示CRUD操作。参考通则0238进行质量控制。'
        }
        
        try:
            created = medicine_crud.create(new_medicine)
            print(f"   ✓ 创建成功: {created['name_cn']}")
        except Exception as e:
            print(f"   ✗ 创建失败: {e}")
            return
        
        # 2. 读取药品
        print("\n2. 读取药品...")
        medicine = medicine_crud.read(888888)
        if medicine:
            print(f"   ✓ 读取成功: {medicine['name_cn']}")
            print(f"   分类: {medicine['category']}")
            print(f"   卷册: 第{medicine['volume']}部")
        
        # 3. 更新药品
        print("\n3. 更新药品...")
        update_success = medicine_crud.update(888888, {
            'name_en': 'Updated Example Herbal Medicine',
            'content': '更新后的内容，仍然参考通则0238。'
        })
        if update_success:
            print("   ✓ 更新成功")
        
        # 4. 搜索药品
        print("\n4. 搜索药品...")
        search_results = medicine_crud.search({'name_pattern': '示例'})
        print(f"   找到 {len(search_results)} 个匹配的药品")
        
        # 5. 删除药品
        print("\n5. 删除药品...")
        delete_success = medicine_crud.delete(888888)
        if delete_success:
            print("   ✓ 删除成功")


def example_search_operations():
    """搜索操作示例"""
    print("\n=== 搜索操作示例 ===")
    
    with KnowledgeGraphManager() as kg:
        search_crud = kg.search
        
        # 1. 全文搜索
        print("1. 全文搜索...")
        results = search_crud.full_text_search('阿司匹林', limit=3)
        print(f"   找到 {len(results)} 个结果")
        for i, result in enumerate(results[:2], 1):
            print(f"   {i}. {result.get('name_cn', 'N/A')} (相关度: {result.get('relevance_score', 0)})")
        
        # 2. 分类搜索
        print("\n2. 分类搜索...")
        category_results = search_crud.search_by_category('化学药品', volume=2, limit=3)
        print(f"   找到 {len(category_results)} 个化学药品")
        
        # 3. 通则搜索
        print("\n3. 通则搜索...")
        rule_results = search_crud.search_by_common_rule('0238')
        print(f"   找到 {len(rule_results)} 个引用通则0238的药品")
        
        # 4. 搜索建议
        print("\n4. 搜索建议...")
        suggestions = search_crud.get_search_suggestions('阿', limit=5)
        print(f"   搜索建议: {suggestions}")
        
        # 5. 高级搜索
        print("\n5. 高级搜索...")
        advanced_results = search_crud.advanced_search({
            'volume': 1,
            'text_query': '药材',
            'limit': 3
        })
        print(f"   高级搜索找到 {len(advanced_results)} 个结果")


def example_relationship_operations():
    """关系操作示例"""
    print("\n=== 关系操作示例 ===")
    
    with KnowledgeGraphManager() as kg:
        relationship_crud = kg.relationship
        
        # 1. 查看关系统计
        print("1. 关系统计...")
        stats = relationship_crud.get_relationship_statistics()
        print(f"   总关系数: {stats.get('total', 0)}")
        
        by_type = stats.get('by_type', {})
        for rel_type, count in list(by_type.items())[:3]:
            print(f"   {rel_type}: {count}")
        
        # 2. 批量创建关系
        print("\n2. 批量创建关系...")
        
        # 创建药品-分类关系
        medicine_category_success = relationship_crud.create_medicine_category_relationships()
        if medicine_category_success:
            print("   ✓ 药品-分类关系创建成功")
        
        # 创建分类-卷册关系
        category_volume_success = relationship_crud.create_category_volume_relationships()
        if category_volume_success:
            print("   ✓ 分类-卷册关系创建成功")
        
        # 创建卷册-药典关系
        volume_pharma_success = relationship_crud.create_volume_pharmacopoeia_relationships()
        if volume_pharma_success:
            print("   ✓ 卷册-药典关系创建成功")


def example_category_and_volume_operations():
    """分类和卷册操作示例"""
    print("\n=== 分类和卷册操作示例 ===")
    
    with KnowledgeGraphManager() as kg:
        
        # 1. 查看所有卷册
        print("1. 查看所有卷册...")
        volumes = kg.volume.list_all()
        for volume in volumes:
            print(f"   {volume['name']}: {volume.get('description', 'N/A')}")
        
        # 2. 查看第一部的分类
        print("\n2. 查看第一部的分类...")
        categories = kg.category.get_by_volume(1)
        for category in categories:
            medicine_count = kg.category.get_medicines_count({'name': category['name'], 'volume': 1})
            print(f"   {category['name']}: {medicine_count} 个药品")
        
        # 3. 查看分类统计
        print("\n3. 分类统计...")
        category_stats = kg.category.get_statistics()
        print(f"   总分类数: {category_stats.get('total', 0)}")
        
        by_volume = category_stats.get('by_volume', {})
        for volume_name, count in by_volume.items():
            print(f"   {volume_name}: {count} 个分类")


def example_data_sync():
    """数据同步示例"""
    print("\n=== 数据同步示例 ===")
    
    with KnowledgeGraphManager() as kg:
        
        print("1. 从PostgreSQL同步数据到Neo4j...")
        sync_success = kg.sync_data_from_postgres()
        
        if sync_success:
            print("   ✓ 数据同步成功")
            
            # 查看同步后的统计
            print("\n2. 同步后的统计信息...")
            stats = kg.get_overall_statistics()
            print(f"   Neo4j中的药品节点数: {stats.get('medicines', {}).get('total', 0)}")
            print(f"   关系总数: {stats.get('relationships', {}).get('total', 0)}")
        else:
            print("   ✗ 数据同步失败")


def main():
    """主函数"""
    print("知识图谱CRUD使用示例")
    print("=" * 50)
    
    try:
        # 运行各种示例
        example_basic_operations()
        example_medicine_operations()
        example_search_operations()
        example_relationship_operations()
        example_category_and_volume_operations()
        
        # 注意：数据同步可能需要较长时间，在实际使用中谨慎调用
        # example_data_sync()
        
        print("\n" + "=" * 50)
        print("所有示例运行完成！")
        
    except Exception as e:
        logger.error(f"示例运行失败: {e}")
        print(f"\n运行出错: {e}")


if __name__ == "__main__":
    main()
