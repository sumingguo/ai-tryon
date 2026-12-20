# module_app outfit
# 场景穿搭推荐模块
# 路由由 discover.py 自动扫描注册，无需手动挂载
#
# 注意：ai_tryon_history 表的 batch_id 字段当前无索引，
# 若穿搭推荐接口需按 batch_id 查询历史记录，建议补建索引：
# ALTER TABLE `ai_tryon_history` ADD INDEX `idx_batch_id` (`batch_id`);
