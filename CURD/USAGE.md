# 知识图谱CRUD使用指南

## 快速开始

### 1. 导入模块

```python
from KnowledgeGraph.CURD import KnowledgeGraphManager
```

### 2. 创建管理器实例

```python
# 使用默认配置
kg = KnowledgeGraphManager()

# 或指定Neo4j连接参数
kg = KnowledgeGraphManager(
    neo4j_uri="bolt://localhost:7687",
    neo4j_user="neo4j", 
    neo4j_password="your_password"
)
```

### 3. 基本操作示例

```python
# 使用上下文管理器（推荐）
with KnowledgeGraphManager() as kg:
    # 初始化知识图谱
    kg.initialize_knowledge_graph()
    
    # 药品操作
    medicine = kg.medicine.read(doc_id=12345)
    medicines = kg.medicine.search({'category': '化学药品'})
    
    # 搜索功能
    results = kg.search.full_text_search('阿司匹林')
    suggestions = kg.search.get_search_suggestions('阿')
    
    # 统计信息
    stats = kg.get_overall_statistics()
    print(f"总药品数: {stats['medicines']['total']}")
```

## 主要功能

### 药品管理 (kg.medicine)
- `create(data)` - 创建药品
- `read(doc_id)` - 读取药品
- `update(doc_id, data)` - 更新药品
- `delete(doc_id)` - 删除药品
- `search(conditions)` - 搜索药品

### 分类管理 (kg.category)
- `create(data)` - 创建分类
- `get_by_volume(volume)` - 获取指定卷的分类
- `get_medicines_count(identifier)` - 获取分类下药品数量

### 卷册管理 (kg.volume)
- `create_predefined_volumes()` - 创建预定义卷册
- `get_categories(identifier)` - 获取卷册下的分类

### 关系管理 (kg.relationship)
- `create(data)` - 创建关系
- `create_medicine_category_relationships()` - 批量创建药品-分类关系

### 搜索功能 (kg.search)
- `full_text_search(query)` - 全文搜索
- `search_by_category(category)` - 按分类搜索
- `search_by_common_rule(rule_code)` - 按通则搜索
- `get_search_suggestions(query)` - 获取搜索建议

## 运行测试

```bash
cd KnowledgeGraph/CURD
python test_crud.py
```

## 查看示例

```bash
cd KnowledgeGraph/CURD  
python example_usage.py
```

详细文档请参考 [README.md](README.md)
