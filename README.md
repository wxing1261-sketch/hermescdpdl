# Hermes CDP Proxy & BitBrowser Skills

这个项目包含 Hermes Agent 的 CDP 代理服务和 BitBrowser 自动化技能的完整实现。

## 项目结构

```
hermescdpdl/
├── cdp-proxy-server.js          # CDP 代理服务核心代码
├── cdp_proxy_client.py          # CDP 代理客户端
├── browser_cdp_tool.py          # 浏览器 CDP 工具
├── bitbrowser_tools.py          # BitBrowser 工具集
├── start-cdp-proxy.sh           # CDP 代理启动脚本
├── start-cdp-proxy.bat          # Windows 启动脚本
├── CDP_PROXY_STARTUP_GUIDE.md   # CDP 代理启动指南
└── bitbrowser-control/          # BitBrowser 技能目录
    └── ...
```

## CDP 代理架构

### 核心功能

CDP Proxy 是一个双向协议转换器，负责在 Hermes Agent 和 BitBrowser 之间进行通信：

1. **Hermes → BitBrowser**: 将标准的 Chrome DevTools Protocol (CDP) 命令转换为 BitBrowser 的 WebSocket API
2. **BitBrowser → Hermes**: 将 BitBrowser 的响应转换回标准 CDP 格式

### 协议转换逻辑

#### 1. 连接管理
- Hermes 通过 WebSocket 连接到 CDP Proxy (默认端口 9222)
- CDP Proxy 维护与 BitBrowser 的独立 WebSocket 连接
- 支持多会话管理和连接池

#### 2. 命令转换流程

```
Hermes Agent
    ↓ (标准 CDP 命令)
CDP Proxy Server
    ↓ (转换为 BitBrowser API)
BitBrowser WebSocket
    ↓ (执行操作)
BitBrowser Response
    ↓ (原始响应)
CDP Proxy Server
    ↓ (转换为 CDP 格式)
Hermes Agent
```

#### 3. 关键转换映射

**页面导航:**
- CDP: `Page.navigate({url})` 
- BitBrowser: `{type: "goto", url: url}`

**页面截图:**
- CDP: `Page.captureScreenshot({format, quality})`
- BitBrowser: `{type: "screenshot", format: format}`

**DOM 查询:**
- CDP: `Runtime.evaluate({expression})`
- BitBrowser: `{type: "evaluate", script: expression}`

**点击操作:**
- CDP: `Input.dispatchMouseEvent({type: "mousePressed", x, y})`
- BitBrowser: `{type: "click", x: x, y: y}`

#### 4. 会话管理

CDP Proxy 维护会话状态：
- `sessionId`: CDP 会话标识符
- `browserId`: BitBrowser 窗口/标签页标识
- 会话到浏览器的映射表

#### 5. 错误处理

- CDP 错误码映射到 BitBrowser 错误
- 超时处理和重试机制
- 连接断开自动重连

## BitBrowser 技能

### 技能列表

位于 `bitbrowser-control/` 目录，包含：

1. **浏览器控制技能**
   - 打开/关闭浏览器
   - 页面导航
   - 截图保存
   - DOM 操作

2. **自动化任务技能**
   - 表单填写
   - 按钮点击
   - 数据提取
   - 等待元素

3. **高级功能**
   - 多标签页管理
   - Cookie 管理
   - User-Agent 切换
   - 代理配置

### 使用示例

```python
from tools.bitbrowser_tools import BitBrowserTools

# 初始化
tools = BitBrowserTools(cdp_url="ws://localhost:9222")

# 导航到页面
await tools.navigate("https://example.com")

# 截图
screenshot = await tools.screenshot()

# 执行 JavaScript
result = await tools.evaluate("document.title")
```

## 启动 CDP 代理

### Linux/Mac

```bash
./start-cdp-proxy.sh
```

### Windows

```batch
start-cdp-proxy.bat
```

### 手动启动

```bash
node cdp-proxy-server.js --port 9222 --bitbrowser-ws ws://localhost:60001
```

## 配置说明

### 环境变量

```bash
# CDP Proxy 配置
CDP_PROXY_PORT=9222
BITBROWSER_WS_URL=ws://localhost:60001

# Hermes 配置
BROWSER_CDP_URL=ws://localhost:9222
```

### 配置文件

编辑 `cdp-proxy-server.js` 中的配置：

```javascript
const CONFIG = {
  port: 9222,                    // CDP Proxy 监听端口
  bitbrowserUrl: 'ws://localhost:60001',  // BitBrowser WebSocket URL
  maxRetries: 3,                 // 最大重试次数
  timeout: 30000,                // 超时时间 (毫秒)
};
```

## 技术细节

### WebSocket 消息格式

**CDP 请求格式:**
```json
{
  "id": 1,
  "method": "Page.navigate",
  "params": {
    "url": "https://example.com"
  }
}
```

**BitBrowser 请求格式:**
```json
{
  "type": "goto",
  "url": "https://example.com",
  "requestId": "req_123"
}
```

**响应格式:**
```json
{
  "id": 1,
  "result": {
    "frameId": "frame_123",
    "loaderId": "loader_456"
  }
}
```

### 性能优化

1. **连接池**: 复用 BitBrowser WebSocket 连接
2. **请求批处理**: 合并多个 CDP 命令
3. **缓存机制**: 缓存常用的 DOM 查询结果
4. **异步处理**: 非阻塞的消息转发

## 故障排查

### 常见问题

1. **连接失败**
   - 检查 BitBrowser 是否运行
   - 验证 WebSocket URL 是否正确
   - 检查防火墙设置

2. **命令超时**
   - 增加 timeout 配置
   - 检查网络连接
   - 查看日志文件

3. **协议不匹配**
   - 确认 BitBrowser 版本兼容性
   - 检查 CDP 版本支持

### 日志位置

- CDP Proxy 日志: `logs/cdp-proxy.log`
- Hermes 日志: `logs/agent.log`
- BitBrowser 日志: BitBrowser 应用日志

## 开发指南

### 添加新的 CDP 命令支持

1. 在 `cdp-proxy-server.js` 中添加命令映射
2. 实现 BitBrowser API 调用
3. 添加响应转换逻辑
4. 编写测试用例

### 扩展 BitBrowser 技能

1. 在 `bitbrowser-control/` 创建新技能目录
2. 编写 SKILL.md 文档
3. 实现 Python 工具函数
4. 注册到 Hermes Agent

## 许可证

本项目遵循与原 Hermes Agent 相同的许可证。

## 联系方式

如有问题或建议，请提交 Issue 或 Pull Request。
