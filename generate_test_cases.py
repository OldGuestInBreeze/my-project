import openpyxl
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill

# Create a new workbook
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "企业真实性信息抓取系统测试用例"

# Define styles
header_font = Font(name='宋体', size=11, bold=True)
title_font = Font(name='宋体', size=14, bold=True)
center_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
left_alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)
thin_border = Border(
    left=Side(style='thin'),
    right=Side(style='thin'),
    top=Side(style='thin'),
    bottom=Side(style='thin')
)
header_fill = PatternFill(start_color='D9E1F2', end_color='D9E1F2', fill_type='solid')

# Set column widths
ws.column_dimensions['A'].width = 15
ws.column_dimensions['B'].width = 15
ws.column_dimensions['C'].width = 25
ws.column_dimensions['D'].width = 35
ws.column_dimensions['E'].width = 30
ws.column_dimensions['F'].width = 25
ws.column_dimensions['G'].width = 15

# Row 0: Title
ws.merge_cells('A1:G1')
ws['A1'] = '模板名称：企业真实性信息抓取系统'
ws['A1'].font = title_font
ws['A1'].alignment = center_alignment

# Row 1: Headers
headers = ['用例编号', '模块', '前置条件', '测试步骤', '预期结果', '实际结果', '备注']
for col, header in enumerate(headers, 1):
    cell = ws.cell(row=2, column=col, value=header)
    cell.font = header_font
    cell.alignment = center_alignment
    cell.border = thin_border
    cell.fill = header_fill

# Test cases data
test_cases = [
    # Authentication Module
    ['TC-AUTH-001', '用户认证', '系统已启动，数据库已初始化', '1. 打开登录页面\n2. 输入用户名：admin\n3. 输入密码：Admin123!\n4. 点击登录按钮', '登录成功，跳转到仪表盘页面，获取JWT token', '', ''],
    ['TC-AUTH-002', '用户认证', '系统已启动，数据库已初始化', '1. 打开登录页面\n2. 输入用户名：admin\n3. 输入错误密码：WrongPass123!\n4. 点击登录按钮', '登录失败，提示用户名或密码错误', '', ''],
    ['TC-AUTH-003', '用户认证', '系统已启动，数据库已初始化', '1. 打开登录页面\n2. 输入不存在的用户名：nonexist\n3. 输入任意密码\n4. 点击登录按钮', '登录失败，提示用户名或密码错误', '', ''],
    ['TC-AUTH-004', '用户认证', '已登录用户', '1. 访问 /api/auth/me 接口\n2. 携带有效的JWT token', '返回当前用户信息（用户名、角色等）', '', ''],
    ['TC-AUTH-005', '用户认证', '未登录状态', '1. 访问需要认证的接口\n2. 不携带token或携带无效token', '返回401未授权错误', '', ''],
    
    # Dashboard Module
    ['TC-DASH-001', '仪表盘', '已登录用户', '1. 访问仪表盘页面\n2. 查看统计数据', '显示企业总数、任务总数、运行中任务数、失败任务数、活跃代理数、成功率、队列大小', '', ''],
    ['TC-DASH-002', '仪表盘', '已登录用户', '1. 打开WebSocket监控连接\n2. 等待3秒', '接收实时统计数据更新', '', ''],
    
    # Site Configuration Module
    ['TC-SITE-001', '站点配置', '已登录的config_admin或super_admin角色用户', '1. 进入站点配置页面\n2. 点击新增按钮\n3. 输入站点名称：test_site\n4. 输入域名：example.com\n5. 输入列表页URL模板\n6. 点击保存', '站点配置创建成功，显示在列表中', '', ''],
    ['TC-SITE-002', '站点配置', '已登录的config_admin或super_admin角色用户', '1. 进入站点配置页面\n2. 点击新增按钮\n3. 输入已存在的站点名称\n4. 点击保存', '创建失败，提示站点名称已存在', '', ''],
    ['TC-SITE-003', '站点配置', '已存在站点配置', '1. 进入站点配置页面\n2. 选择一个站点\n3. 修改站点信息\n4. 点击保存', '站点配置更新成功', '', ''],
    ['TC-SITE-004', '站点配置', '已存在站点配置', '1. 进入站点配置页面\n2. 选择一个站点\n3. 点击删除按钮\n4. 确认删除', '站点配置删除成功，从列表中移除', '', ''],
    ['TC-SITE-005', '站点配置', '已登录的normal_user角色用户', '1. 尝试创建站点配置\n2. 提交请求', '返回403权限不足错误', '', ''],
    
    # Proxy Pool Module
    ['TC-PROXY-001', '代理池', '已登录的config_admin或super_admin角色用户', '1. 进入代理池页面\n2. 点击新增按钮\n3. 输入代理地址：192.168.1.1\n4. 输入端口：8080\n5. 点击保存', '代理配置创建成功，显示在列表中', '', ''],
    ['TC-PROXY-002', '代理池', '已登录的config_admin或super_admin角色用户', '1. 进入代理池页面\n2. 选择一个代理\n3. 修改代理信息\n4. 点击保存', '代理配置更新成功', '', ''],
    ['TC-PROXY-003', '代理池', '已存在代理配置', '1. 进入代理池页面\n2. 选择一个代理\n3. 点击删除按钮\n4. 确认删除', '代理配置删除成功，从列表中移除', '', ''],
    ['TC-PROXY-004', '代理池', '已登录的normal_user角色用户', '1. 尝试创建代理配置\n2. 提交请求', '返回403权限不足错误', '', ''],
    
    # Crawl Task Module
    ['TC-TASK-001', '抓取任务', '已登录用户，已配置站点', '1. 进入任务提交页面\n2. 选择站点\n3. 输入企业名称：测试企业\n4. 点击提交', '任务提交成功，返回任务ID，状态为queued', '', ''],
    ['TC-TASK-002', '抓取任务', '已登录用户，已配置站点', '1. 进入任务提交页面\n2. 选择站点\n3. 上传包含企业名称的Excel文件\n4. 点击提交', '批量任务提交成功，返回任务ID列表', '', ''],
    ['TC-TASK-003', '抓取任务', '已登录用户', '1. 进入任务列表页面\n2. 查看任务列表\n3. 使用状态筛选', '显示符合条件的任务列表，支持分页', '', ''],
    ['TC-TASK-004', '抓取任务', '已登录用户', '1. 进入任务列表页面\n2. 使用关键词搜索', '显示包含关键词的任务', '', ''],
    ['TC-TASK-005', '抓取任务', '已登录的ops_user或更高权限用户', '1. 选择失败的任务\n2. 点击重试按钮', '任务状态重置为queued，重新入队执行', '', ''],
    ['TC-TASK-006', '抓取任务', '已登录用户', '1. 提交任务时不提供企业名称\n2. 点击提交', '返回400错误，提示请提供企业名称', '', ''],
    
    # Company Record Module
    ['TC-COMP-001', '企业记录', '已登录用户，数据库中有企业数据', '1. 进入企业查询页面\n2. 输入关键词搜索\n3. 点击查询', '显示匹配的企业记录列表', '', ''],
    ['TC-COMP-002', '企业记录', '已登录用户，数据库中有企业数据', '1. 进入企业查询页面\n2. 输入统一社会信用代码\n3. 点击查询', '显示匹配的企业记录', '', ''],
    ['TC-COMP-003', '企业记录', '已登录用户，数据库中有企业数据', '1. 进入企业查询页面\n2. 设置成立日期范围\n3. 点击查询', '显示指定日期范围内的企业记录', '', ''],
    ['TC-COMP-004', '企业记录', '已登录用户', '1. 输入无效的统一社会信用代码格式\n2. 点击查询', '返回400错误，提示格式不合法', '', ''],
    ['TC-COMP-005', '企业记录', '已登录用户', '1. 点击企业详情\n2. 查看完整信息', '显示企业完整信息（名称、法人、地址、经营范围等）', '', ''],
    
    # Crawl Log Module
    ['TC-LOG-001', '抓取日志', '已登录用户，有执行过的任务', '1. 进入日志页面\n2. 查看日志列表', '显示抓取日志列表，包含时间、级别、任务ID、消息', '', ''],
    ['TC-LOG-002', '抓取日志', '已登录用户，有执行过的任务', '1. 进入日志页面\n2. 按任务ID筛选\n3. 按日志级别筛选', '显示符合条件的日志', '', ''],
    
    # Export Module
    ['TC-EXP-001', '数据导出', '已登录用户，数据库中有企业数据', '1. 进入导出页面\n2. 选择导出格式：Excel\n3. 设置筛选条件\n4. 点击导出', '创建导出任务，返回任务ID和下载链接', '', ''],
    ['TC-EXP-002', '数据导出', '已登录用户，数据库中有企业数据', '1. 进入导出页面\n2. 选择导出格式：PDF\n3. 设置筛选条件\n4. 点击导出', '创建导出任务，返回任务ID和下载链接', '', ''],
    ['TC-EXP-003', '数据导出', '已创建导出任务', '1. 等待导出任务完成\n2. 点击下载链接', '成功下载导出文件', '', ''],
    ['TC-EXP-004', '数据导出', '已创建导出任务', '1. 导出任务未完成时\n2. 尝试下载', '返回409冲突错误，提示任务尚未完成', '', ''],
    
    # Validation Module
    ['TC-VAL-001', '数据验证', '已登录用户', '1. 进入验证页面\n2. 输入企业名称：测试企业\n3. 调用验证接口', '返回验证结果，企业名称格式正确', '', ''],
    ['TC-VAL-002', '数据验证', '已登录用户', '1. 进入验证页面\n2. 输入空的企业名称\n3. 调用验证接口', '返回验证失败，提示企业名称不能为空', '', ''],
    ['TC-VAL-003', '数据验证', '已登录用户', '1. 进入验证页面\n2. 输入无效的统一社会信用代码\n3. 调用验证接口', '返回验证失败，提示格式不合法', '', ''],
    ['TC-VAL-004', '数据验证', '已登录用户', '1. 进入验证页面\n2. 输入无效的日期格式\n3. 调用验证接口', '返回验证失败，提示日期格式不合法', '', ''],
    ['TC-VAL-005', '数据验证', '已登录用户', '1. 进入验证页面\n2. 输入站点配置信息\n3. 调用验证接口', '返回站点配置验证结果', '', ''],
    ['TC-VAL-006', '数据验证', '已登录用户', '1. 进入验证页面\n2. 输入代理地址信息\n3. 调用验证接口', '返回代理格式验证结果', '', ''],
    
    # Audit Module
    ['TC-AUDIT-001', '审计日志', '已登录用户', '1. 进入审计日志页面\n2. 查看审计事件列表', '显示审计事件列表（事件类型、操作者、详情、时间）', '', ''],
    ['TC-AUDIT-002', '审计日志', '已登录用户', '1. 进入审计日志页面\n2. 按事件类型筛选', '显示指定类型的审计事件', '', ''],
    
    # Health Check Module
    ['TC-HEALTH-001', '健康检查', '系统已启动', '1. 访问 /health 接口', '返回健康状态：ok，包含应用名称和模式信息', '', ''],
    ['TC-HEALTH-002', '健康检查', '系统已启动', '1. 访问 /api/health 接口', '返回健康状态：ok，包含应用名称和模式信息', '', ''],
    
    # Configuration Module
    ['TC-CONFIG-001', '系统配置', '已登录用户', '1. 访问 /api/config 接口', '返回系统配置信息（应用名称、模式、当前用户等）', '', ''],
    
    # Seed Data Module
    ['TC-SEED-001', '种子数据', '已登录的super_admin角色用户', '1. 访问 /api/seed 接口', '重新初始化示例数据，返回成功消息', '', ''],
    ['TC-SEED-002', '种子数据', '已登录的normal_user角色用户', '1. 访问 /api/seed 接口', '返回403权限不足错误', '', ''],
]

# Write test cases
for row_idx, case in enumerate(test_cases, 3):
    for col_idx, value in enumerate(case, 1):
        cell = ws.cell(row=row_idx, column=col_idx, value=value)
        cell.alignment = left_alignment if col_idx > 2 else center_alignment
        cell.border = thin_border
        if col_idx == 1:  # Test case ID
            cell.font = Font(name='Arial', size=10)

# Save the workbook
output_file = '企业真实性信息抓取系统-软件测试用例说明书.xlsx'
wb.save(output_file)
print(f'测试用例文档已生成：{output_file}')
print(f'共生成 {len(test_cases)} 个测试用例')
