"""
连接PostgreSQL数据库，处理 pharmacopoeia_items 表中的 name_pinyin 和 name_en 字段数据清理

处理规则：
1. name_pinyin 或 name_en 只有英文字符：不用操作
2. name_pinyin 或 name_en 有数字和英文：不用操作
3. name_pinyin 或 name_en 只有数字：把该值插入 content 的第一行/第二行（先拼音后英文），清空对应字段
7. 只有一个英文字母：视为无效信息，插入 content 开头并清空字段
8. 没有英文字符：视为非英文信息，插入 content 开头并清空字段
4. name_pinyin 有中文字符、name_en 有中文字符：把 name_pinyin 插入 content 第一行，name_en 插入第二行，清空两字段
5. name_pinyin 有中文字符、name_en 没有中文字符：把 name_pinyin 插入 content 第一行，清空 name_pinyin
6. name_pinyin 没有中文字符、name_en 有中文字符：把 name_en 插入 content 第一行，清空 name_en

输出日志到：KnowledgeGraph/Postgres/update_name_en_content_<日期>.log

对接说明：
- 使用 KnowledgeGraph/Postgres 下的连接管理（Postgres.connection）
- 使用 item_id 作为主键字段（见 schema.sql）
"""

import sys
from pathlib import Path
import logging
import re
from datetime import datetime
import os
from typing import Optional, Tuple

# 将 KnowledgeGraph 目录加入 sys.path，确保可导入 Postgres 包
CURRENT_DIR = Path(__file__).resolve().parent
KG_DIR = CURRENT_DIR.parent
if str(KG_DIR) not in sys.path:
    sys.path.insert(0, str(KG_DIR))

# 配置日志
log_dir = "KnowledgeGraph/Postgres/log/"
os.makedirs(log_dir, exist_ok=True)
log_filename = f"{log_dir}/update_name_en_content_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_filename, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class PharmacoPoeiaUpdater:
    def __init__(self, host, database, username, password, port=5433):
        """
        初始化PostgreSQL连接参数
        
        Args:
            host (str): 数据库主机地址
            database (str): 数据库名称
            username (str): 用户名
            password (str): 密码
            port (int): 端口号，默认5433
        """
        self.host = host
        self.database = database
        self.username = username
        self.password = password
        self.port = port
        
    def connect(self):
        """建立数据库连接（使用连接池管理），仅做连通性验证"""
        try:
            from Postgres.connection import get_connection_pool, init_connection_pool
            # 初始化或重置连接池
            init_connection_pool(
                min_connections=1,
                max_connections=10,
                config={
                    'host': self.host,
                    'port': str(self.port),
                    'database': self.database,
                    'user': self.username,
                    'password': self.password
                }
            )
            # 验证一次 SELECT 1
            from Postgres.connection import get_connection
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    _ = cur.fetchone()
            logger.info("成功连接到PostgreSQL数据库（连接池）")
            return True
        except Exception as e:
            logger.error(f"连接PostgreSQL数据库失败: {e}")
            return False
    
    def close(self):
        """关闭数据库连接"""
        try:
            from Postgres.connection import close_all_connections
            close_all_connections()
            logger.info("PostgreSQL连接池已关闭")
        except Exception:
            logger.info("关闭连接池时发生异常，忽略")
    
    def has_chinese(self, text):
        """检查文本是否包含中文字符"""
        if not text:
            return False
        return bool(re.search(r'[\u4e00-\u9fff]', text))
    
    def is_only_digits(self, text):
        """检查文本是否只包含数字"""
        if not text:
            return False
        return text.isdigit()
    
    def is_only_english(self, text):
        """检查文本是否只包含英文字符"""
        if not text:
            return False
        return bool(re.match(r'^[a-zA-Z]+$', text))
    
    def has_english(self, text):
        """检查是否包含至少一个英文字符"""
        if not text:
            return False
        return bool(re.search(r'[a-zA-Z]', text))
    
    def is_single_english_letter(self, text):
        """检查是否只有一个英文字母"""
        if not text:
            return False
        return bool(re.match(r'^[a-zA-Z]$', text))
    
    def has_english_and_digits(self, text):
        """检查文本是否包含英文和数字"""
        if not text:
            return False
        has_alpha = bool(re.search(r'[a-zA-Z]', text))
        has_digit = bool(re.search(r'\d', text))
        return has_alpha and has_digit
    
    def insert_to_content_beginning(self, current_content, new_lines):
        """将新行插入到content的开头"""
        if not new_lines:
            return current_content
        
        if not current_content:
            return '\n'.join(new_lines)
        
        # 将新行插入到现有内容的开头
        return '\n'.join(new_lines) + '\n' + current_content
    
    def process_record(self, record_id, name_pinyin, name_en, content):
        """
        处理单条记录的逻辑
        
        Returns:
            tuple: (需要更新, 新的name_pinyin, 新的name_en, 新的content, 操作描述)
        """
        operations = []
        new_name_pinyin = name_pinyin
        new_name_en = name_en
        new_content = content or ""
        content_additions = []
        
        # 检查name_pinyin
        if name_pinyin:
            if self.is_only_digits(name_pinyin):
                # 只有数字：插入content第一行，清空字段
                content_additions.append(name_pinyin)
                new_name_pinyin = None
                operations.append(f"name_pinyin只有数字'{name_pinyin}'，移至content并清空字段")
            elif self.is_single_english_letter(name_pinyin):
                # 只有一个英文字母：视为无效，移至content
                content_additions.append(name_pinyin)
                new_name_pinyin = None
                operations.append(f"name_pinyin只有一个英文字母'{name_pinyin}'，移至content并清空字段")
            elif self.is_only_english(name_pinyin):
                # 只有英文：不操作
                operations.append(f"name_pinyin只有英文'{name_pinyin}'，保持不变")
            elif self.has_english_and_digits(name_pinyin) and not self.has_chinese(name_pinyin):
                # 英文+数字：不操作
                operations.append(f"name_pinyin有英文和数字'{name_pinyin}'，保持不变")
            elif self.has_chinese(name_pinyin):
                # 有中文字符：需要移至content
                content_additions.append(name_pinyin)
                new_name_pinyin = None
                operations.append(f"name_pinyin有中文字符'{name_pinyin}'，移至content并清空字段")
            elif not self.has_english(name_pinyin):
                # 没有英文字符：移至content
                content_additions.append(name_pinyin)
                new_name_pinyin = None
                operations.append(f"name_pinyin没有英文字符'{name_pinyin}'，移至content并清空字段")
        
        # 检查name_en
        if name_en:
            if self.is_only_digits(name_en):
                # 只有数字：插入content，清空字段
                content_additions.append(name_en)
                new_name_en = None
                operations.append(f"name_en只有数字'{name_en}'，移至content并清空字段")
            elif self.is_single_english_letter(name_en):
                # 只有一个英文字母：视为无效，移至content
                content_additions.append(name_en)
                new_name_en = None
                operations.append(f"name_en只有一个英文字母'{name_en}'，移至content并清空字段")
            elif self.is_only_english(name_en):
                # 只有英文：不操作
                operations.append(f"name_en只有英文'{name_en}'，保持不变")
            elif self.has_english_and_digits(name_en) and not self.has_chinese(name_en):
                # 英文+数字：不操作
                operations.append(f"name_en有英文和数字'{name_en}'，保持不变")
            elif self.has_chinese(name_en):
                # 有中文字符：需要移至content
                content_additions.append(name_en)
                new_name_en = None
                operations.append(f"name_en有中文字符'{name_en}'，移至content并清空字段")
            elif not self.has_english(name_en):
                # 没有英文字符：移至content
                content_additions.append(name_en)
                new_name_en = None
                operations.append(f"name_en没有英文字符'{name_en}'，移至content并清空字段")
        
        # 更新content
        if content_additions:
            new_content = self.insert_to_content_beginning(new_content, content_additions)
        
        # 判断是否需要更新
        needs_update = (new_name_pinyin != name_pinyin or 
                       new_name_en != name_en or 
                       new_content != (content or ""))
        
        return needs_update, new_name_pinyin, new_name_en, new_content, "; ".join(operations)
    
    def update_records(self):
        """更新所有需要处理的记录"""
        try:
            from Postgres.connection import get_transaction_connection
            # 在同一个事务连接中查询并更新，避免游标提前关闭
            with get_transaction_connection() as conn:
                with conn.cursor() as cursor:
                    # 查询所有记录（使用 item_id 主键）
                    query = """
                    SELECT item_id, name_pinyin, name_en, content 
                    FROM pharmacopoeia_items 
                    ORDER BY item_id
                    """
                    cursor.execute(query)
                    records = cursor.fetchall()
                    
                    logger.info(f"开始处理 {len(records)} 条记录")
                    
                    updated_count = 0
                    processed_count = 0
                    
                    for record in records:
                        record_id, name_pinyin, name_en, content = record
                        processed_count += 1
                        
                        # 处理记录
                        needs_update, new_name_pinyin, new_name_en, new_content, operations = self.process_record(
                            record_id, name_pinyin, name_en, content
                        )
                        
                        if needs_update:
                            # 执行更新
                            update_query = """
                            UPDATE pharmacopoeia_items 
                            SET name_pinyin = %s, name_en = %s, content = %s 
                            WHERE item_id = %s
                            """
                            cursor.execute(update_query, (new_name_pinyin, new_name_en, new_content, record_id))
                            updated_count += 1
                            
                            logger.info(f"记录ID {record_id}: {operations}")
                        
                        # 每处理100条记录提交一次
                        if processed_count % 100 == 0:
                            conn.commit()
                            logger.info(f"已处理 {processed_count} 条记录，已更新 {updated_count} 条")
                    
                    # 最终提交
                    conn.commit()
                    logger.info(f"处理完成！总共处理 {processed_count} 条记录，更新了 {updated_count} 条记录")
            
            return True
            
        except Exception as e:
            logger.error(f"更新记录时发生错误: {e}")
            return False

def main():
    """主函数"""
    # 导入项目的数据库配置
    try:
        from Postgres.database import DB_CONFIG
        # 转换配置格式以匹配 PharmacoPoeiaUpdater 的参数
        db_config = {
            'host': DB_CONFIG['host'],
            'database': DB_CONFIG['database'],
            'username': DB_CONFIG['user'],
            'password': DB_CONFIG['password'],
            'port': DB_CONFIG['port']
        }
        logger.info(f"使用项目配置连接数据库: {db_config['host']}:{db_config['port']}/{db_config['database']}")
    except ImportError:
        logger.warning("无法导入项目数据库配置，使用默认配置")
        # 备用配置
        db_config = {
            'host': 'localhost',
            'database': 'pharmacopoeia',
            'username': 'postgres',
            'password': 'postgresql',
            'port': 5433
        }
    
    logger.info("开始执行pharmacopoeia_items表数据清理任务")
    
    # 创建更新器实例
    updater = PharmacoPoeiaUpdater(**db_config)
    
    try:
        # 连接数据库
        if updater.connect():
            # 执行更新
            success = updater.update_records()
            
            if success:
                logger.info("数据清理任务执行成功")
            else:
                logger.error("数据清理任务执行失败")
        else:
            logger.error("无法连接到数据库，任务终止")
            
    except Exception as e:
        logger.error(f"执行过程中发生未预期的错误: {e}")
    finally:
        # 关闭连接
        updater.close()
        logger.info(f"日志文件保存在: {log_filename}")

if __name__ == "__main__":
    main()
