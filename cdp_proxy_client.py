"""
CDP Proxy Client - Helper functions to switch CDP connections
"""
import requests
import json

PROXY_HOST = "127.0.0.1"
CDP_PROXY_PORT = 60000      # CDP WebSocket proxy port
MANAGEMENT_API_PORT = 60001  # Management API port for /status, /switch

# Create a session with proxy disabled for local connections
_local_session = requests.Session()
_local_session.trust_env = False  # Ignore environment proxy settings
_local_session.proxies = {"http": None, "https": None}

def get_proxy_status():
    """Get current CDP Proxy status"""
    try:
        response = _local_session.get(f"http://{PROXY_HOST}:{MANAGEMENT_API_PORT}/status", timeout=5)
        return response.json()
    except Exception as e:
        return {"error": str(e)}

def switch_to_chrome(cdp_port: int = None, cdp_url: str = None, auto_start: bool = True):
    """
    Switch CDP Proxy to a specific Chrome window
    
    Args:
        cdp_port: The CDP port of the Chrome window (optional)
        cdp_url: Full WebSocket URL (optional, takes precedence over cdp_port)
        auto_start: Whether to auto-start proxy if not running (default: True)
    
    Returns:
        dict: Response from the proxy server
    """
    try:
        # Prefer full URL if provided
        if cdp_url:
            payload = {"cdpUrl": cdp_url}
        elif cdp_port:
            payload = {"cdpPort": cdp_port}
        else:
            return {"success": False, "error": "Either cdp_port or cdp_url must be provided"}
        
        response = _local_session.post(
            f"http://{PROXY_HOST}:{MANAGEMENT_API_PORT}/switch",
            json=payload,
            timeout=5
        )
        
        # Try to parse JSON response, but handle non-JSON responses gracefully
        try:
            result = response.json()
        except ValueError:
            # If response is not JSON, create a success response based on status code
            if response.status_code == 200:
                result = {
                    "success": True,
                    "message": f"Switched to CDP port {cdp_port}",
                    "status_code": response.status_code
                }
            else:
                result = {
                    "success": False,
                    "error": f"HTTP {response.status_code}: {response.text[:100]}",
                    "status_code": response.status_code
                }
        
        if result.get("success"):
            # Don't print here - let the caller decide what to display
            pass
        else:
            # Only print warnings for actual failures
            if response.status_code != 200:
                print(f"⚠ CDP Proxy switch warning: {result.get('error', 'Unknown error')}")
        
        return result
    except requests.exceptions.ConnectionError:
        error_msg = f"Cannot connect to CDP Proxy Management API at {PROXY_HOST}:{MANAGEMENT_API_PORT}"
        print(f"✗ {error_msg}")
        print(f"  Is CDP Proxy running? Start it with: node cdp-proxy-server.js")
        return {"success": False, "error": error_msg}
    except requests.exceptions.Timeout:
        error_msg = f"Connection to CDP Proxy timed out"
        print(f"✗ {error_msg}")
        return {"success": False, "error": error_msg}
    except Exception as e:
        error_msg = f"Failed to switch CDP Proxy: {str(e)}"
        print(f"✗ {error_msg}")
        return {"success": False, "error": error_msg}

def diagnose_proxy():
    """Diagnose CDP Proxy connection"""
    print("=" * 50)
    print("CDP Proxy Diagnosis")
    print("=" * 50)
    
    # Check if proxy is running
    status = get_proxy_status()
    
    if "error" in status:
        print(f"✗ CDP Proxy is NOT running")
        print(f"  Error: {status['error']}")
        print(f"\nTo start CDP Proxy:")
        print(f"  node cdp-proxy-server.js")
        return False
    
    print(f"✓ CDP Proxy is running")
    print(f"  Proxy Port: {status.get('proxy_port')}")
    print(f"  Info Port: {status.get('current_cdp_port', 'Not connected')}")
    print(f"  Current CDP: {status.get('current_cdp_port', 'None')}")
    
    return True

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        # Switch mode
        port = int(sys.argv[1])
        print(f"Switching CDP Proxy to port {port}...")
        result = switch_to_chrome(port)
        print(json.dumps(result, indent=2))
    else:
        # Diagnose mode
        diagnose_proxy()
