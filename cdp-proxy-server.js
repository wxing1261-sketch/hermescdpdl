#!/usr/bin/env node
/**
 * CDP Proxy Server for Dynamic Browser Window Switching
 *
 * 监听固定端口，动态转发到不同的浏览器窗口 CDP 端点
 * 
 * 核心功能：
 * - 提供固定的 CDP 入口（端口 60000）
 * - 支持运行时切换目标浏览器窗口
 * - Hermes Agent 无需重启即可切换浏览器
 *
 * 使用方法：
 * 1. 启动服务：node cdp-proxy-server.js
 * 2. 切换目标：curl -X POST http://localhost:60001/switch -d '{"cdpUrl": "ws://localhost:9222/devtools/browser/xxx"}'
 * 3. Hermes 连接：ws://localhost:60000
 */

const http = require('http');
const httpProxy = require('http-proxy');
const WebSocket = require('ws');
const url = require('url');

// ==================== 配置 ====================
const PROXY_PORT = 60000;      // CDP 代理端口（Hermes 连接这个）
const API_PORT = 60001;        // 管理 API 端口（用于切换窗口）
let currentCdpUrl = '';        // 当前目标 CDP WebSocket URL
let currentCdpHost = 'localhost';
let currentCdpPort = 9222;     // 默认 Chrome CDP 端口

console.log('🚀 CDP Proxy Server 启动中...');
console.log(`   CDP 代理端口: ${PROXY_PORT}`);
console.log(`   管理 API 端口: ${API_PORT}`);
console.log(`   初始目标: ws://${currentCdpHost}:${currentCdpPort}`);
console.log('');

// ==================== 创建 HTTP 代理 ====================
const proxy = httpProxy.createProxyServer({
  ws: true,
  timeout: 10000,
  proxyTimeout: 10000,
});

// 代理错误处理
proxy.on('error', (err, req, res) => {
  console.error(`❌ 代理错误: ${err.message}`);
  if (res && !res.headersSent) {
    res.writeHead(502, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ 
      error: 'Bad Gateway', 
      message: err.message,
      hint: '请检查目标浏览器是否正在运行'
    }));
  }
});

// ==================== CDP 代理服务器 ====================
const server = http.createServer((req, res) => {
  // CORS 支持
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');

  if (req.method === 'OPTIONS') {
    res.writeHead(200);
    res.end();
    return;
  }

  // 如果没有设置目标，返回错误
  if (!currentCdpUrl) {
    res.writeHead(503, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ 
      error: 'Service Unavailable',
      message: 'No browser window configured. Please switch to a window first.'
    }));
    return;
  }

  // 转发 HTTP 请求到当前目标
  const target = `http://${currentCdpHost}:${currentCdpPort}`;
  console.log(`📡 HTTP 请求: ${req.url} -> ${target}${req.url}`);

  proxy.web(req, res, { target }, (err) => {
    if (err) {
      console.error(`❌ HTTP 转发失败: ${err.message}`);
    }
  });
});

// WebSocket 升级处理（CDP 使用 WebSocket）
server.on('upgrade', (req, socket, head) => {
  if (!currentCdpUrl) {
    console.error('❌ WebSocket 连接被拒绝：未配置目标窗口');
    socket.destroy();
    return;
  }

  const target = currentCdpUrl;
  console.log(`🔌 WebSocket 连接: ${req.url} -> ${target}`);

  // Create upstream WebSocket connection with retry logic
  let retryCount = 0;
  const maxRetries = 3;
  
  function connectToTarget() {
    const targetWs = new WebSocket(target, {
      handshakeTimeout: 10000,
      perMessageDeflate: false,
      skipUTF8Validation: true,
    });

    targetWs.on('open', () => {
      console.log(`✅ Upstream WebSocket connected`);
      
      // Accept client connection
      server.emit('connection', socket, req);
      
      // Pipe data between client and target
      socket.on('data', (data) => {
        if (targetWs.readyState === WebSocket.OPEN) {
          targetWs.send(data);
        }
      });
      
      targetWs.on('message', (data) => {
        if (socket.readyState === socket.OPEN) {
          socket.write(data);
        }
      });
      
      socket.on('close', () => {
        console.log('Client disconnected');
        targetWs.close();
      });
      
      targetWs.on('close', () => {
        console.log('Upstream disconnected');
        socket.end();
      });
      
      socket.on('error', (err) => {
        console.error(`Socket error: ${err.message}`);
        targetWs.close();
      });
      
      targetWs.on('error', (err) => {
        console.error(`Upstream WebSocket error: ${err.message}`);
        socket.end();
      });
    });

    targetWs.on('error', (err) => {
      console.error(`❌ Upstream WebSocket connection failed: ${err.message}`);
      
      if (retryCount < maxRetries) {
        retryCount++;
        console.log(`🔄 Retrying connection (${retryCount}/${maxRetries})...`);
        setTimeout(connectToTarget, 1000 * retryCount);
      } else {
        console.error('❌ Max retries reached, connection failed');
        socket.destroy();
      }
    });
  }
  
  connectToTarget();
});

// 启动 CDP 代理服务器
server.listen(PROXY_PORT, '127.0.0.1', () => {
  console.log(`✅ CDP 代理服务器已就绪: ws://127.0.0.1:${PROXY_PORT}`);
  console.log(`   Hermes Agent 应连接此地址`);
  console.log('');
});

// ==================== 管理 API 服务器 ====================
const apiServer = http.createServer((req, res) => {
  res.setHeader('Content-Type', 'application/json');
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');

  if (req.method === 'OPTIONS') {
    res.writeHead(200);
    res.end();
    return;
  }

  // GET /status - 查询当前状态
  if (req.method === 'GET' && req.url === '/status') {
    res.writeHead(200);
    res.end(JSON.stringify({
      success: true,
      currentCdpUrl: currentCdpUrl || null,
      currentCdpHost: currentCdpHost,
      currentCdpPort: currentCdpPort,
      hasTarget: !!currentCdpUrl,
    }));
    return;
  }

  // POST /switch - 切换目标窗口（通过完整 CDP URL）
  if (req.method === 'POST' && req.url === '/switch') {
    let body = '';
    req.on('data', chunk => { body += chunk; });
    req.on('end', () => {
      try {
        const data = JSON.parse(body);
        
        // 支持两种格式：
        // 1. { "cdpUrl": "ws://localhost:9222/devtools/browser/xxx" }
        // 2. { "cdpPort": 9222 } （会自动构建 URL）
        
        if (data.cdpUrl) {
          // 格式 1：完整的 CDP URL
          const parsed = url.parse(data.cdpUrl);
          currentCdpUrl = data.cdpUrl;
          currentCdpHost = parsed.hostname || 'localhost';
          currentCdpPort = parseInt(parsed.port) || 9222;
          
          console.log(`🔄 切换目标（URL）: ${currentCdpUrl}`);
          
          res.writeHead(200);
          res.end(JSON.stringify({
            success: true,
            previousUrl: currentCdpUrl,
            currentUrl: currentCdpUrl,
            host: currentCdpHost,
            port: currentCdpPort,
          }));
          
        } else if (data.cdpPort) {
          // 格式 2：仅端口号
          if (typeof data.cdpPort !== 'number') {
            res.writeHead(400);
            res.end(JSON.stringify({ error: 'Invalid cdpPort, must be a number' }));
            return;
          }
          
          const oldPort = currentCdpPort;
          currentCdpPort = data.cdpPort;
          currentCdpHost = data.cdpHost || 'localhost';
          currentCdpUrl = `ws://${currentCdpHost}:${currentCdpPort}/devtools/browser`;
          
          console.log(`🔄 切换目标（端口）: ${oldPort} -> ${currentCdpPort}`);
          
          res.writeHead(200);
          res.end(JSON.stringify({
            success: true,
            previousPort: oldPort,
            currentPort: currentCdpPort,
            cdpUrl: currentCdpUrl,
          }));
          
        } else {
          res.writeHead(400);
          res.end(JSON.stringify({ 
            error: 'Missing cdpUrl or cdpPort',
            example: { cdpUrl: 'ws://localhost:9222/devtools/browser/xxx' }
          }));
        }
      } catch (err) {
        res.writeHead(400);
        res.end(JSON.stringify({ error: 'Invalid JSON', details: err.message }));
      }
    });
    return;
  }

  // POST /set-chrome - 直接设置 Chrome CDP 端点（简化版）
  if (req.method === 'POST' && req.url === '/set-chrome') {
    let body = '';
    req.on('data', chunk => { body += chunk; });
    req.on('end', () => {
      try {
        const data = JSON.parse(body);
        const port = data.port || 9222;
        const host = data.host || 'localhost';
        
        currentCdpPort = port;
        currentCdpHost = host;
        currentCdpUrl = `ws://${host}:${port}/devtools/browser`;
        
        console.log(`🔄 设置 Chrome CDP: ws://${host}:${port}`);
        
        res.writeHead(200);
        res.end(JSON.stringify({
          success: true,
          cdpUrl: currentCdpUrl,
          host: currentCdpHost,
          port: currentCdpPort,
        }));
      } catch (err) {
        res.writeHead(400);
        res.end(JSON.stringify({ error: 'Invalid JSON' }));
      }
    });
    return;
  }

  // 404
  res.writeHead(404);
  res.end(JSON.stringify({ error: 'Not Found' }));
});

apiServer.listen(API_PORT, '127.0.0.1', () => {
  console.log(`✅ 管理 API 已就绪: http://127.0.0.1:${API_PORT}`);
  console.log('');
  console.log('💡 使用示例:');
  console.log(`   查看状态: curl http://localhost:${API_PORT}/status`);
  console.log(`   切换窗口: curl -X POST http://localhost:${API_PORT}/switch -d '{"cdpPort": 9222}'`);
  console.log(`   设置 Chrome: curl -X POST http://localhost:${API_PORT}/set-chrome -d '{"port": 9222}'`);
  console.log('');
});

// ==================== 优雅退出 ====================
process.on('SIGINT', () => {
  console.log('\n👋 正在关闭 CDP Proxy...');
  server.close();
  apiServer.close();
  process.exit(0);
});

process.on('SIGTERM', () => {
  console.log('\n👋 收到终止信号，正在关闭...');
  server.close();
  apiServer.close();
  process.exit(0);
});
