-- 字典：文档向量化状态
INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, create_time, remark)
SELECT 1888888888888000001, '文档向量化状态', 'sys_document_status', NOW(), '知识库文档向量化状态'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_type WHERE dict_type = 'sys_document_status');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888000101, 1, '未向量化', '0', 'sys_document_status', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_document_status' AND dict_value = '0');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888000102, 2, '已向量化', '1', 'sys_document_status', 'Y', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_document_status' AND dict_value = '1');

INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, is_default, create_time, status)
SELECT 1888888888888000103, 3, '向量化失败', '2', 'sys_document_status', 'N', NOW(), '1'
WHERE NOT EXISTS (SELECT 1 FROM sys_dict_data WHERE dict_type = 'sys_document_status' AND dict_value = '2');
