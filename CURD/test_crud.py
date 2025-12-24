# -*- coding: utf-8 -*-
"""
CRUD功能测试文件
测试知识图谱的各种CRUD操作
"""

import sys
import logging
from pathlib import Path
from typing import Dict, Any

# 添加路径到sys.path以便导入模块
_KG_DIR = Path(__file__).resolve().parent.parent
_ROOT_DIR = _KG_DIR.parent
if str(_KG_DIR) not in sys.path:
    sys.path.insert(0, str(_KG_DIR))
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

# 现在可以导入CRUD模块
from CURD import KnowledgeGraphManager

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class CRUDTester:
    """CRUD功能测试器"""
    
    def __init__(self):
        self.kg_manager = KnowledgeGraphManager()
        self.test_results = []
    
    def run_all_tests(self) -> Dict[str, Any]:
        """运行所有测试"""
        logger.info("开始运行CRUD功能测试")
        
        test_methods = [
            self.test_volume_crud,
            self.test_category_crud,
            self.test_medicine_crud,
            self.test_relationship_crud,
            self.test_search_crud,
            self.test_integration
        ]
        
        results = {
            'total_tests': len(test_methods),
            'passed': 0,
            'failed': 0,
            'details': []
        }
        
        for test_method in test_methods:
            try:
                test_name = test_method.__name__
                logger.info(f"运行测试: {test_name}")
                
                test_result = test_method()
                if test_result:
                    results['passed'] += 1
                    results['details'].append({
                        'test': test_name,
                        'status': 'PASSED',
                        'message': '测试通过'
                    })
                    logger.info(f"测试通过: {test_name}")
                else:
                    results['failed'] += 1
                    results['details'].append({
                        'test': test_name,
                        'status': 'FAILED',
                        'message': '测试失败'
                    })
                    logger.error(f"测试失败: {test_name}")
                    
            except Exception as e:
                results['failed'] += 1
                results['details'].append({
                    'test': test_method.__name__,
                    'status': 'ERROR',
                    'message': str(e)
                })
                logger.error(f"测试出错: {test_method.__name__} - {e}")
        
        logger.info(f"测试完成: {results['passed']}/{results['total_tests']} 通过")
        return results
    
    def test_volume_crud(self) -> bool:
        """测试卷册CRUD操作"""
        try:
            volume_crud = self.kg_manager.volume
            
            # 测试创建
            test_volume = {
                'name': '测试卷册',
                'volume_number': 1,  # 使用有效的卷号1-4
                'description': '这是一个测试卷册',
                'year': 2025
            }
            
            created = volume_crud.create(test_volume)
            if not created:
                return False
            
            # 测试读取
            read_volume = volume_crud.read('测试卷册')
            if not read_volume or read_volume['name'] != '测试卷册':
                return False
            
            # 测试更新
            update_success = volume_crud.update('测试卷册', {'description': '更新后的描述'})
            if not update_success:
                return False
            
            # 验证更新
            updated_volume = volume_crud.read('测试卷册')
            if not updated_volume or updated_volume['description'] != '更新后的描述':
                return False
            
            # 测试列表
            all_volumes = volume_crud.list_all()
            if not any(v['name'] == '测试卷册' for v in all_volumes):
                return False
            
            # 测试搜索
            search_results = volume_crud.search({'name_pattern': '测试'})
            if not any(v['name'] == '测试卷册' for v in search_results):
                return False
            
            # 测试删除
            delete_success = volume_crud.delete('测试卷册')
            if not delete_success:
                return False
            
            # 验证删除
            deleted_volume = volume_crud.read('测试卷册')
            if deleted_volume:
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"卷册CRUD测试失败: {e}")
            return False
    
    def test_category_crud(self) -> bool:
        """测试分类CRUD操作"""
        try:
            category_crud = self.kg_manager.category
            
            # 测试创建
            test_category = {
                'name': '测试分类',
                'volume': 1,
                'range_start': 99999,
                'range_end': 99999,
                'description': '这是一个测试分类'
            }
            
            created = category_crud.create(test_category)
            if not created:
                return False
            
            # 测试读取
            read_category = category_crud.read({'name': '测试分类', 'volume': 1})
            if not read_category or read_category['name'] != '测试分类':
                return False
            
            # 测试更新
            update_success = category_crud.update(
                {'name': '测试分类', 'volume': 1}, 
                {'description': '更新后的分类描述'}
            )
            if not update_success:
                return False
            
            # 测试搜索
            search_results = category_crud.search({'volume': 1})
            if not any(c['name'] == '测试分类' for c in search_results):
                return False
            
            # 测试删除
            delete_success = category_crud.delete({'name': '测试分类', 'volume': 1})
            if not delete_success:
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"分类CRUD测试失败: {e}")
            return False
    
    def test_medicine_crud(self) -> bool:
        """测试药品CRUD操作（仅Neo4j）"""
        try:
            # 直接使用Neo4j CRUD，不涉及PostgreSQL
            neo4j_crud = self.kg_manager.medicine.neo4j_crud
            
            # 使用一个测试ID
            import random
            test_doc_id = str(9999990 + random.randint(1, 9))
            
            # 先清理可能存在的测试数据
            try:
                delete_query = f"MATCH (m:Medicine {{doc_id: '{test_doc_id}'}}) DETACH DELETE m"
                neo4j_crud.neo4j.execute_query(delete_query)
            except Exception:
                pass  # 忽略删除错误
            
            # 测试创建Neo4j节点
            test_medicine_props = {
                'doc_id': test_doc_id,
                'name': '测试药品',
                'name_pinyin': 'ceshi yapin',
                'name_en': 'Test Medicine',
                'edition': '第一部',
                'category': '药材和饮片',
                'content': '这是一个测试药品的详细内容，包含通则0238的引用。'
            }
            
            created_node = neo4j_crud.create_node(test_medicine_props)
            if not created_node:
                logger.error("Neo4j药品节点创建失败")
                return False
            logger.info(f"Neo4j药品节点创建成功: doc_id={test_doc_id}, name={created_node.get('name', 'N/A')}")
            
            # 测试读取Neo4j节点
            read_node = neo4j_crud.find_node({'doc_id': test_doc_id})
            if not read_node:
                logger.error(f"读取Neo4j药品节点失败: doc_id={test_doc_id}")
                return False
            if read_node['name'] != '测试药品':
                logger.error(f"药品名称不匹配: 期望='测试药品', 实际='{read_node['name']}'")
                return False
            logger.info(f"Neo4j药品节点读取成功: {read_node['name']}")
            
            # 测试更新Neo4j节点
            update_success = neo4j_crud.update_node(
                {'doc_id': test_doc_id}, 
                {'name_en': 'Updated Test Medicine'}
            )
            if not update_success:
                logger.error(f"更新Neo4j药品节点失败: doc_id={test_doc_id}")
                return False
            logger.info(f"Neo4j药品节点更新成功: doc_id={test_doc_id}")
            
            # 验证更新
            updated_node = neo4j_crud.find_node({'doc_id': test_doc_id})
            if not updated_node or updated_node['name_en'] != 'Updated Test Medicine':
                logger.error(f"更新验证失败: doc_id={test_doc_id}")
                return False
            logger.info(f"更新验证成功: name_en={updated_node['name_en']}")
            
            # 测试搜索Neo4j节点
            search_results = neo4j_crud.find_nodes({'name': '测试药品'})
            if not any(m['doc_id'] == test_doc_id for m in search_results):
                logger.error(f"搜索Neo4j药品节点失败: 未找到doc_id={test_doc_id}的记录")
                return False
            logger.info(f"Neo4j药品节点搜索成功: 找到{len(search_results)}个结果")
            
            # 测试删除Neo4j节点
            delete_success = neo4j_crud.delete_node({'doc_id': test_doc_id})
            if not delete_success:
                logger.error(f"删除Neo4j药品节点失败: doc_id={test_doc_id}")
                return False
            logger.info(f"Neo4j药品节点删除成功: doc_id={test_doc_id}")
            
            # 验证删除
            deleted_node = neo4j_crud.find_node({'doc_id': test_doc_id})
            if deleted_node:
                logger.error(f"删除验证失败: 节点仍然存在 doc_id={test_doc_id}")
                return False
            logger.info(f"删除验证成功: 节点已不存在")
            
            return True
            
        except Exception as e:
            logger.error(f"Neo4j药品CRUD测试失败: {e}")
            return False
    
    def test_relationship_crud(self) -> bool:
        """测试关系CRUD操作"""
        try:
            relationship_crud = self.kg_manager.relationship
            
            # 首先创建测试节点
            volume_crud = self.kg_manager.volume
            category_crud = self.kg_manager.category
            
            # 创建测试卷册
            test_volume = {
                'name': '关系测试卷册',
                'volume_number': 2,  # 使用有效的卷号1-4
                'year': 2025
            }
            volume_crud.create(test_volume)
            
            # 创建测试分类
            test_category = {
                'name': '关系测试分类',
                'volume': 2  # 对应卷号
            }
            category_crud.create(test_category)
            
            # 测试创建关系
            test_relationship = {
                'from_node': {
                    'label': 'Category',
                    'properties': {'name': '关系测试分类', 'volume': 2}
                },
                'to_node': {
                    'label': 'Volume',
                    'properties': {'name': '关系测试卷册'}
                },
                'relationship_type': 'BELONGS_TO',
                'properties': {'created_by': 'test'}
            }
            
            created_rel = relationship_crud.create(test_relationship)
            if not created_rel:
                return False
            
            # 测试读取关系
            read_rel = relationship_crud.read({
                'from_node': test_relationship['from_node'],
                'to_node': test_relationship['to_node'],
                'relationship_type': 'BELONGS_TO'
            })
            if not read_rel:
                return False
            
            # 测试删除关系
            delete_success = relationship_crud.delete({
                'from_node': test_relationship['from_node'],
                'to_node': test_relationship['to_node'],
                'relationship_type': 'BELONGS_TO'
            })
            if not delete_success:
                return False
            
            # 清理测试节点
            category_crud.delete({'name': '关系测试分类', 'volume': 2})
            volume_crud.delete('关系测试卷册')
            
            return True
            
        except Exception as e:
            logger.error(f"关系CRUD测试失败: {e}")
            return False
    
    def test_search_crud(self) -> bool:
        """测试搜索CRUD操作"""
        try:
            search_crud = self.kg_manager.search
            
            # 测试全文搜索
            search_results = search_crud.full_text_search('阿司匹林', limit=5)
            # 这个测试可能没有结果，但不应该出错
            if not isinstance(search_results, list):
                return False
            
            # 测试分类搜索
            category_results = search_crud.search_by_category('化学药品', volume=2, limit=5)
            # 同样，可能没有结果但不应该出错
            if not isinstance(category_results, list):
                return False
            
            # 测试搜索建议
            suggestions = search_crud.get_search_suggestions('阿', limit=5)
            # 应该返回一个列表（可能为空）
            if not isinstance(suggestions, list):
                return False
            
            # 测试高级搜索
            advanced_results = search_crud.advanced_search({
                'volume': 1,
                'limit': 5
            })
            if not isinstance(advanced_results, list):
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"搜索CRUD测试失败: {e}")
            return False
    
    def test_integration(self) -> bool:
        """测试集成功能"""
        try:
            # 测试知识图谱管理器的整体功能
            
            # 测试统计信息
            stats = self.kg_manager.get_overall_statistics()
            if not isinstance(stats, dict):
                return False
            
            # 测试初始化（应该是幂等的）
            self.kg_manager.initialize_knowledge_graph()
            # 这个可能失败（如果已经初始化过），但不应该抛出异常
            
            return True
            
        except Exception as e:
            logger.error(f"集成测试失败: {e}")
            return False
    
    def cleanup(self):
        """清理测试数据"""
        try:
            # 清理测试药品（只清理Neo4j）
            try:
                # 清理可能的测试药品节点
                delete_query = "MATCH (m:Medicine) WHERE toInteger(m.doc_id) >= 9999990 DETACH DELETE m"
                self.kg_manager.medicine.neo4j.execute_query(delete_query)
            except Exception:
                pass
            
            # 清理测试分类
            try:
                self.kg_manager.category.delete({'name': '测试分类', 'volume': 1})
                self.kg_manager.category.delete({'name': '关系测试分类', 'volume': 2})
            except Exception:
                pass
            
            # 清理测试卷册
            test_volumes = ['测试卷册', '关系测试卷册']
            for volume_name in test_volumes:
                try:
                    self.kg_manager.volume.delete(volume_name)
                except Exception:
                    pass  # 忽略清理错误
            
            # 额外清理：直接从Neo4j删除可能残留的测试节点
            try:
                # 清理测试Medicine节点（已在上面处理）
                pass
                
                # 清理测试Category节点
                delete_query = "MATCH (c:Category) WHERE c.name CONTAINS '测试' DETACH DELETE c"
                self.kg_manager.category.neo4j.execute_query(delete_query)
                
                # 清理测试Volume节点
                delete_query = "MATCH (v:Volume) WHERE v.name CONTAINS '测试' DETACH DELETE v"
                self.kg_manager.volume.neo4j.execute_query(delete_query)
                
            except Exception:
                pass  # 忽略Neo4j清理错误
                
        except Exception as e:
            logger.warning(f"清理测试数据时出错: {e}")
    
    def close(self):
        """关闭连接"""
        self.kg_manager.close_all()


def main():
    """主测试函数"""
    tester = CRUDTester()
    
    try:
        # 运行测试
        results = tester.run_all_tests()
        
        # 打印结果
        print("\n" + "="*50)
        print("CRUD功能测试结果")
        print("="*50)
        print(f"总测试数: {results['total_tests']}")
        print(f"通过: {results['passed']}")
        print(f"失败: {results['failed']}")
        print(f"成功率: {results['passed']/results['total_tests']*100:.1f}%")
        
        print("\n详细结果:")
        for detail in results['details']:
            status_symbol = "✓" if detail['status'] == 'PASSED' else "✗"
            print(f"{status_symbol} {detail['test']}: {detail['status']} - {detail['message']}")
        
        return results['failed'] == 0
        
    except Exception as e:
        logger.error(f"测试运行失败: {e}")
        return False
        
    finally:
        # 清理和关闭
        tester.cleanup()
        tester.close()


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
