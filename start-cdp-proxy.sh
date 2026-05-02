#!/bin/bash
# Start CDP Proxy Server for BitBrowser

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROXY_FILE="$SCRIPT_DIR/cdp-proxy-server.js"
AGENT_DIR="$SCRIPT_DIR/hermes-agent"

echo "=========================================="
echo "  Starting CDP Proxy Server"
echo "=========================================="
echo ""

# Start OpenCLI Daemon
echo "🔄 Checking OpenCLI..."
if command -v opencli &> /dev/null; then
    if ! opencli doctor 2>&1 | grep -q "Everything looks good"; then
        echo "⚡ Starting OpenCLI Daemon..."
        opencli doctor > /dev/null 2>&1
        sleep 2
        echo "✓ OpenCLI Daemon started"
    else
        echo "✓ OpenCLI already running"
    fi
else
    echo "⚠️  OpenCLI not installed, skipping..."
fi
echo ""

# Check Node.js
if ! command -v node &> /dev/null; then
    echo "❌ Error: Node.js is not installed"
    exit 1
fi
echo "✓ Node.js: $(node --version)"

# Check proxy file
if [ ! -f "$PROXY_FILE" ]; then
    echo "❌ Error: cdp-proxy-server.js not found"
    exit 1
fi
echo "✓ Proxy file: $PROXY_FILE"

# Use hermes-agent's node_modules
export NODE_PATH="$AGENT_DIR/node_modules"
echo "✓ Using dependencies from: $AGENT_DIR/node_modules"
echo ""

echo "Starting CDP Proxy Server..."
echo ""
node "$PROXY_FILE"
