# 知识图谱CRUD操作文档

本模块提供了完整的知识图谱增删改查（CRUD）功能，支持对药典知识图谱中的各种实体和关系进行操作。

## 模块结构

```
CURD/
├── __init__.py              # 模块初始化和统一接口
├── base_crud.py            # 基础CRUD抽象类
├── medicine_crud.py        # 药品条目CRUD操作
├── category_crud.py        # 分类CRUD操作
├── volume_crud.py          # 卷册CRUD操作
├── relationship_crud.py    # 关系CRUD操作
├── search_crud.py          # 搜索和查询功能
├── test_crud.py           # 功能测试文件
├── example_usage.py       # 使用示例
└── README.md              # 本文档
```

## 核心组件

### 1. KnowledgeGraphManager
统一的知识图谱管理器，提供所有CRUD功能的入口。

```python
from CURD import KnowledgeGraphManager

# 创建管理器实例
with KnowledgeGraphManager() as kg:
    # 使用各种CRUD功能
    medicine = kg.medicine.read(doc_id)
    categories = kg.category.list_all()
    search_results = kg.search.full_text_search("阿司匹林")
```

### 2. 各种CRUD类

- **MedicineCRUD**: 药品条目的增删改查
- **CategoryCRUD**: 分类的增删改查
- **VolumeCRUD**: 卷册的增删改查
- **RelationshipCRUD**: 关系的增删改查
- **SearchCRUD**: 高级搜索和查询功能

## 快速开始

### 1. 基础设置

```python
from CURD import KnowledgeGraphManager

# 使用默认连接参数
kg = KnowledgeGraphManager()

# 或指定连接参数
kg = KnowledgeGraphManager(
    neo4j_uri="bolt://localhost:7687",
    neo4j_user="neo4j",
    neo4j_password="your_password"
)
```

### 2. 初始化知识图谱

```python
# 创建基础结构（药典根节点、卷册、分类等）
success = kg.initialize_knowledge_graph()
if success:
    print("知识图谱初始化成功")
```

### 3. 数据同步

```python
# 从PostgreSQL同步数据到Neo4j
success = kg.sync_data_from_postgres()
if success:
    print("数据同步成功")
```

## 详细使用说明

### 药品条目操作

```python
# 创建药品
medicine_data = {
    'volume': 1,
    'doc_id': 12345,
    'name_cn': '阿司匹林',
    'name_en': 'Aspirin',
    'category': '化学药品',
    'content': '详细内容...'
}
created = kg.medicine.create(medicine_data)

# 读取药品
medicine = kg.medicine.read(12345)  # 按doc_id
medicine = kg.medicine.read({'name_cn': '阿司匹林'})  # 按条件

# 更新药品
success = kg.medicine.update(12345, {'name_en': 'Updated Aspirin'})

# 删除药品
success = kg.medicine.delete(12345)

# 搜索药品
results = kg.medicine.search({'category': '化学药品', 'volume': 2})
results = kg.medicine.search({'name_pattern': '阿司'})
```

### 分类操作

```python
# 创建分类
category_data = {
    'name': '新分类',
    'volume': 1,
    'range_start': 50000,
    'range_end': 50100,
    'description': '分类描述'
}
created = kg.category.create(category_data)

# 获取分类下的药品
medicines = kg.category.get_medicines({'name': '化学药品', 'volume': 2})
count = kg.category.get_medicines_count({'name': '化学药品', 'volume': 2})
```

### 卷册操作

```python
# 创建卷册
volume_data = {
    'name': '第五部',
    'volume_number': 5,
    'description': '新增卷册',
    'year': 2025
}
created = kg.volume.create(volume_data)

# 获取卷册下的分类
categories = kg.volume.get_categories(1)  # 第一部的所有分类
```

### 关系操作

```python
# 创建关系
relationship_data = {
    'from_node': {
        'label': 'Medicine',
        'properties': {'doc_id': '12345'}
    },
    'to_node': {
        'label': 'Category',
        'properties': {'name': '化学药品', 'volume': 2}
    },
    'relationship_type': 'BELONGS_TO',
    'properties': {'created_by': 'system'}
}
created = kg.relationship.create(relationship_data)

# 批量创建关系
kg.relationship.create_medicine_category_relationships()
kg.relationship.create_category_volume_relationships()
```

### 搜索功能

```python
# 全文搜索
results = kg.search.full_text_search('阿司匹林', limit=10)

# 按分类搜索
results = kg.search.search_by_category('化学药品', volume=2)

# 按通则搜索
results = kg.search.search_by_common_rule('0238')

# 高级搜索
results = kg.search.advanced_search({
    'text_query': '阿司匹林',
    'volume': 2,
    'category': '化学药品',
    'limit': 20
})

# 路径搜索
paths = kg.search.search_path(
    start_node={'label': 'Medicine', 'properties': {'doc_id': '12345'}},
    end_node={'label': 'Volume', 'properties': {'volume_number': 2}},
    max_depth=3
)

# 邻居搜索
neighbors = kg.search.search_neighbors(
    node_info={'label': 'Medicine', 'properties': {'doc_id': '12345'}},
    depth=2
)

# 搜索建议
suggestions = kg.search.get_search_suggestions('阿司', limit=10)
```

## 统计信息

```python
# 获取整体统计
stats = kg.get_overall_statistics()
print(f"药品总数: {stats['medicines']['total']}")
print(f"分类总数: {stats['categories']['total']}")
print(f"关系总数: {stats['relationships']['total']}")

# 获取各组件的详细统计
medicine_stats = kg.medicine.get_statistics()
category_stats = kg.category.get_statistics()
volume_stats = kg.volume.get_statistics()
relationship_stats = kg.relationship.get_relationship_statistics()
```

## 错误处理

所有CRUD操作都包含适当的错误处理：

```python
try:
    medicine = kg.medicine.create(medicine_data)
    print("创建成功")
except ValueError as e:
    print(f"数据验证错误: {e}")
except RuntimeError as e:
    print(f"操作失败: {e}")
except Exception as e:
    print(f"未知错误: {e}")
```

## 最佳实践

### 1. 使用上下文管理器

```python
# 推荐方式：自动管理连接
with KnowledgeGraphManager() as kg:
    # 进行各种操作
    results = kg.search.full_text_search("query")
# 连接自动关闭
```

### 2. 批量操作

```python
# 对于大量数据，使用批量操作
medicines = []
for i in range(1000):
    medicine_data = {...}
    medicines.append(medicine_data)

# 分批处理
batch_size = 100
for i in range(0, len(medicines), batch_size):
    batch = medicines[i:i+batch_size]
    for medicine in batch:
        kg.medicine.create(medicine)
```

### 3. 事务处理

```python
# 对于需要保证一致性的操作，使用事务
try:
    # 创建药品
    medicine = kg.medicine.create(medicine_data)
    
    # 创建关系
    relationship = kg.relationship.create(relationship_data)
    
    print("操作成功")
except Exception as e:
    print(f"操作失败，已回滚: {e}")
```

## 测试

运行测试以验证功能：

```bash
python test_crud.py
```

查看使用示例：

```bash
python example_usage.py
```

## 性能优化建议

1. **索引优化**: 确保Neo4j和PostgreSQL中的关键字段都有适当的索引
2. **批量操作**: 对于大量数据操作，使用批量接口
3. **连接池**: 使用连接池管理数据库连接
4. **缓存**: 对于频繁查询的数据，考虑使用缓存
5. **分页**: 对于大结果集，使用分页查询

## 扩展功能

本CRUD系统设计为可扩展的，您可以：

1. 继承基础CRUD类创建新的实体类型
2. 添加新的关系类型
3. 扩展搜索功能
4. 添加新的数据源支持

## 注意事项

1. 确保Neo4j和PostgreSQL服务正在运行
2. 检查数据库连接配置
3. 对于生产环境，请使用适当的错误处理和日志记录
4. 定期备份数据
5. 监控系统性能和资源使用情况

## 支持

如有问题或建议，请查看：
- 测试文件中的示例用法
- 日志输出中的错误信息
- 各个CRUD类的文档字符串
