const { createApp, reactive, ref, computed, onMounted } = Vue;
const { ElMessage, ElMessageBox } = ElementPlus;

const TOKEN_KEY = 'crawler_token';

function defaultSiteForm() {
  return {
    id: null,
    name: '企查查示例站点',
    domain: 'sample.local',
    list_url_template: 'https://sample.local/search?keyword={encoded_company_name}',
    detail_url_template: 'https://sample.local/company/{encoded_company_name}',
    request_interval: 1.5,
    headers_json_text: JSON.stringify({ Referer: 'https://sample.local/' }, null, 2),
    field_mapping_json_text: JSON.stringify(
      {
        company_name: "//table[@id='company-info']//tr[td[1]='企业名称']/td[2]/text()",
        unified_social_credit_code:
          "//table[@id='company-info']//tr[td[1]='统一社会信用代码']/td[2]/text()",
        legal_representative: "//table[@id='company-info']//tr[td[1]='法定代表人']/td[2]/text()",
        registered_capital: "//table[@id='company-info']//tr[td[1]='注册资本']/td[2]/text()",
        establishment_date: "//table[@id='company-info']//tr[td[1]='成立日期']/td[2]/text()",
        registered_address: "//table[@id='company-info']//tr[td[1]='注册地址']/td[2]/text()",
        business_scope: "//table[@id='company-info']//tr[td[1]='经营范围']/td[2]/text()",
      },
      null,
      2,
    ),
    list_xpath: "//ul[@id='results']/li",
    detail_xpath: "//table[@id='company-info']",
    captcha_mode: 'ocr',
    active: true,
  };
}

function defaultProxyForm() {
  return {
    id: null,
    host: '192.168.1.10',
    port: 8080,
    username: '',
    password: '',
    protocol: 'http',
    active: true,
  };
}

function defaultTaskForm() {
  return {
    site_id: null,
    company_name: '',
    company_names_text: '',
    priority: 5,
  };
}

function defaultCompanySearch() {
  return {
    keyword: '',
    credit_code: '',
    start_date: '',
    end_date: '',
    page: 1,
    page_size: 10,
  };
}

function defaultLogSearch() {
  return {
    task_uid: '',
    level: '',
    page: 1,
    page_size: 20,
  };
}

function defaultValidationCompany() {
  return {
    company_name: '北京星海智联科技有限公司',
    unified_social_credit_code: '',
    establishment_date: '',
  };
}

function defaultValidationSite() {
  return {
    name: '示例站点',
    domain: 'sample.local',
    list_url_template: 'https://sample.local/search?keyword={encoded_company_name}',
    request_interval: 1.5,
    list_xpath: "//ul[@id='results']/li",
  };
}

function defaultValidationProxy() {
  return {
    proxy: '192.168.1.10:8080',
  };
}

function safeJsonParse(text, fallback) {
  if (!text || !text.trim()) {
    return fallback;
  }
  return JSON.parse(text);
}

function prettyJson(value) {
  try {
    return JSON.stringify(value ?? {}, null, 2);
  } catch (error) {
    return String(value ?? '');
  }
}

function splitCompanyNames(text) {
  if (!text) {
    return [];
  }
  return text
    .split(/\r?\n|,|，|;|；|\t/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function buildQuery(params) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value === null || value === undefined || value === '') {
      return;
    }
    if (Array.isArray(value)) {
      value.forEach((item) => query.append(key, item));
      return;
    }
    query.append(key, value);
  });
  return query.toString();
}

function formatDateTime(value) {
  if (!value) {
    return '-';
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return String(value);
  }
  return date.toLocaleString('zh-CN', {
    hour12: false,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

function formatCapital(value) {
  if (value === null || value === undefined || value === '') {
    return '-';
  }
  const number = Number(value);
  if (Number.isNaN(number)) {
    return String(value);
  }
  return `${number.toFixed(2)} 万元`;
}

function statusType(status) {
  const map = {
    queued: 'info',
    running: 'warning',
    completed: 'success',
    partial_failed: 'warning',
    failed: 'danger',
  };
  return map[status] || 'info';
}

function statusLabel(status) {
  const map = {
    queued: '排队中',
    running: '执行中',
    completed: '已完成',
    partial_failed: '部分失败',
    failed: '失败',
  };
  return map[status] || status || '-';
}

function requestErrorMessage(error) {
  if (error instanceof Error) {
    return error.message || '请求失败';
  }
  if (typeof error === 'string') {
    return error;
  }
  return '请求失败';
}

function downloadBlob(blob, fileName) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = fileName;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

createApp({
  template: `
    <div class="app-shell">
      <div v-if="!isAuthed" class="login-container">
        <div class="login-card">
          <div class="login-hero">
            <div class="brand-title">企业真实性信息抓取管理系统</div>
            <p>基于需求文档重建的抓取、校验、去重、导出与监控平台</p>
          </div>
          <el-form label-position="top" :model="loginForm" @submit.prevent>
            <el-form-item label="用户名">
              <el-input v-model="loginForm.username" placeholder="super_admin" autocomplete="username" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input
                v-model="loginForm.password"
                type="password"
                placeholder="Super123!@"
                autocomplete="current-password"
                show-password
              />
            </el-form-item>
            <el-button type="primary" size="large" :loading="loading.login" style="width: 100%;" @click="handleLogin">
              登录系统
            </el-button>
          </el-form>
          <el-alert
            style="margin-top: 18px;"
            type="info"
            :closable="false"
            title="超级管理员：super_admin / Super123!@"
            description="配置管理员：config_admin / Config123!@，运维人员：ops_user / Ops123!@，业务用户：business_user / Business123!@，审计员：auditor / Audit123!@"
          />
        </div>
      </div>

      <div v-else class="page-wrapper">
        <div class="panel hero" style="padding: 20px 24px; margin-bottom: 16px; position: relative; z-index: 1;">
          <div style="display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;">
            <div>
              <div class="brand-title">企业真实性信息抓取管理系统</div>
              <div class="brand-subtitle">
                {{ config?.app_name || '抓取管理平台' }} · 当前用户：{{ currentUserLabel }} · 角色：{{ currentRoleLabel }}
              </div>
            </div>
            <div class="toolbar">
              <span class="kbd">{{ config?.sample_mode ? '示例模式已开启' : '外网模式' }}</span>
              <span class="kbd">队列 {{ dashboard.queue_size || 0 }}</span>
              <span class="kbd">成功率 {{ dashboard.success_rate ?? 0 }}%</span>
              <el-button plain @click="refreshAll">刷新全部</el-button>
              <el-button type="danger" plain @click="handleLogout">退出登录</el-button>
            </div>
          </div>
        </div>

        <div class="panel" style="padding: 16px;">
          <el-tabs v-model="activeTab" @tab-change="handleTabChange">
            <el-tab-pane label="总览" name="dashboard">
              <div class="dashboard-grid" style="grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); margin-bottom: 16px;">
                <div class="metric-card">
                  <div class="label">企业总数</div>
                  <div class="value">{{ dashboard.total_companies }}</div>
                  <div class="hint">已入库并完成去重的数据</div>
                </div>
                <div class="metric-card">
                  <div class="label">抓取任务</div>
                  <div class="value">{{ dashboard.total_tasks }}</div>
                  <div class="hint">包括排队、执行、完成与失败</div>
                </div>
                <div class="metric-card">
                  <div class="label">运行中任务</div>
                  <div class="value">{{ dashboard.running_tasks }}</div>
                  <div class="hint">后台 worker 正在处理</div>
                </div>
                <div class="metric-card">
                  <div class="label">活跃代理</div>
                  <div class="value">{{ dashboard.active_proxies }}</div>
                  <div class="hint">可用代理池数量</div>
                </div>
              </div>

              <div class="dashboard-grid" style="grid-template-columns: 2fr 1fr; align-items: start;">
                <div class="table-card">
                  <div class="section-title">
                    <div>
                      <h3>实时监控</h3>
                      <p>WebSocket 每 3 秒刷新一次</p>
                    </div>
                    <div class="toolbar">
                      <el-tag type="success">成功率 {{ dashboard.success_rate ?? 0 }}%</el-tag>
                      <el-tag type="warning">队列 {{ dashboard.queue_size || 0 }}</el-tag>
                      <el-tag type="danger">失败任务 {{ dashboard.failed_tasks || 0 }}</el-tag>
                    </div>
                  </div>
                  <el-progress
                    :percentage="Math.min(100, Math.max(0, dashboard.success_rate || 0))"
                    :stroke-width="14"
                    status="success"
                  />
                  <div style="margin-top: 16px;">
                    <el-descriptions :column="2" border>
                      <el-descriptions-item label="当前应用">{{ config?.app_name }}</el-descriptions-item>
                      <el-descriptions-item label="示例模式">{{ config?.sample_mode ? '是' : '否' }}</el-descriptions-item>
                      <el-descriptions-item label="允许外网">{{ config?.allow_external_network ? '是' : '否' }}</el-descriptions-item>
                      <el-descriptions-item label="最大导出行数">{{ config?.max_export_rows }}</el-descriptions-item>
                    </el-descriptions>
                  </div>
                </div>

                <div class="table-card">
                  <div class="section-title">
                    <div>
                      <h3>最近日志</h3>
                      <p>抓取、校验和导出事件</p>
                    </div>
                  </div>
                  <el-scrollbar height="360px">
                    <el-timeline>
                      <el-timeline-item
                        v-for="item in dashboard.recent_logs"
                        :key="item.id"
                        :timestamp="formatDateTime(item.started_at)"
                        :type="timelineType(item.level)"
                      >
                        <div style="font-weight: 600; margin-bottom: 4px;">{{ item.level }} · {{ item.task_uid }}</div>
                        <div style="color: var(--muted); font-size: 13px; line-height: 1.6;">{{ item.message }}</div>
                      </el-timeline-item>
                    </el-timeline>
                  </el-scrollbar>
                </div>
              </div>
            </el-tab-pane>

            <el-tab-pane label="站点配置" name="sites">
              <div class="table-card">
                <div class="section-title">
                  <div>
                    <h3>站点配置管理</h3>
                    <p>维护目标站点、XPath、字段映射和抓取频率</p>
                  </div>
                  <div class="toolbar">
                    <el-button type="primary" @click="openCreateSiteDialog">新增站点</el-button>
                    <el-button plain @click="loadSites">刷新</el-button>
                  </div>
                </div>
                <el-table :data="sites" v-loading="loading.sites" border style="width: 100%;" empty-text="暂无站点配置">
                  <el-table-column prop="name" label="站点名称" min-width="160" />
                  <el-table-column prop="domain" label="域名" min-width="160" />
                  <el-table-column prop="request_interval" label="间隔(s)" width="110" />
                  <el-table-column label="状态" width="100">
                    <template #default="scope">
                      <el-tag :type="scope.row.active ? 'success' : 'info'">{{ scope.row.active ? '启用' : '停用' }}</el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column label="更新时间" min-width="180">
                    <template #default="scope">{{ formatDateTime(scope.row.updated_at) }}</template>
                  </el-table-column>
                  <el-table-column label="操作" width="220" fixed="right">
                    <template #default="scope">
                      <div class="toolbar">
                        <el-button size="small" @click="openEditSiteDialog(scope.row)">编辑</el-button>
                        <el-button size="small" type="danger" plain @click="deleteSite(scope.row)">删除</el-button>
                      </div>
                    </template>
                  </el-table-column>
                </el-table>
              </div>
            </el-tab-pane>

            <el-tab-pane label="代理池" name="proxies">
              <div class="table-card">
                <div class="section-title">
                  <div>
                    <h3>代理轮换池</h3>
                    <p>支持 IP:端口、协议、失败计数和可用状态</p>
                  </div>
                  <div class="toolbar">
                    <el-button type="primary" @click="openCreateProxyDialog">新增代理</el-button>
                    <el-button plain @click="loadProxies">刷新</el-button>
                  </div>
                </div>
                <el-table :data="proxies" v-loading="loading.proxies" border style="width: 100%;" empty-text="暂无代理">
                  <el-table-column prop="host" label="IP 地址" min-width="150" />
                  <el-table-column prop="port" label="端口" width="100" />
                  <el-table-column prop="protocol" label="协议" width="100" />
                  <el-table-column label="状态" width="100">
                    <template #default="scope">
                      <el-tag :type="scope.row.active ? 'success' : 'danger'">{{ scope.row.active ? '可用' : '失效' }}</el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column prop="failure_count" label="失败次数" width="100" />
                  <el-table-column label="最后检查" min-width="180">
                    <template #default="scope">{{ formatDateTime(scope.row.last_checked_at) }}</template>
                  </el-table-column>
                  <el-table-column label="操作" width="220" fixed="right">
                    <template #default="scope">
                      <div class="toolbar">
                        <el-button size="small" @click="openEditProxyDialog(scope.row)">编辑</el-button>
                        <el-button size="small" type="danger" plain @click="deleteProxy(scope.row)">删除</el-button>
                      </div>
                    </template>
                  </el-table-column>
                </el-table>
              </div>
            </el-tab-pane>

            <el-tab-pane label="抓取任务" name="tasks">
              <div class="dashboard-grid" style="grid-template-columns: 1fr 1fr; align-items: start;">
                <div class="table-card">
                  <div class="section-title">
                    <div>
                      <h3>提交抓取任务</h3>
                      <p>支持单企业、批量文本和文件上传</p>
                    </div>
                    <div class="toolbar">
                      <el-button type="primary" :loading="loading.submitTask" @click="submitTask">提交任务</el-button>
                      <el-button plain @click="resetTaskForm">重置</el-button>
                    </div>
                  </div>
                  <el-form label-position="top" :model="taskForm">
                    <el-row :gutter="16">
                      <el-col :xs="24" :sm="24" :md="12">
                        <el-form-item label="目标站点">
                          <el-select v-model="taskForm.site_id" placeholder="选择站点" style="width: 100%;">
                            <el-option v-for="site in sites" :key="site.id" :label="site.name" :value="site.id" />
                          </el-select>
                        </el-form-item>
                      </el-col>
                      <el-col :xs="24" :sm="24" :md="12">
                        <el-form-item label="优先级">
                          <el-input-number v-model="taskForm.priority" :min="1" :max="10" style="width: 100%;" />
                        </el-form-item>
                      </el-col>
                    </el-row>
                    <el-form-item label="企业名称">
                      <el-input v-model="taskForm.company_name" placeholder="北京星海智联科技有限公司" />
                    </el-form-item>
                    <el-form-item label="批量企业名称">
                      <el-input
                        v-model="taskForm.company_names_text"
                        type="textarea"
                        :rows="6"
                        placeholder="每行一个企业名称，或用逗号/顿号分隔"
                      />
                    </el-form-item>
                    <el-form-item label="批量文件">
                      <div style="display: flex; gap: 10px; align-items: center; flex-wrap: wrap;">
                        <input ref="taskFileInput" type="file" accept=".xlsx,.csv,.txt" @change="onTaskFileChange" />
                        <span style="color: var(--muted);">{{ taskFileName || '未选择文件' }}</span>
                        <el-button v-if="taskFileName" text @click="clearTaskFile">清除文件</el-button>
                      </div>
                    </el-form-item>
                  </el-form>
                  <el-alert
                    title="说明"
                    type="info"
                    :closable="false"
                    description="如果选择了文件，将优先调用文件上传接口；否则按文本企业名单提交。"
                  />
                </div>

                <div class="table-card">
                  <div class="section-title">
                    <div>
                      <h3>任务队列</h3>
                      <p>查看任务状态、重试次数和处理进度</p>
                    </div>
                    <div class="toolbar">
                      <el-button plain @click="loadTasks">刷新</el-button>
                    </div>
                  </div>
                  <el-table :data="tasks.items" v-loading="loading.tasks" border style="width: 100%;" empty-text="暂无任务">
                    <el-table-column prop="task_uid" label="任务ID" min-width="180" />
                    <el-table-column prop="company_name" label="企业" min-width="160" />
                    <el-table-column label="状态" width="120">
                      <template #default="scope">
                        <el-tag :type="statusType(scope.row.status)">{{ statusLabel(scope.row.status) }}</el-tag>
                      </template>
                    </el-table-column>
                    <el-table-column label="进度" width="140">
                      <template #default="scope">
                        <span>{{ scope.row.completed_items }}/{{ scope.row.total_items }}</span>
                      </template>
                    </el-table-column>
                    <el-table-column prop="retry_count" label="重试" width="90" />
                    <el-table-column label="创建时间" min-width="180">
                      <template #default="scope">{{ formatDateTime(scope.row.created_at) }}</template>
                    </el-table-column>
                    <el-table-column label="操作" width="120" fixed="right">
                      <template #default="scope">
                        <el-button v-if="scope.row.status === 'failed' || scope.row.status === 'partial_failed'" size="small" type="warning" @click="retryTask(scope.row)">重试</el-button>
                      </template>
                    </el-table-column>
                  </el-table>
                  <div style="margin-top: 16px; display: flex; justify-content: flex-end;">
                    <el-pagination
                      layout="total, prev, pager, next, jumper"
                      :total="tasks.total"
                      :page-size="tasks.page_size"
                      :current-page="tasks.page"
                      @current-change="handleTaskPageChange"
                    />
                  </div>
                </div>
              </div>
            </el-tab-pane>

            <el-tab-pane label="企业查询" name="companies">
              <div class="table-card" style="margin-bottom: 16px;">
                <div class="section-title">
                  <div>
                    <h3>数据查询与导出</h3>
                    <p>支持按企业名、信用代码和抓取时间过滤</p>
                  </div>
                  <div class="toolbar">
                    <el-button type="success" :loading="loading.export" @click="exportCompanies('xlsx')">导出 Excel</el-button>
                    <el-button type="warning" :loading="loading.export" @click="exportCompanies('pdf')">导出 PDF</el-button>
                  </div>
                </div>
                <el-form label-position="top" :model="companySearch">
                  <el-row :gutter="16">
                    <el-col :xs="24" :sm="12" :md="6">
                      <el-form-item label="企业名称">
                        <el-input v-model="companySearch.keyword" clearable placeholder="关键词" />
                      </el-form-item>
                    </el-col>
                    <el-col :xs="24" :sm="12" :md="6">
                      <el-form-item label="信用代码">
                        <el-input v-model="companySearch.credit_code" clearable placeholder="统一社会信用代码" />
                      </el-form-item>
                    </el-col>
                    <el-col :xs="24" :sm="12" :md="6">
                      <el-form-item label="开始日期">
                        <el-date-picker v-model="companySearch.start_date" type="date" value-format="YYYY-MM-DD" style="width: 100%;" />
                      </el-form-item>
                    </el-col>
                    <el-col :xs="24" :sm="12" :md="6">
                      <el-form-item label="结束日期">
                        <el-date-picker v-model="companySearch.end_date" type="date" value-format="YYYY-MM-DD" style="width: 100%;" />
                      </el-form-item>
                    </el-col>
                  </el-row>
                  <div class="toolbar" style="margin-top: -8px; margin-bottom: 16px;">
                    <el-button type="primary" @click="searchCompanies">搜索</el-button>
                    <el-button plain @click="resetCompanySearch">重置</el-button>
                    <el-button plain @click="loadCompanies">刷新</el-button>
                    <span style="color: var(--muted);">已选择 {{ selectedCompanies.length }} 条</span>
                  </div>
                </el-form>

                <el-table
                  :data="companies.items"
                  v-loading="loading.companies"
                  border
                  row-key="id"
                  style="width: 100%;"
                  empty-text="暂无企业数据"
                  @selection-change="handleCompanySelectionChange"
                  @row-dblclick="openCompanyDetail"
                >
                  <el-table-column type="selection" width="55" />
                  <el-table-column prop="company_name" label="企业名称" min-width="200" />
                  <el-table-column prop="unified_social_credit_code" label="信用代码" min-width="180" />
                  <el-table-column prop="legal_representative" label="法定代表人" min-width="120" />
                  <el-table-column prop="registered_capital" label="注册资本" width="120">
                    <template #default="scope">{{ formatCapital(scope.row.registered_capital) }}</template>
                  </el-table-column>
                  <el-table-column prop="establishment_date" label="成立日期" width="120" />
                  <el-table-column prop="registered_address" label="注册地址" min-width="220" />
                  <el-table-column prop="source_site" label="来源" width="130" />
                  <el-table-column label="操作" width="120" fixed="right">
                    <template #default="scope">
                      <el-button size="small" @click="openCompanyDetail(scope.row)">详情</el-button>
                    </template>
                  </el-table-column>
                </el-table>

                <div style="margin-top: 16px; display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; align-items: center;">
                  <div style="color: var(--muted);">共 {{ companies.total }} 条记录</div>
                  <el-pagination
                    layout="total, prev, pager, next, jumper"
                    :total="companies.total"
                    :page-size="companies.page_size"
                    :current-page="companies.page"
                    @current-change="handleCompanyPageChange"
                  />
                </div>
              </div>
            </el-tab-pane>

            <el-tab-pane label="日志监控" name="logs">
              <div class="table-card" style="margin-bottom: 16px;">
                <div class="section-title">
                  <div>
                    <h3>抓取日志</h3>
                    <p>记录每次请求、解析、导出和告警</p>
                  </div>
                  <div class="toolbar">
                    <el-button plain @click="loadLogs">刷新</el-button>
                  </div>
                </div>
                <el-form label-position="top" :model="logSearch">
                  <el-row :gutter="16">
                    <el-col :xs="24" :sm="12" :md="6">
                      <el-form-item label="任务ID">
                        <el-input v-model="logSearch.task_uid" clearable placeholder="task_xxx" />
                      </el-form-item>
                    </el-col>
                    <el-col :xs="24" :sm="12" :md="4">
                      <el-form-item label="级别">
                        <el-select v-model="logSearch.level" clearable placeholder="全部" style="width: 100%;">
                          <el-option label="INFO" value="INFO" />
                          <el-option label="WARN" value="WARN" />
                          <el-option label="ERROR" value="ERROR" />
                        </el-select>
                      </el-form-item>
                    </el-col>
                  </el-row>
                  <div class="toolbar" style="margin-top: -8px; margin-bottom: 16px;">
                    <el-button type="primary" @click="searchLogs">搜索</el-button>
                    <el-button plain @click="resetLogsSearch">重置</el-button>
                  </div>
                </el-form>
                <el-table :data="logs.items" v-loading="loading.logs" border style="width: 100%;" empty-text="暂无日志">
                  <el-table-column prop="started_at" label="时间" min-width="180">
                    <template #default="scope">{{ formatDateTime(scope.row.started_at) }}</template>
                  </el-table-column>
                  <el-table-column prop="level" label="级别" width="100" />
                  <el-table-column prop="task_uid" label="任务ID" min-width="180" />
                  <el-table-column prop="message" label="消息" min-width="240" />
                  <el-table-column prop="status_code" label="状态码" width="100" />
                  <el-table-column prop="duration_ms" label="耗时(ms)" width="100" />
                </el-table>
                <div style="margin-top: 16px; display: flex; justify-content: flex-end;">
                  <el-pagination
                    layout="total, prev, pager, next, jumper"
                    :total="logs.total"
                    :page-size="logs.page_size"
                    :current-page="logs.page"
                    @current-change="handleLogPageChange"
                  />
                </div>
              </div>
            </el-tab-pane>

            <el-tab-pane label="导出记录" name="exports">
              <div class="table-card">
                <div class="section-title">
                  <div>
                    <h3>导出任务</h3>
                    <p>支持 Excel 与 PDF</p>
                  </div>
                  <div class="toolbar">
                    <el-button plain @click="loadExports">刷新</el-button>
                  </div>
                </div>
                <el-table :data="exports.items" v-loading="loading.exports" border style="width: 100%;" empty-text="暂无导出任务">
                  <el-table-column prop="file_name" label="文件名" min-width="240" />
                  <el-table-column prop="export_type" label="格式" width="100" />
                  <el-table-column label="状态" width="120">
                    <template #default="scope">
                      <el-tag :type="scope.row.status === 'finished' ? 'success' : scope.row.status === 'failed' ? 'danger' : 'warning'">
                        {{ scope.row.status }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column prop="requested_by" label="发起人" width="140" />
                  <el-table-column label="创建时间" min-width="180">
                    <template #default="scope">{{ formatDateTime(scope.row.created_at) }}</template>
                  </el-table-column>
                  <el-table-column label="操作" width="120" fixed="right">
                    <template #default="scope">
                      <el-button size="small" type="primary" @click="downloadExport(scope.row)" :disabled="scope.row.status !== 'finished'">下载</el-button>
                    </template>
                  </el-table-column>
                </el-table>
                <div style="margin-top: 16px; display: flex; justify-content: flex-end;">
                  <el-pagination
                    layout="total, prev, pager, next, jumper"
                    :total="exports.total"
                    :page-size="exports.page_size"
                    :current-page="exports.page"
                    @current-change="handleExportPageChange"
                  />
                </div>
              </div>
            </el-tab-pane>

            <el-tab-pane label="输入校验" name="validation">
              <div class="dashboard-grid" style="grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));">
                <div class="table-card">
                  <div class="section-title">
                    <div>
                      <h3>企业信息校验</h3>
                      <p>对企业名称、信用代码和日期进行预校验</p>
                    </div>
                    <el-button type="primary" @click="validateCompanyPayload">校验</el-button>
                  </div>
                  <el-form label-position="top" :model="validationCompanyForm">
                    <el-form-item label="企业名称">
                      <el-input v-model="validationCompanyForm.company_name" />
                    </el-form-item>
                    <el-form-item label="统一社会信用代码">
                      <el-input v-model="validationCompanyForm.unified_social_credit_code" placeholder="可留空" />
                    </el-form-item>
                    <el-form-item label="成立日期">
                      <el-date-picker v-model="validationCompanyForm.establishment_date" type="date" value-format="YYYY-MM-DD" style="width: 100%;" />
                    </el-form-item>
                  </el-form>
                  <div class="codeblock">{{ prettyJson(validationResult.company) }}</div>
                </div>

                <div class="table-card">
                  <div class="section-title">
                    <div>
                      <h3>站点配置校验</h3>
                      <p>对 URL、XPath 和请求间隔做合法性检查</p>
                    </div>
                    <el-button type="primary" @click="validateSitePayload">校验</el-button>
                  </div>
                  <el-form label-position="top" :model="validationSiteForm">
                    <el-form-item label="站点名称">
                      <el-input v-model="validationSiteForm.name" />
                    </el-form-item>
                    <el-form-item label="域名">
                      <el-input v-model="validationSiteForm.domain" />
                    </el-form-item>
                    <el-form-item label="列表页 URL">
                      <el-input v-model="validationSiteForm.list_url_template" />
                    </el-form-item>
                    <el-form-item label="请求间隔">
                      <el-input-number v-model="validationSiteForm.request_interval" :min="0.5" :max="60" :step="0.1" style="width: 100%;" />
                    </el-form-item>
                    <el-form-item label="列表页 XPath">
                      <el-input v-model="validationSiteForm.list_xpath" />
                    </el-form-item>
                  </el-form>
                  <div class="codeblock">{{ prettyJson(validationResult.site) }}</div>
                </div>

                <div class="table-card">
                  <div class="section-title">
                    <div>
                      <h3>代理校验</h3>
                      <p>格式要求：IPv4:PORT</p>
                    </div>
                    <el-button type="primary" @click="validateProxyPayload">校验</el-button>
                  </div>
                  <el-form label-position="top" :model="validationProxyForm">
                    <el-form-item label="代理字符串">
                      <el-input v-model="validationProxyForm.proxy" placeholder="192.168.1.10:8080" />
                    </el-form-item>
                  </el-form>
                  <div class="codeblock">{{ prettyJson(validationResult.proxy) }}</div>
                </div>
              </div>
            </el-tab-pane>
          </el-tabs>
        </div>
      </div>

      <el-dialog v-model="siteDialogVisible" :title="siteForm.id ? '编辑站点配置' : '新增站点配置'" width="820px" destroy-on-close>
        <el-form label-position="top" :model="siteForm">
          <el-row :gutter="16">
            <el-col :xs="24" :sm="12">
              <el-form-item label="站点名称">
                <el-input v-model="siteForm.name" />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="12">
              <el-form-item label="域名">
                <el-input v-model="siteForm.domain" />
              </el-form-item>
            </el-col>
          </el-row>
          <el-row :gutter="16">
            <el-col :xs="24" :sm="12">
              <el-form-item label="列表页 URL">
                <el-input v-model="siteForm.list_url_template" />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="12">
              <el-form-item label="详情页 URL">
                <el-input v-model="siteForm.detail_url_template" />
              </el-form-item>
            </el-col>
          </el-row>
          <el-row :gutter="16">
            <el-col :xs="24" :sm="8">
              <el-form-item label="请求间隔">
                <el-input-number v-model="siteForm.request_interval" :min="0.5" :max="60" :step="0.1" style="width: 100%;" />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="8">
              <el-form-item label="验证码模式">
                <el-select v-model="siteForm.captcha_mode" style="width: 100%;">
                  <el-option label="OCR" value="ocr" />
                  <el-option label="人工打码" value="human" />
                  <el-option label="第三方平台" value="third_party" />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="8">
              <el-form-item label="启用状态">
                <el-switch v-model="siteForm.active" />
              </el-form-item>
            </el-col>
          </el-row>
          <el-row :gutter="16">
            <el-col :xs="24" :sm="12">
              <el-form-item label="列表页 XPath">
                <el-input v-model="siteForm.list_xpath" />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="12">
              <el-form-item label="详情页 XPath">
                <el-input v-model="siteForm.detail_xpath" />
              </el-form-item>
            </el-col>
          </el-row>
          <el-form-item label="请求头 JSON">
            <el-input v-model="siteForm.headers_json_text" type="textarea" :rows="5" />
          </el-form-item>
          <el-form-item label="字段映射 JSON">
            <el-input v-model="siteForm.field_mapping_json_text" type="textarea" :rows="10" />
          </el-form-item>
        </el-form>
        <template #footer>
          <div class="toolbar" style="justify-content: flex-end;">
            <el-button @click="siteDialogVisible = false">取消</el-button>
            <el-button type="primary" :loading="loading.siteSave" @click="saveSite">保存</el-button>
          </div>
        </template>
      </el-dialog>

      <el-dialog v-model="proxyDialogVisible" :title="proxyForm.id ? '编辑代理' : '新增代理'" width="560px" destroy-on-close>
        <el-form label-position="top" :model="proxyForm">
          <el-row :gutter="16">
            <el-col :xs="24" :sm="16">
              <el-form-item label="IP 地址">
                <el-input v-model="proxyForm.host" />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="8">
              <el-form-item label="端口">
                <el-input-number v-model="proxyForm.port" :min="1" :max="65535" style="width: 100%;" />
              </el-form-item>
            </el-col>
          </el-row>
          <el-row :gutter="16">
            <el-col :xs="24" :sm="12">
              <el-form-item label="用户名">
                <el-input v-model="proxyForm.username" />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="12">
              <el-form-item label="密码">
                <el-input v-model="proxyForm.password" type="password" show-password />
              </el-form-item>
            </el-col>
          </el-row>
          <el-row :gutter="16">
            <el-col :xs="24" :sm="12">
              <el-form-item label="协议">
                <el-select v-model="proxyForm.protocol" style="width: 100%;">
                  <el-option label="HTTP" value="http" />
                  <el-option label="HTTPS" value="https" />
                  <el-option label="SOCKS5" value="socks5" />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="12">
              <el-form-item label="启用状态">
                <el-switch v-model="proxyForm.active" />
              </el-form-item>
            </el-col>
          </el-row>
        </el-form>
        <template #footer>
          <div class="toolbar" style="justify-content: flex-end;">
            <el-button @click="proxyDialogVisible = false">取消</el-button>
            <el-button type="primary" :loading="loading.proxySave" @click="saveProxy">保存</el-button>
          </div>
        </template>
      </el-dialog>

      <el-drawer v-model="companyDrawerVisible" title="企业详情" size="40%" destroy-on-close>
        <div v-if="selectedCompany" class="dashboard-grid" style="grid-template-columns: 1fr; gap: 12px;">
          <div class="panel-soft" style="padding: 16px;">
            <el-descriptions :column="1" border>
              <el-descriptions-item label="企业名称">{{ selectedCompany.company_name }}</el-descriptions-item>
              <el-descriptions-item label="统一社会信用代码">{{ selectedCompany.unified_social_credit_code }}</el-descriptions-item>
              <el-descriptions-item label="法定代表人">{{ selectedCompany.legal_representative }}</el-descriptions-item>
              <el-descriptions-item label="注册资本">{{ formatCapital(selectedCompany.registered_capital) }}</el-descriptions-item>
              <el-descriptions-item label="成立日期">{{ selectedCompany.establishment_date }}</el-descriptions-item>
              <el-descriptions-item label="注册地址">{{ selectedCompany.registered_address }}</el-descriptions-item>
              <el-descriptions-item label="经营范围">{{ selectedCompany.business_scope }}</el-descriptions-item>
              <el-descriptions-item label="数据来源">{{ selectedCompany.source_site }}</el-descriptions-item>
              <el-descriptions-item label="抓取时间">{{ formatDateTime(selectedCompany.updated_at) }}</el-descriptions-item>
            </el-descriptions>
          </div>
          <div class="panel-soft" style="padding: 16px;">
            <div class="section-title" style="margin-bottom: 10px;">
              <div>
                <h3>原始负载</h3>
                <p>latest_payload_json</p>
              </div>
            </div>
            <div class="codeblock">{{ prettyJson(selectedCompanyPayload) }}</div>
          </div>
        </div>
      </el-drawer>
    </div>
  `,
  setup() {
    const loginForm = reactive({ username: 'super_admin', password: 'Super123!@' });
    const config = ref(null);
    const token = ref(localStorage.getItem(TOKEN_KEY) || '');
    const user = ref(null);
    const activeTab = ref('dashboard');
    const loading = reactive({
      login: false,
      dashboard: false,
      sites: false,
      proxies: false,
      tasks: false,
      companies: false,
      logs: false,
      exports: false,
      submitTask: false,
      siteSave: false,
      proxySave: false,
      export: false,
    });

    const dashboard = reactive({
      total_companies: 0,
      total_tasks: 0,
      running_tasks: 0,
      failed_tasks: 0,
      active_proxies: 0,
      success_rate: 0,
      queue_size: 0,
      recent_logs: [],
    });

    const sites = ref([]);
    const proxies = ref([]);

    const tasks = reactive({ total: 0, page: 1, page_size: 10, items: [] });
    const companies = reactive({ total: 0, page: 1, page_size: 10, items: [] });
    const logs = reactive({ total: 0, page: 1, page_size: 20, items: [] });
    const exports = reactive({ total: 0, page: 1, page_size: 20, items: [] });

    const taskForm = reactive(defaultTaskForm());
    const taskFile = ref(null);
    const taskFileInput = ref(null);

    const siteDialogVisible = ref(false);
    const siteForm = reactive(defaultSiteForm());

    const proxyDialogVisible = ref(false);
    const proxyForm = reactive(defaultProxyForm());

    const companySearch = reactive(defaultCompanySearch());
    const logSearch = reactive(defaultLogSearch());
    const selectedCompanies = ref([]);
    const companyDrawerVisible = ref(false);
    const selectedCompany = ref(null);
    const selectedCompanyPayload = computed(() => {
      if (!selectedCompany.value) {
        return {};
      }
      try {
        return selectedCompany.value.latest_payload_json ? JSON.parse(selectedCompany.value.latest_payload_json) : selectedCompany.value;
      } catch (error) {
        return selectedCompany.value;
      }
    });

    const validationCompanyForm = reactive(defaultValidationCompany());
    const validationSiteForm = reactive(defaultValidationSite());
    const validationProxyForm = reactive(defaultValidationProxy());
    const validationResult = reactive({ company: null, site: null, proxy: null });

    let monitorSocket = null;
    let monitorRetryTimer = null;

    const isAuthed = computed(() => Boolean(token.value));
    const currentUserLabel = computed(() => user.value?.full_name || user.value?.username || '-');
    const currentRoleLabel = computed(() => user.value?.role || '-');

    function timelineType(level) {
      const map = { INFO: 'success', WARN: 'warning', ERROR: 'danger' };
      return map[level] || 'info';
    }

    function notifySuccess(message) {
      ElMessage.success(message);
    }

    function notifyError(error) {
      ElMessage.error(requestErrorMessage(error));
    }

    function clearMonitorRetry() {
      if (monitorRetryTimer) {
        clearTimeout(monitorRetryTimer);
        monitorRetryTimer = null;
      }
    }

    function disconnectMonitor() {
      clearMonitorRetry();
      if (monitorSocket) {
        try {
          monitorSocket.close();
        } catch (error) {
          void error;
        }
      }
      monitorSocket = null;
    }

    function connectMonitor() {
      disconnectMonitor();
      if (!isAuthed.value) {
        return;
      }
      const wsUrl = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws/monitor`;
      monitorSocket = new WebSocket(wsUrl);
      monitorSocket.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          if (payload?.stats) {
            Object.assign(dashboard, payload.stats);
          }
        } catch (error) {
          void error;
        }
      };
      monitorSocket.onclose = () => {
        if (isAuthed.value) {
          clearMonitorRetry();
          monitorRetryTimer = setTimeout(connectMonitor, 3000);
        }
      };
      monitorSocket.onerror = () => {
        if (monitorSocket) {
          try {
            monitorSocket.close();
          } catch (error) {
            void error;
          }
        }
      };
    }

    async function request(path, options = {}) {
      const headers = new Headers(options.headers || {});
      if (token.value) {
        headers.set('Authorization', `Bearer ${token.value}`);
      }
      const isFormData = options.body instanceof FormData;
      if (options.body && !isFormData && !headers.has('Content-Type')) {
        headers.set('Content-Type', 'application/json');
      }
      const response = await fetch(path, {
        ...options,
        headers,
      });
      if (response.status === 401) {
        await handleLogout(false);
        throw new Error('登录已过期，请重新登录');
      }
      if (response.status === 204) {
        return null;
      }
      if (!response.ok) {
        let detail = response.statusText || '请求失败';
        try {
          const data = await response.json();
          detail = data.detail || data.message || detail;
        } catch (error) {
          void error;
        }
        throw new Error(detail);
      }
      const contentType = response.headers.get('content-type') || '';
      if (contentType.includes('application/json')) {
        return response.json();
      }
      return response.text();
    }

    async function requestBlob(path, options = {}) {
      const headers = new Headers(options.headers || {});
      if (token.value) {
        headers.set('Authorization', `Bearer ${token.value}`);
      }
      const response = await fetch(path, {
        ...options,
        headers,
      });
      if (!response.ok) {
        let detail = response.statusText || '请求失败';
        try {
          const data = await response.json();
          detail = data.detail || data.message || detail;
        } catch (error) {
          void error;
        }
        throw new Error(detail);
      }
      return response.blob();
    }

    async function handleLogin() {
      loading.login = true;
      try {
        const result = await request('/api/auth/login', {
          method: 'POST',
          body: JSON.stringify(loginForm),
        });
        token.value = result.access_token;
        user.value = result.user;
        localStorage.setItem(TOKEN_KEY, token.value);
        await bootstrap();
        notifySuccess(`欢迎回来，${currentUserLabel.value}`);
      } catch (error) {
        notifyError(error);
      } finally {
        loading.login = false;
      }
    }

    async function handleLogout(silent = true) {
      token.value = '';
      user.value = null;
      localStorage.removeItem(TOKEN_KEY);
      disconnectMonitor();
      if (!silent) {
        return;
      }
      notifySuccess('已退出登录');
    }

    async function loadConfig() {
      config.value = await request('/api/config');
    }

    async function loadDashboard() {
      loading.dashboard = true;
      try {
        const data = await request('/api/dashboard');
        Object.assign(dashboard, data);
      } finally {
        loading.dashboard = false;
      }
    }

    async function loadSites() {
      loading.sites = true;
      try {
        sites.value = await request('/api/sites');
        if (!taskForm.site_id && sites.value.length > 0) {
          taskForm.site_id = sites.value[0].id;
        }
      } finally {
        loading.sites = false;
      }
    }

    async function loadProxies() {
      loading.proxies = true;
      try {
        proxies.value = await request('/api/proxies');
      } finally {
        loading.proxies = false;
      }
    }

    async function loadTasks() {
      loading.tasks = true;
      try {
        const query = buildQuery({ page: tasks.page, page_size: tasks.page_size });
        const data = await request(`/api/tasks?${query}`);
        tasks.total = data.total;
        tasks.page = data.page;
        tasks.page_size = data.page_size;
        tasks.items = data.items;
      } finally {
        loading.tasks = false;
      }
    }

    async function loadCompanies() {
      loading.companies = true;
      try {
        const query = buildQuery({
          keyword: companySearch.keyword,
          credit_code: companySearch.credit_code,
          start_date: companySearch.start_date,
          end_date: companySearch.end_date,
          page: companies.page,
          page_size: companies.page_size,
        });
        const data = await request(`/api/companies?${query}`);
        companies.total = data.total;
        companies.page = data.page;
        companies.page_size = data.page_size;
        companies.items = data.items;
      } finally {
        loading.companies = false;
      }
    }

    async function loadLogs() {
      loading.logs = true;
      try {
        const query = buildQuery({
          task_uid: logSearch.task_uid,
          level: logSearch.level,
          page: logs.page,
          page_size: logs.page_size,
        });
        const data = await request(`/api/logs?${query}`);
        logs.total = data.total;
        logs.page = data.page;
        logs.page_size = data.page_size;
        logs.items = data.items;
      } finally {
        loading.logs = false;
      }
    }

    async function loadExports() {
      loading.exports = true;
      try {
        const query = buildQuery({ page: exports.page, page_size: exports.page_size });
        const data = await request(`/api/exports?${query}`);
        exports.total = data.total;
        exports.page = data.page;
        exports.page_size = data.page_size;
        exports.items = data.items;
      } finally {
        loading.exports = false;
      }
    }

    async function bootstrap() {
      try {
        const me = await request('/api/auth/me');
        user.value = me;
      } catch (error) {
        token.value = '';
        user.value = null;
        localStorage.removeItem(TOKEN_KEY);
        disconnectMonitor();
        return;
      }
      await Promise.allSettled([
        loadConfig(),
        loadDashboard(),
        loadSites(),
        loadProxies(),
        loadTasks(),
        loadCompanies(),
        loadLogs(),
        loadExports(),
      ]);
      connectMonitor();
    }

    function openCreateSiteDialog() {
      Object.assign(siteForm, { id: null, ...defaultSiteForm() });
      siteDialogVisible.value = true;
    }

    function openEditSiteDialog(row) {
      Object.assign(siteForm, {
        id: row.id,
        name: row.name,
        domain: row.domain,
        list_url_template: row.list_url_template,
        detail_url_template: row.detail_url_template,
        request_interval: row.request_interval,
        headers_json_text: prettyJson(row.headers_json),
        field_mapping_json_text: prettyJson(row.field_mapping_json),
        list_xpath: row.list_xpath,
        detail_xpath: row.detail_xpath,
        captcha_mode: row.captcha_mode,
        active: row.active,
      });
      siteDialogVisible.value = true;
    }

    function resetSiteDialog() {
      Object.assign(siteForm, defaultSiteForm());
    }

    async function saveSite() {
      loading.siteSave = true;
      try {
        const payload = {
          name: siteForm.name,
          domain: siteForm.domain,
          list_url_template: siteForm.list_url_template,
          detail_url_template: siteForm.detail_url_template,
          request_interval: Number(siteForm.request_interval),
          headers_json: safeJsonParse(siteForm.headers_json_text, {}),
          field_mapping_json: safeJsonParse(siteForm.field_mapping_json_text, {}),
          list_xpath: siteForm.list_xpath,
          detail_xpath: siteForm.detail_xpath,
          captcha_mode: siteForm.captcha_mode,
          active: siteForm.active,
        };
        if (siteForm.id) {
          await request(`/api/sites/${siteForm.id}`, {
            method: 'PUT',
            body: JSON.stringify(payload),
          });
        } else {
          await request('/api/sites', {
            method: 'POST',
            body: JSON.stringify(payload),
          });
        }
        notifySuccess('站点配置已保存');
        siteDialogVisible.value = false;
        resetSiteDialog();
        await Promise.all([loadSites(), loadDashboard()]);
      } catch (error) {
        notifyError(error);
      } finally {
        loading.siteSave = false;
      }
    }

    async function deleteSite(row) {
      try {
        await ElMessageBox.confirm(`确认删除站点「${row.name}」吗？`, '删除站点', { type: 'warning' });
        await request(`/api/sites/${row.id}`, { method: 'DELETE' });
        notifySuccess('站点已删除');
        await Promise.all([loadSites(), loadDashboard()]);
      } catch (error) {
        if (error === 'cancel') {
          return;
        }
        if (error instanceof Error) {
          notifyError(error);
        }
      }
    }

    function openCreateProxyDialog() {
      Object.assign(proxyForm, { id: null, ...defaultProxyForm() });
      proxyDialogVisible.value = true;
    }

    function openEditProxyDialog(row) {
      Object.assign(proxyForm, {
        id: row.id,
        host: row.host,
        port: row.port,
        username: row.username || '',
        password: row.password || '',
        protocol: row.protocol,
        active: row.active,
      });
      proxyDialogVisible.value = true;
    }

    async function saveProxy() {
      loading.proxySave = true;
      try {
        const payload = {
          host: proxyForm.host,
          port: Number(proxyForm.port),
          username: proxyForm.username || null,
          password: proxyForm.password || null,
          protocol: proxyForm.protocol,
          active: proxyForm.active,
        };
        if (proxyForm.id) {
          await request(`/api/proxies/${proxyForm.id}`, {
            method: 'PUT',
            body: JSON.stringify(payload),
          });
        } else {
          await request('/api/proxies', {
            method: 'POST',
            body: JSON.stringify(payload),
          });
        }
        notifySuccess('代理已保存');
        proxyDialogVisible.value = false;
        await Promise.all([loadProxies(), loadDashboard()]);
      } catch (error) {
        notifyError(error);
      } finally {
        loading.proxySave = false;
      }
    }

    async function deleteProxy(row) {
      try {
        await ElMessageBox.confirm(`确认删除代理 ${row.host}:${row.port} 吗？`, '删除代理', { type: 'warning' });
        await request(`/api/proxies/${row.id}`, { method: 'DELETE' });
        notifySuccess('代理已删除');
        await Promise.all([loadProxies(), loadDashboard()]);
      } catch (error) {
        if (error === 'cancel') {
          return;
        }
        if (error instanceof Error) {
          notifyError(error);
        }
      }
    }

    function resetTaskForm() {
      Object.assign(taskForm, defaultTaskForm());
      taskFile.value = null;
      if (taskFileInput.value) {
        taskFileInput.value.value = '';
      }
      if (sites.value.length > 0) {
        taskForm.site_id = sites.value[0].id;
      }
    }

    function onTaskFileChange(event) {
      const file = event.target.files?.[0] || null;
      taskFile.value = file;
    }

    function clearTaskFile() {
      taskFile.value = null;
      if (taskFileInput.value) {
        taskFileInput.value.value = '';
      }
    }

    async function submitTask() {
      if (!taskForm.site_id) {
        notifyError('请先选择站点');
        return;
      }
      loading.submitTask = true;
      try {
        if (taskFile.value) {
          const formData = new FormData();
          formData.append('site_id', String(taskForm.site_id));
          formData.append('priority', String(taskForm.priority));
          formData.append('file', taskFile.value);
          await request('/api/crawl/upload', {
            method: 'POST',
            body: formData,
          });
          clearTaskFile();
        } else {
          const namesFromText = splitCompanyNames(taskForm.company_names_text);
          const companyNames = namesFromText.length > 0 ? namesFromText : taskForm.company_name ? [taskForm.company_name] : [];
          if (companyNames.length === 0) {
            notifyError('请输入企业名称、批量名单或上传文件');
            return;
          }
          const payload = {
            site_id: taskForm.site_id,
            company_name: companyNames[0],
            company_names: companyNames.length > 1 ? companyNames : null,
            priority: taskForm.priority,
          };
          await request('/api/crawl', {
            method: 'POST',
            body: JSON.stringify(payload),
          });
        }
        notifySuccess('任务已提交');
        await Promise.all([loadTasks(), loadDashboard()]);
        activeTab.value = 'tasks';
      } catch (error) {
        notifyError(error);
      } finally {
        loading.submitTask = false;
      }
    }

    async function retryTask(row) {
      try {
        await request(`/api/tasks/${row.task_uid}/retry`, { method: 'POST' });
        notifySuccess('任务已重新入队');
        await Promise.all([loadTasks(), loadDashboard()]);
      } catch (error) {
        notifyError(error);
      }
    }

    function searchCompanies() {
      companies.page = 1;
      loadCompanies();
    }

    function resetCompanySearch() {
      Object.assign(companySearch, defaultCompanySearch());
      companies.page = 1;
      loadCompanies();
    }

    function handleCompanyPageChange(page) {
      companies.page = page;
      loadCompanies();
    }

    function handleCompanySelectionChange(rows) {
      selectedCompanies.value = rows || [];
    }

    async function openCompanyDetail(row) {
      try {
        const detail = await request(`/api/company/${row.id}`);
        selectedCompany.value = detail;
        companyDrawerVisible.value = true;
      } catch (error) {
        notifyError(error);
      }
    }

    async function exportCompanies(format) {
      loading.export = true;
      try {
        const payload = {
          format,
          keyword: companySearch.keyword || null,
          credit_code: companySearch.credit_code || null,
          start_date: companySearch.start_date || null,
          end_date: companySearch.end_date || null,
          ids: selectedCompanies.value.length > 0 ? selectedCompanies.value.map((item) => item.id) : null,
        };
        const result = await request('/api/exports', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        notifySuccess(`已生成 ${result.file_name}`);
        await loadExports();
        activeTab.value = 'exports';
      } catch (error) {
        notifyError(error);
      } finally {
        loading.export = false;
      }
    }

    function searchLogs() {
      logs.page = 1;
      loadLogs();
    }

    function resetLogsSearch() {
      Object.assign(logSearch, defaultLogSearch());
      logs.page = 1;
      loadLogs();
    }

    function handleLogPageChange(page) {
      logs.page = page;
      loadLogs();
    }

    function handleTaskPageChange(page) {
      tasks.page = page;
      loadTasks();
    }

    function handleExportPageChange(page) {
      exports.page = page;
      loadExports();
    }

    async function downloadExport(row) {
      try {
        const blob = await requestBlob(`/api/exports/${row.job_uid}/download`);
        downloadBlob(blob, row.file_name || `${row.job_uid}.${row.export_type}`);
      } catch (error) {
        notifyError(error);
      }
    }

    async function validateCompanyPayload() {
      try {
        const result = await request('/api/validation/company', {
          method: 'POST',
          body: JSON.stringify(validationCompanyForm),
        });
        validationResult.company = result;
        notifySuccess(result.valid ? '企业校验通过' : '企业校验存在问题');
      } catch (error) {
        notifyError(error);
      }
    }

    async function validateSitePayload() {
      try {
        const result = await request('/api/validation/site', {
          method: 'POST',
          body: JSON.stringify(validationSiteForm),
        });
        validationResult.site = result;
        notifySuccess(result.valid ? '站点配置合法' : '站点配置存在问题');
      } catch (error) {
        notifyError(error);
      }
    }

    async function validateProxyPayload() {
      try {
        const result = await request('/api/validation/proxy', {
          method: 'POST',
          body: JSON.stringify(validationProxyForm),
        });
        validationResult.proxy = result;
        notifySuccess(result.valid ? '代理格式合法' : '代理格式不合法');
      } catch (error) {
        notifyError(error);
      }
    }

    async function refreshAll() {
      await Promise.allSettled([
        loadDashboard(),
        loadSites(),
        loadProxies(),
        loadTasks(),
        loadCompanies(),
        loadLogs(),
        loadExports(),
      ]);
    }

    async function handleTabChange(tab) {
      if (tab === 'dashboard') {
        await loadDashboard();
      }
      if (tab === 'sites') {
        await loadSites();
      }
      if (tab === 'proxies') {
        await loadProxies();
      }
      if (tab === 'tasks') {
        await loadTasks();
      }
      if (tab === 'companies') {
        await loadCompanies();
      }
      if (tab === 'logs') {
        await loadLogs();
      }
      if (tab === 'exports') {
        await loadExports();
      }
    }

    async function handleLogoutButton() {
      try {
        await ElMessageBox.confirm('确认退出当前账号吗？', '退出登录', { type: 'warning' });
        await handleLogout(true);
      } catch (error) {
        if (error === 'cancel') {
          return;
        }
      }
    }

    onMounted(async () => {
      if (isAuthed.value) {
        await bootstrap();
      }
    });

    return {
      loginForm,
      loading,
      config,
      dashboard,
      sites,
      proxies,
      tasks,
      companies,
      logs,
      exports,
      taskForm,
      taskFile,
      taskFileInput,
      siteDialogVisible,
      siteForm,
      proxyDialogVisible,
      proxyForm,
      companySearch,
      logSearch,
      selectedCompanies,
      companyDrawerVisible,
      selectedCompany,
      selectedCompanyPayload,
      validationCompanyForm,
      validationSiteForm,
      validationProxyForm,
      validationResult,
      activeTab,
      isAuthed,
      currentUserLabel,
      currentRoleLabel,
      timelineType,
      formatDateTime,
      formatCapital,
      statusType,
      statusLabel,
      prettyJson,
      handleLogin,
      handleLogout: handleLogoutButton,
      refreshAll,
      handleTabChange,
      openCreateSiteDialog,
      openEditSiteDialog,
      saveSite,
      deleteSite,
      openCreateProxyDialog,
      openEditProxyDialog,
      saveProxy,
      deleteProxy,
      submitTask,
      onTaskFileChange,
      clearTaskFile,
      resetTaskForm,
      retryTask,
      searchCompanies,
      resetCompanySearch,
      handleCompanyPageChange,
      handleCompanySelectionChange,
      openCompanyDetail,
      exportCompanies,
      searchLogs,
      resetLogsSearch,
      handleLogPageChange,
      handleTaskPageChange,
      handleExportPageChange,
      downloadExport,
      validateCompanyPayload,
      validateSitePayload,
      validateProxyPayload,
    };
  },
}).use(ElementPlus).mount('#app');
