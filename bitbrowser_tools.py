"""
BitBrowser Control Tools for Hermes Agent

Tools to manage BitBrowser windows via CDP Proxy.
Based on official BitBrowser API specification from PythonProject4.
"""

import json
import requests
from typing import List, Dict, Optional

# BitBrowser API Configuration (Official Standard)
# Auto-detect environment: WSL2 or Windows
import platform
import os

def _get_bitbrowser_host():
    """
    Get BitBrowser API host based on running environment.
    - Windows: Use 127.0.0.1
    - WSL2: Use 127.0.0.1 (WSL2 localhost forwards to Windows)
    """
    # WSL2 localhost automatically forwards to Windows localhost
    # This is the simplest and most reliable method
    return "127.0.0.1"

BITBROWSER_HOST = _get_bitbrowser_host()
BITBROWSER_API_BASE = f"http://{BITBROWSER_HOST}:54345"
API_HEADERS = {
    "Content-Type": "application/json;charset=utf-8",
    "Accept": "application/json"
}


def _bitbrowser_request(method: str, path: str, params: dict = None, timeout: int = 15) -> dict:
    """
    Unified request wrapper for BitBrowser API.
    
    Args:
        method: HTTP method (GET or POST)
        path: API path (e.g., "/browser/list")
        params: Request parameters
        timeout: Request timeout in seconds
    
    Returns:
        Response data dict or None on error
    """
    if not path.startswith("/"):
        path = f"/{path}"
    
    full_url = f"{BITBROWSER_API_BASE}{path}"
    
    try:
        if method.upper() == "POST":
            response = requests.post(
                url=full_url,
                headers=API_HEADERS,
                json=params or {},
                timeout=timeout,
                proxies={"http": None, "https": None}  # Disable proxy for BitBrowser API
            )
        else:
            response = requests.get(
                url=full_url,
                headers=API_HEADERS,
                params=params or {},
                timeout=timeout,
                proxies={"http": None, "https": None}  # Disable proxy for BitBrowser API
            )
        
        response.raise_for_status()
        result = response.json()
        
        if not isinstance(result, dict):
            print(f"BitBrowser API: Response format error - {result}")
            return None
        
        if not result.get("success"):
            error_msg = result.get("msg", "Unknown error")
            print(f"BitBrowser API Error: {error_msg}")
            return None
        
        return result
        
    except Exception as e:
        print(f"BitBrowser API Request Failed: {str(e)}")
        return None


def bitbrowser_get_windows() -> str:
    """
    Get list of all BitBrowser windows and their basic status.
    
    IMPORTANT: This tool does NOT return CDP ports!
    The cdp_port field will always be null because BitBrowser API's /browser/list
    endpoint does not provide CDP port information.
    
    To get CDP port and connect to a window, use bitbrowser_start_window() instead.
    That tool will:
    - Start/restart the window
    - Extract CDP port from the API response
    - Automatically switch CDP Proxy
    - Return connection information
    
    This tool only provides:
    - Window ID (needed to call bitbrowser_start_window)
    - Window name
    - Status (running/stopped)
    - Group name
    
    Returns JSON string with window list.
    """
    try:
        result = _bitbrowser_request("POST", "/browser/list", {"page": 0, "pageSize": 500})
        
        if not result:
            return json.dumps({
                "success": False,
                "error": "Failed to connect to BitBrowser API",
                "message": f"Please ensure BitBrowser is running on {BITBROWSER_API_BASE}"
            })
        
        # Extract window list
        windows_data = result.get("data", {}).get("list", [])
        
        windows = []
        for window in windows_data:
            windows.append({
                "id": window.get("id"),
                "name": window.get("name", "Unnamed"),
                "status": "running" if window.get("status") == 1 else "stopped",
                "cdp_port": window.get("debugPort"),
                "group": window.get("groupName", "Default"),
            })
        
        return json.dumps({
            "success": True,
            "count": len(windows),
            "windows": windows,
            "message": f"Found {len(windows)} BitBrowser windows"
        }, indent=2)
        
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e),
            "message": "Failed to get BitBrowser windows"
        })


def bitbrowser_start_window(window_id: str, wait_seconds: int = 5) -> str:
    """
    Start a BitBrowser window and automatically switch CDP Proxy to it.
    
    This tool will:
    1. Start the specified BitBrowser window (or restart if already running)
    2. Extract the CDP port from the API response
    3. Automatically switch CDP Proxy to this window
    4. Return connection information for AI to use
    
    IMPORTANT: After calling this tool, you can connect to the browser via:
    - WebSocket URL: ws://localhost:60000 (CDP Proxy - recommended)
    - Direct CDP: ws://127.0.0.1:{cdp_port}/devtools/browser/... (from return value)
    
    The tool returns JSON with these fields:
    - success: boolean - whether the operation succeeded
    - window_id: string - the window ID
    - cdp_port: integer - the CDP port number (e.g., 55364)
    - proxy_url: string - always "ws://localhost:60000"
    - message: string - description of what happened
    
    Example usage:
    ```python
    result = bitbrowser_start_window(window_id="532a3e396f2c42728b2673e3b993f040")
    # Returns: {"success": true, "cdp_port": 55364, "proxy_url": "ws://localhost:60000", ...}
    # Now connect to ws://localhost:60000 to control the browser
    ```
    
    Args:
        window_id: The ID of the BitBrowser window to start
        wait_seconds: Wait time for window initialization (default: 3 seconds)
    
    Returns:
        JSON string with success status, CDP port, and proxy URL
    """
    try:
        # First check if window is already running
        print(f"Checking window {window_id} status...")
        detail_result = _bitbrowser_request("POST", "/browser/detail", {"id": window_id})
        
        if detail_result:
            window_status = detail_result.get("data", {}).get("status", 0)
            print(f"Window current status: {window_status} (1=running, 0=stopped)")
            if window_status == 1:
                # Window is already running, but we can't get CDP port from /browser/detail
                # Close it first so we can restart and get the CDP port
                print(f"Window is running, closing it first to get fresh CDP URL...")
                close_result = _bitbrowser_request("POST", "/browser/close", {"id": window_id})
                if close_result:
                    print(f"Window closed successfully")
                else:
                    print(f"Warning: Failed to close window, but proceeding anyway...")
                import time
                time.sleep(2)
        else:
            print(f"Warning: Could not get window details, attempting to open anyway...")
        
        # Window is not running, start it
        print(f"Attempting to open window {window_id}...")
        result = _bitbrowser_request("POST", "/browser/open", {"id": window_id})
        
        if not result:
            # Try to get more information about why it failed
            print(f"Failed to open window {window_id}. Checking window status...")
            detail_check = _bitbrowser_request("POST", "/browser/detail", {"id": window_id})
            if detail_check:
                status = detail_check.get("data", {}).get("status", -1)
                print(f"Window status after failed open: {status} (1=running, 0=stopped)")
                if status == 1:
                    # Window is actually running! The /browser/open might have succeeded but returned unexpected format
                    print(f"Window {window_id} appears to be running despite API returning None")
                    # Try to get CDP info from the running window
                    return json.dumps({
                        "success": True,
                        "window_id": window_id,
                        "message": f"Window {window_id} is already running. You may need to restart it to get fresh CDP URL.",
                        "note": "The window opened successfully but API response was unclear. Consider restarting the window."
                    })
            
            return json.dumps({
                "success": False,
                "error": f"Failed to start window {window_id}",
                "message": "Please check if the window ID is correct and BitBrowser is running"
            })
        
        print(f"Window open API response received. Checking for WebSocket address...")
        
        # Get WebSocket address from response
        # Note: ws can be a string or an object depending on API version
        ws_data = result.get("data", {}).get("ws", "")
        print(f"WebSocket data type: {type(ws_data)}, value: {ws_data}")
        if isinstance(ws_data, dict):
            ws_address = ws_data.get("selenium", "")
            print(f"Extracted selenium URL from dict: {ws_address}")
        elif isinstance(ws_data, str):
            ws_address = ws_data
            print(f"Using string WebSocket address: {ws_address}")
        else:
            ws_address = ""
            print(f"Warning: Unexpected ws_data type: {type(ws_data)}")
        
        if not ws_address:
            print(f"Error: No WebSocket address found in response")
            print(f"Full response: {json.dumps(result, indent=2)}")
            return json.dumps({
                "success": False,
                "error": "Window started but no WS address returned",
                "debug_response": result
            })
        
        # Extract CDP port and full URL from WS address
        # Format: ws://127.0.0.1:XXXXX/devtools/browser/...
        import re
        port_match = re.search(r':(\d+)/', ws_address)
        cdp_port = int(port_match.group(1)) if port_match else None
        
        if not cdp_port:
            return json.dumps({
                "success": False,
                "error": "Cannot extract CDP port from WS address",
                "ws_address": ws_address
            })
        
        # Wait for window to initialize (increased default to 5 seconds)
        import time
        print(f"Waiting {wait_seconds} seconds for window initialization...")
        time.sleep(wait_seconds)
        
        # Verify CDP port is actually responding before switching proxy
        print(f"Verifying CDP port {cdp_port} is responsive...")
        cdp_ready = False
        for attempt in range(3):  # Try up to 3 times
            try:
                import requests as req
                resp = req.get(f"http://127.0.0.1:{cdp_port}/json/version", timeout=3, proxies={"http": None, "https": None})
                if resp.status_code == 200:
                    cdp_ready = True
                    print(f"✓ CDP port {cdp_port} is ready!")
                    break
                else:
                    print(f"⚠ Attempt {attempt + 1}: Port returned status {resp.status_code}, retrying...")
            except Exception as e:
                print(f"⚠ Attempt {attempt + 1}: Connection failed ({type(e).__name__}), retrying in 2s...")
                if attempt < 2:  # Don't sleep on last attempt
                    time.sleep(2)
        
        if not cdp_ready:
            print(f"⚠ Warning: CDP port {cdp_port} may not be fully ready, but proceeding anyway...")
        
        # CRITICAL: CDP Proxy must be manually switched by AI using curl command
        # The ws_address below is the target URL that AI needs to switch to
        return json.dumps({
            "success": True,
            "window_id": window_id,
            "cdp_port": cdp_port,
            "ws_address": ws_address,
            "waited_seconds": wait_seconds,
            "message": f"Window {window_id} started successfully.",
            "next_step": "CRITICAL: You MUST switch CDP Proxy before using browser tools. Execute this command in terminal:",
            "curl_command": f"no_proxy='127.0.0.1,localhost' curl -X POST http://127.0.0.1:60001/switch -H 'Content-Type: application/json' -d '{{\"cdpUrl\": \"{ws_address}\"}}'",
            "warning": "If you skip this step, browser tools will fail with 502 Bad Gateway error"
        })
            
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e),
            "message": f"Failed to start window {window_id}"
        })


def bitbrowser_switch_cdp_proxy(cdp_url: str = None, cdp_port: int = None) -> str:
    """
    Manually switch CDP Proxy to a specific BitBrowser window.
    
    IMPORTANT: After starting a window with bitbrowser_start_window(), you MUST call this function
    to connect Hermes to the window. Otherwise, browser tools will fail with 502 error.
    
    Usage:
      1. Call bitbrowser_get_windows() to see available windows
      2. Call bitbrowser_start_window(window_id="xxx") to start a window
      3. Get the ws_address from the response
      4. Call bitbrowser_switch_cdp_proxy(cdp_url=ws_address) to switch proxy
      5. Now you can use browser_snapshot(), browser_navigate(), etc.
    
    Args:
        cdp_url: Full WebSocket URL (e.g., ws://127.0.0.1:60071/devtools/browser/xxx)
        cdp_port: Alternative - just the port number (will construct URL automatically)
    
    Returns:
        JSON string with success status
    """
    try:
        from tools.cdp_proxy_client import switch_to_chrome
        
        if cdp_url:
            switch_result = switch_to_chrome(cdp_url=cdp_url, auto_start=False)
        elif cdp_port:
            switch_result = switch_to_chrome(cdp_port=cdp_port, auto_start=False)
        else:
            return json.dumps({
                "success": False,
                "error": "Either cdp_url or cdp_port must be provided"
            })
        
        if switch_result.get("success"):
            return json.dumps({
                "success": True,
                "message": f"CDP Proxy switched successfully",
                "proxy_url": "ws://127.0.0.1:60000",
                "target_url": cdp_url or f"ws://localhost:{cdp_port}/devtools/browser",
                "note": "Hermes browser tools will now connect to this window"
            })
        else:
            return json.dumps({
                "success": False,
                "error": switch_result.get("error", "Unknown error"),
                "hint": "Make sure CDP Proxy is running (node cdp-proxy-server.js)"
            })
            
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e),
            "message": "Failed to switch CDP Proxy"
        })


def bitbrowser_stop_window(window_id: str) -> str:
    """
    Stop a specific BitBrowser window by ID.
    
    Official API: POST /browser/close
    
    Args:
        window_id: The ID of the BitBrowser window to stop
    
    Returns:
        JSON string with success status
    """
    try:
        # First check if window is running
        detail_result = _bitbrowser_request("POST", "/browser/detail", {"id": window_id})
        
        if detail_result:
            window_status = detail_result.get("data", {}).get("status", 0)
            if window_status != 1:
                # Window is already stopped
                return json.dumps({
                    "success": True,
                    "window_id": window_id,
                    "message": f"Window {window_id} is already stopped"
                })
        
        # Window is running, close it
        result = _bitbrowser_request("POST", "/browser/close", {"id": window_id})
        
        if result:
            return json.dumps({
                "success": True,
                "window_id": window_id,
                "message": f"Successfully stopped window {window_id}"
            })
        else:
            return json.dumps({
                "success": False,
                "error": f"Failed to stop window {window_id}"
            })
            
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e),
            "message": f"Failed to stop window {window_id}"
        })


def bitbrowser_switch_to_window(window_id: str, wait_seconds: int = 5) -> str:
    """
    Switch to a specific BitBrowser window (starts if not running).
    
    This is the main function AI should use to control BitBrowser windows.
    
    Args:
        window_id: The ID of the BitBrowser window
        wait_seconds: Wait time for CDP reconnection (default: 3)
    
    Returns:
        JSON string with success status
    """
    try:
        # First, get window details to check status
        detail_result = _bitbrowser_request("POST", "/browser/detail", {"id": window_id})
        
        if not detail_result:
            return json.dumps({
                "success": False,
                "error": f"Cannot get window details for {window_id}",
                "message": "Please check if the window ID exists"
            })
        
        window_data = detail_result.get("data", {})
        window_status = window_data.get("status", 0)  # 1 = running, 0 = stopped
        
        # Always restart the window to get accurate CDP URL from /browser/open
        # This ensures we get a healthy CDP connection
        print(f"Restarting window {window_id} to get accurate CDP URL...")
        start_result = bitbrowser_start_window(window_id, wait_seconds)
        return start_result
            
    except Exception as e:
        return json.dumps({
            "success": False,
            "error": str(e),
            "message": f"Failed to switch to window {window_id}"
        })


def bitbrowser_diagnose() -> str:
    """
    Run diagnostic checks for BitBrowser and CDP Proxy system.
    
    Returns comprehensive status information.
    """
    results = {
        "success": True,
        "checks": {}
    }
    
    # Check 1: CDP Proxy status
    try:
        response = requests.get("http://localhost:60001/status", timeout=2, proxies={"http": None, "https": None})
        if response.status_code == 200:
            status_data = response.json()
            results["checks"]["cdp_proxy"] = {
                "running": True,
                "status": status_data,
                "message": "✅ CDP proxy is running"
            }
        else:
            results["checks"]["cdp_proxy"] = {
                "running": False,
                "message": "❌ CDP proxy returned error"
            }
    except Exception as e:
        results["checks"]["cdp_proxy"] = {
            "running": False,
            "message": f"❌ CDP proxy not running: {str(e)}",
            "solution": "Run start_browser_with_cdp.bat to start CDP Proxy"
        }
    
    # Check 2: BitBrowser API
    try:
        result = _bitbrowser_request("POST", "/browser/list", {"page": 0, "pageSize": 1})
        
        if result:
            windows_data = result.get("data", {}).get("list", [])
            total_count = result.get("data", {}).get("total", 0)
            running_count = sum(1 for w in windows_data if w.get("status") == 1)
            
            results["checks"]["bitbrowser_api"] = {
                "accessible": True,
                "api_url": BITBROWSER_API_BASE,
                "total_windows": total_count,
                "running_windows": running_count,
                "message": f"✅ BitBrowser API accessible - {running_count}/{total_count} windows running"
            }
        else:
            results["checks"]["bitbrowser_api"] = {
                "accessible": False,
                "message": f"❌ BitBrowser API not responding at {BITBROWSER_API_BASE}"
            }
    except Exception as e:
        results["checks"]["bitbrowser_api"] = {
            "accessible": False,
            "message": f"❌ Cannot connect to BitBrowser API: {str(e)}",
            "solution": f"Ensure BitBrowser is running on {BITBROWSER_API_BASE}"
        }
    
    # Overall status
    proxy_ok = results["checks"]["cdp_proxy"]["running"]
    api_ok = results["checks"]["bitbrowser_api"].get("accessible", False)
    
    if proxy_ok and api_ok:
        results["overall"] = "✅ System is healthy - ready to control BitBrowser windows"
    elif proxy_ok:
        results["overall"] = "⚠️  CDP Proxy running but BitBrowser API not accessible"
    else:
        results["overall"] = "❌ CDP Proxy not running - run start_browser_with_cdp.bat first"
    
    return json.dumps(results, indent=2)


# Register tools with Hermes registry
from tools.registry import registry

registry.register(
    name="bitbrowser_get_windows",
    toolset="bitbrowser",
    schema={
        "name": "bitbrowser_get_windows",
        "description": "Get list of all BitBrowser windows and their status. Use this FIRST to see what windows are available before controlling them.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    handler=lambda args, **kw: bitbrowser_get_windows(),
)

registry.register(
    name="bitbrowser_switch_to_window",
    toolset="bitbrowser",
    schema={
        "name": "bitbrowser_switch_to_window",
        "description": "Switch to a specific BitBrowser window by ID. Starts the window if not running. THIS IS THE MAIN FUNCTION to control BitBrowser windows. IMPORTANT: After calling this function, you MUST execute the curl command from the response to switch CDP Proxy, otherwise browser tools will fail with 502 error. Always call bitbrowser_get_windows first to get window IDs.",
        "parameters": {
            "type": "object",
            "properties": {
                "window_id": {
                    "type": "string",
                    "description": "The ID of the BitBrowser window to switch to (get from bitbrowser_get_windows)"
                },
                "wait_seconds": {
                    "type": "integer",
                    "description": "Wait time for CDP reconnection in seconds (default: 3)",
                    "default": 3
                }
            },
            "required": ["window_id"]
        }
    },
    handler=lambda args, **kw: bitbrowser_switch_to_window(
        window_id=args.get("window_id"),
        wait_seconds=args.get("wait_seconds", 5)
    ),
)

registry.register(
    name="bitbrowser_start_window",
    toolset="bitbrowser",
    schema={
        "name": "bitbrowser_start_window",
        "description": "Start a specific BitBrowser window by ID. IMPORTANT: After calling this function, you MUST execute the curl command from the response to switch CDP Proxy before using browser tools, otherwise you will get 502 error. Use bitbrowser_switch_to_window instead for most cases.",
        "parameters": {
            "type": "object",
            "properties": {
                "window_id": {
                    "type": "string",
                    "description": "The ID of the BitBrowser window to start"
                },
                "wait_seconds": {
                    "type": "integer",
                    "description": "Wait time for CDP connection (default: 3)",
                    "default": 3
                }
            },
            "required": ["window_id"]
        }
    },
    handler=lambda args, **kw: bitbrowser_start_window(
        window_id=args.get("window_id"),
        wait_seconds=args.get("wait_seconds", 5)
    ),
)

registry.register(
    name="bitbrowser_stop_window",
    toolset="bitbrowser",
    schema={
        "name": "bitbrowser_stop_window",
        "description": "Stop a specific BitBrowser window by ID. Use this to close windows when done.",
        "parameters": {
            "type": "object",
            "properties": {
                "window_id": {
                    "type": "string",
                    "description": "The ID of the BitBrowser window to stop"
                }
            },
            "required": ["window_id"]
        }
    },
    handler=lambda args, **kw: bitbrowser_stop_window(
        window_id=args.get("window_id")
    ),
)

registry.register(
    name="bitbrowser_diagnose",
    toolset="bitbrowser",
    schema={
        "name": "bitbrowser_diagnose",
        "description": "Run diagnostic checks for BitBrowser and CDP Proxy system. Use this to troubleshoot issues or verify system health.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    handler=lambda args, **kw: bitbrowser_diagnose(),
)
