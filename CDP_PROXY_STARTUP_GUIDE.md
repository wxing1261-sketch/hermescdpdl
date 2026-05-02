# Hermes CDP Proxy 启动说明

## 问题原因

桌面快捷方式 "启动Hermes CDP浏览器.lnk" 闪退的可能原因：
1. 路径配置错误
2. Node.js 未安装或不在 PATH 中
3. 缺少依赖包（http-proxy, ws）
4. 工作目录不正确

## 解决方案

### 方法 1：使用新的启动脚本（推荐）

我已经创建了一个新的启动脚本：`start-cdp-browser.bat`

**位置**：`C:\Users\admin\.hermes\start-cdp-browser.bat`

**使用方法**：
1. 双击运行 `start-cdp-browser.bat`
2. 脚本会自动：
   - 检查 Node.js 是否安装
   - 检查并安装依赖（如果需要）
   - 启动 CDP Proxy Server
   - 保持窗口打开显示日志

### 方法 2：手动启动

如果脚本仍然有问题，可以手动启动：

```batch
REM 打开命令提示符（CMD）
cd C:\Users\admin\.hermes\hermes-agent

REM 安装依赖（首次运行需要）
npm install http-proxy ws --no-save --registry=https://registry.npmmirror.com

REM 启动 CDP Proxy
node cdp-proxy-server.js
```

### 方法 3：修复现有快捷方式

如果原来的快捷方式很重要，可以这样修复：

1. 右键点击 "启动Hermes CDP浏览器.lnk"
2. 选择"属性"
3. 在"目标"字段中输入：
   ```
   C:\Windows\System32\cmd.exe /k "cd /d C:\Users\admin\.hermes\hermes-agent && node cdp-proxy-server.js"
   ```
4. 在"起始位置"字段中输入：
   ```
   C:\Users\admin\.hermes\hermes-agent
   ```
5. 点击"应用"和"确定"

## 验证是否正常运行

启动后，你应该看到类似这样的输出：

```
🚀 CDP Proxy Server 启动中...
   CDP 代理端口: 60000
   管理 API 端口: 60001
   初始目标: ws://localhost:9222

✅ CDP 代理服务器已就绪: ws://127.0.0.1:60000
   Hermes Agent 应连接此地址

✅ 管理 API 已就绪: http://127.0.0.1:60001
```

## 测试连接

打开浏览器或使用 curl 测试：

```bash
# 测试管理 API
curl http://localhost:60001/status

# 应该返回：
{
  "success": true,
  "currentCdpUrl": null,
  "currentCdpHost": "localhost",
  "currentCdpPort": 9222,
  "hasTarget": false
}
```

## 常见问题

### Q1: 提示 "Node.js not found"
**解决**：安装 Node.js from https://nodejs.org/

### Q2: 提示 "Cannot find module 'http-proxy'"
**解决**：运行 `npm install http-proxy ws`

### Q3: 端口 60000 或 60001 已被占用
**解决**：
```batch
REM 查找占用端口的进程
netstat -ano | findstr :60000
netstat -ano | findstr :60001

REM 终止进程（替换 PID 为实际进程ID）
taskkill /F /PID <PID>
```

### Q4: 窗口立即关闭
**解决**：使用 `start-cdp-browser.bat`，它会在错误时暂停显示信息

## 使用 BitBrowser

CDP Proxy 启动后：

1. 确保 BitBrowser 在 Windows 上运行
2. 在 Hermes Agent 中使用技能：
   ```python
   bitbrowser_get_windows()  # 获取窗口列表
   bitbrowser_switch_to_window(window_id="xxx")  # 切换到窗口
   browser_navigate(url="https://example.com")  # 控制浏览器
   ```

## 停止 CDP Proxy

在运行 CDP Proxy 的窗口中按 `Ctrl+C`
