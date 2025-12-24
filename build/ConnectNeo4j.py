"""
Neo4j数据库连接模块
连接信息:
username: neo4j
password: 1768157228ABC
bolt://localhost:7687

https://blog.csdn.net/m0_66418976/article/details/145079450
1.如果在此之前多次尝试打开Neo4j无响应，需要打开“任务管理器”，在后台进程中找到Neo4j，右键点击结束任务
2.打开“设置”，搜索“Defender”，点击“启用或关闭Windows Defender防火墙”，将防火墙关闭
3.断开网络，以管理员身份进行打开Neo4j，成功！
"""

from neo4j import GraphDatabase
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class Neo4jConnection:
    def __init__(self, uri, username, password):
        """
        初始化Neo4j连接
        
        Args:
            uri (str): Neo4j数据库URI
            username (str): 用户名
            password (str): 密码
        """
        self.uri = uri
        self.username = username
        self.password = password
        self.driver = None
        
    def connect(self):
        """建立Neo4j连接"""
        try:
            self.driver = GraphDatabase.driver(
                self.uri, 
                auth=(self.username, self.password)
            )
            logger.info("成功连接到Neo4j数据库")
            return True
        except Exception as e:
            logger.error(f"连接Neo4j数据库失败: {e}")
            return False
    
    def close(self):
        """关闭Neo4j连接"""
        if self.driver:
            self.driver.close()
            logger.info("Neo4j连接已关闭")
    
    def test_connection(self):
        """测试数据库连接"""
        if not self.driver:
            logger.error("数据库未连接")
            return False
            
        try:
            with self.driver.session() as session:
                result = session.run("RETURN 'Hello Neo4j!' as message")
                record = result.single()
                logger.info(f"连接测试成功: {record['message']}")
                return True
        except Exception as e:
            logger.error(f"连接测试失败: {e}")
            return False
    
    def execute_query(self, query, parameters=None):
        """
        执行Cypher查询
        
        Args:
            query (str): Cypher查询语句
            parameters (dict): 查询参数
            
        Returns:
            list: 查询结果
        """
        if not self.driver:
            logger.error("数据库未连接")
            return None
            
        try:
            with self.driver.session() as session:
                result = session.run(query, parameters or {})
                return [record for record in result]
        except Exception as e:
            logger.error(f"查询执行失败: {e}")
            return None
    
    def create_node(self, label, properties):
        """
        创建节点
        
        Args:
            label (str): 节点标签
            properties (dict): 节点属性
            
        Returns:
            bool: 创建是否成功
        """
        if not properties:
            properties = {}
            
        # 构建属性字符串
        prop_string = ", ".join([f"{k}: ${k}" for k in properties.keys()])
        query = f"CREATE (n:{label} {{{prop_string}}}) RETURN n"
        
        result = self.execute_query(query, properties)
        return result is not None
    
    def find_nodes(self, label, properties=None):
        """
        查找节点
        
        Args:
            label (str): 节点标签
            properties (dict): 查找条件
            
        Returns:
            list: 找到的节点
        """
        if properties:
            prop_string = " AND ".join([f"n.{k} = ${k}" for k in properties.keys()])
            query = f"MATCH (n:{label}) WHERE {prop_string} RETURN n"
            return self.execute_query(query, properties)
        else:
            query = f"MATCH (n:{label}) RETURN n"
            return self.execute_query(query)
    
    def delete_nodes(self, label, properties=None):
        """
        删除节点
        
        Args:
            label (str): 节点标签
            properties (dict): 删除条件，如果为None则删除所有该标签的节点
            
        Returns:
            int: 删除的节点数量，失败返回None
        """
        if properties:
            prop_string = " AND ".join([f"n.{k} = ${k}" for k in properties.keys()])
            query = f"MATCH (n:{label}) WHERE {prop_string} DELETE n RETURN count(n) as deleted_count"
            result = self.execute_query(query, properties)
        else:
            query = f"MATCH (n:{label}) DELETE n RETURN count(n) as deleted_count"
            result = self.execute_query(query)
        
        if result:
            deleted_count = result[0]['deleted_count'] if result else 0
            logger.info(f"成功删除 {deleted_count} 个 {label} 节点")
            return deleted_count
        return None

def main():
    """主函数 - 连接测试"""
    # 连接配置
    URI = "bolt://localhost:7687"  # Neo4j默认bolt端口
    USERNAME = "neo4j"
    PASSWORD = "1768157228ABC"
    
    # 创建连接实例
    neo4j_conn = Neo4jConnection(URI, USERNAME, PASSWORD)
    
    try:
        # 建立连接
        if neo4j_conn.connect():
            # 测试连接
            neo4j_conn.test_connection()
            
            # 示例：创建一个测试节点
            test_properties = {
                "name": "测试节点",
                "type": "example",
                "created_at": "2024-11-02"
            }
            
            if neo4j_conn.create_node("TestNode", test_properties):
                logger.info("测试节点创建成功")
                
                # 示例：查找节点
                nodes = neo4j_conn.find_nodes("TestNode")
                if nodes:
                    logger.info(f"找到 {len(nodes)} 个TestNode节点")
                
                # 测试完成后删除测试节点
                logger.info("开始清理测试数据...")
                deleted_count = neo4j_conn.delete_nodes("TestNode")
                if deleted_count is not None:
                    logger.info("测试节点清理完成")
                else:
                    logger.error("测试节点清理失败")
                
    except Exception as e:
        logger.error(f"运行时错误: {e}")
    finally:
        # 关闭连接
        neo4j_conn.close()

if __name__ == "__main__":
    main()
