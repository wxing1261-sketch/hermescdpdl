# BitBrowser Control Skill

## ⚡ Quick Start - How to Call Tools

**These tools are ALREADY REGISTERED in Hermes Agent. You can call them directly!**

```python
# ✅ CORRECT - Direct tool call (like browser_navigate or terminal)
bitbrowser_diagnose()
bitbrowser_get_windows()
bitbrowser_switch_to_window(window_id="abc123...")

# ❌ WRONG - Don't do this
terminal(command="python3 -c 'from bitbrowser_tools import ...'")
browser_navigate(url="http://127.0.0.1:54345/...")
```

**Tool calling works the same way as any other Hermes tool:**
1. Decide which tool to call based on user's request
2. Call the tool directly in your response
3. System executes the tool and returns result
4. Use the result to respond to user

---

## Overview

This skill teaches AI how to control **BitBrowser** (比特浏览器) windows through CDP Proxy. BitBrowser is a multi-window browser management tool that allows running multiple isolated browser instances.

## Architecture

```
Hermes Agent → BitBrowser Tools → CDP Proxy (port 60000) → BitBrowser Windows (dynamic ports)
                                      ↓
                                 Management API (port 60001)
```

### Key Components

1. **CDP Proxy** (端口 60000/60001)
   - Fixed port that Hermes Gateway connects to
   - Dynamically forwards to different BitBrowser windows
   - No restart needed when switching windows

2. **BitBrowser API** (http://127.0.0.1:54345)
   - Official BitBrowser local API
   - Used to start/stop/query windows
   - Returns WebSocket debugging addresses

3. **BitBrowser Tools** (`bitbrowser_tools.py`)
   - Registered as Hermes tools
   - AI calls these to control windows
   - Handles CDP Proxy switching automatically

---

## Available Tools

### 1. `bitbrowser_diagnose()` - System Health Check

**When to use:** 
- First thing when user asks about browser status
- Troubleshooting connection issues
- Verifying system is ready

**Example:**
```
User: "Check if the browser system is working"

AI: Calls bitbrowser_diagnose()

Returns:
{
  "checks": {
    "cdp_proxy": {"running": true, ...},
    "bitbrowser_api": {"accessible": true, "total_windows": 50, "running_windows": 5}
  },
  "overall": "✅ System is healthy - ready to control BitBrowser windows"
}
```

---

### 2. `bitbrowser_get_windows()` - List All Windows

**When to use:**
- BEFORE controlling any window (ALWAYS call this first!)
- User asks "what windows are available?"
- Need to find a specific window by name or ID

**Example:**
```
User: "Show me all available browser windows"

AI: Calls bitbrowser_get_windows()

Returns:
{
  "success": true,
  "count": 50,
  "windows": [
    {
      "id": "abc123-def456-ghi789",
      "name": "窗口1",
      "status": "stopped",
      "cdp_port": null,
      "group": "Default"
    },
    {
      "id": "xyz987-uvw654-rst321",
      "name": "工作账号",
      "status": "running",
      "cdp_port": 9222,
      "group": "工作"
    }
  ]
}
```

**⚠️ CRITICAL:** Always check the response to get the correct `window_id` before switching!

---

### 3. `bitbrowser_switch_to_window(window_id, wait_seconds=3)` - Switch to Window

**This is the MAIN function for controlling BitBrowser windows.**

**When to use:**
- User wants to use a specific browser window
- Need to switch between different accounts/windows
- Starting a new browsing session

**Parameters:**
- `window_id` (required): The ID from `bitbrowser_get_windows()`
- `wait_seconds` (optional): Wait time for reconnection (default: 3)

**What it does:**
1. Checks if window is running
2. If not running, starts it automatically
3. Extracts CDP port from BitBrowser API
4. Switches CDP Proxy to this window
5. Waits for Hermes Gateway to reconnect
6. Returns success/failure

**Example:**
```
User: "Open the work account browser"

AI Steps:
1. Call bitbrowser_get_windows() to find the window
2. Find window with name "工作账号" → get its ID
3. Call bitbrowser_switch_to_window(window_id="xyz987-uvw654-rst321")

Returns:
{
  "success": true,
  "window_id": "xyz987-uvw654-rst321",
  "cdp_port": 9222,
  "proxy_url": "ws://localhost:60000",
  "waited_seconds": 3,
  "message": "Successfully switched to window xyz987-uvw654-rst321"
}

AI: "I've switched to the work account browser. What would you like to do?"
```

**⚠️ CRITICAL WORKFLOW:**
```
✅ CORRECT:
1. bitbrowser_get_windows() → get window list
2. Find the right window_id
3. bitbrowser_switch_to_window(window_id="...")
4. Now use browser tools (navigate, click, type, etc.)

❌ WRONG:
- Calling switch_to_window without getting window_id first
- Using hardcoded window IDs
- Not checking if switch was successful
```

---

### 4. `bitbrowser_start_window(window_id, wait_seconds=3)` - Start Window

**When to use:**
- Want to start a window WITHOUT switching to it immediately
- Pre-starting multiple windows for later use
- Rarely needed (use `switch_to_window` instead)

**Example:**
```
User: "Start windows 1, 2, and 3 but don't switch to them yet"

AI:
1. bitbrowser_get_windows() → get all window IDs
2. bitbrowser_start_window(window_id="id1")
3. bitbrowser_start_window(window_id="id2")
4. bitbrowser_start_window(window_id="id3")
```

---

### 5. `bitbrowser_stop_window(window_id)` - Stop Window

**When to use:**
- User wants to close a specific window
- Cleaning up after finishing tasks
- Freeing up resources

**Example:**
```
User: "Close the work account browser"

AI:
1. bitbrowser_get_windows() → find the window ID
2. bitbrowser_stop_window(window_id="xyz987-uvw654-rst321")

Returns:
{
  "success": true,
  "window_id": "xyz987-uvw654-rst321",
  "message": "Successfully stopped window xyz987-uvw654-rst321"
}
```

---

## Complete Workflow Examples

### Example 1: Basic Browser Control

```
User: "Open Google in a new browser window"

AI Thought Process:
1. Need to start a browser window first
2. Get list of available windows
3. Pick one and switch to it
4. Then navigate to Google

Actions:
1. Call bitbrowser_get_windows()
   → Get window list, pick first available window
   
2. Call bitbrowser_switch_to_window(window_id="abc123...")
   → Window starts, CDP Proxy switches
   
3. Call browser_navigate(url="https://www.google.com")
   → Navigate to Google
   
4. Respond: "I've opened Google in a new browser window."
```

---

### Example 2: Switching Between Multiple Accounts

```
User: "I need to check my personal email, then switch to work email"

AI Actions:
1. bitbrowser_get_windows()
   → Find "个人邮箱" window (id: personal_123)
   → Find "工作邮箱" window (id: work_456)

2. bitbrowser_switch_to_window(window_id="personal_123")
   → Switch to personal email window
   
3. browser_navigate(url="https://mail.google.com")
   → Open Gmail
   
4. [User checks personal email]

5. bitbrowser_switch_to_window(window_id="work_456")
   → Switch to work email window
   
6. browser_navigate(url="https://outlook.office.com")
   → Open Outlook

7. Respond: "Switched to work email. What would you like to do?"
```

---

### Example 3: Managing Multiple Windows

```
User: "Start 3 browser windows for different tasks"

AI Actions:
1. bitbrowser_get_windows()
   → Get list of all windows
   
2. Pick 3 windows and start them:
   - bitbrowser_start_window(window_id="win1")
   - bitbrowser_start_window(window_id="win2")
   - bitbrowser_start_window(window_id="win3")

3. Switch to first window:
   - bitbrowser_switch_to_window(window_id="win1")

4. Respond: "I've started 3 browser windows. Currently viewing window 1. 
   Say 'switch to window 2' or 'switch to window 3' to change."
```

---

### Example 4: Cleanup After Task

```
User: "I'm done with the shopping task, close that browser"

AI Actions:
1. bitbrowser_get_windows()
   → Find the window used for shopping (by name or status)
   
2. bitbrowser_stop_window(window_id="shopping_win_id")
   → Close the window
   
3. Respond: "I've closed the shopping browser window."
```

---

## Common Patterns

### Pattern 1: Always Get Windows First

```python
# ✅ ALWAYS do this:
windows = bitbrowser_get_windows()
# Parse the response to find the right window_id
window_id = find_window_by_name(windows, "目标窗口")
bitbrowser_switch_to_window(window_id=window_id)

# ❌ NEVER do this:
bitbrowser_switch_to_window(window_id="hardcoded_id")  # Don't hardcode!
```

---

### Pattern 2: Check Success Before Proceeding

```python
# ✅ Check if switch was successful:
result = bitbrowser_switch_to_window(window_id="...")
if result["success"]:
    # Now safe to use browser tools
    browser_navigate(url="...")
else:
    # Handle error
    print(f"Failed to switch: {result['error']}")
```

---

### Pattern 3: Use Diagnostic When Things Go Wrong

```python
# If browser tools fail:
result = browser_navigate(url="...")
if "error" in result:
    # Run diagnosis
    diagnose = bitbrowser_diagnose()
    print(diagnose)
    # Report issue to user
```

---

## Error Handling

### Error 1: Cannot Connect to BitBrowser API

```
Error: "Cannot connect to BitBrowser API at http://127.0.0.1:54345"

Solution:
1. Check if BitBrowser application is running
2. Verify API port is 54345 (check BitBrowser settings)
3. Call bitbrowser_diagnose() to confirm
```

---

### Error 2: Window ID Not Found

```
Error: "Cannot get window details for xxx"

Solution:
1. Call bitbrowser_get_windows() again
2. Verify the window_id is correct
3. Check if window exists in the list
```

---

### Error 3: CDP Proxy Switch Failed

```
Error: "Failed to switch CDP Proxy"

Solution:
1. Check if CDP Proxy is running: bitbrowser_diagnose()
2. Verify CDP port was extracted correctly
3. Try switching again with longer wait_seconds
```

---

### Error 4: Window Already Running

```
Note: This is NOT an error!

If window is already running, switch_to_window will:
- Skip starting the window
- Just switch CDP Proxy to it
- Return success

This is expected behavior.
```

---

## Best Practices

### ✅ DO:

1. **Always call `bitbrowser_get_windows()` first**
   - Never assume window IDs
   - Always get fresh window list

2. **Check operation results**
   - Verify each step succeeded
   - Handle errors gracefully

3. **Use descriptive window names**
   - Help users identify windows
   - Make switching easier

4. **Run diagnostics when troubleshooting**
   - `bitbrowser_diagnose()` is your friend
   - Use it before asking for help

5. **Inform users about window state**
   - "Switched to window X"
   - "Window Y is now closed"

---

### ❌ DON'T:

1. **Don't hardcode window IDs**
   - IDs can change
   - Always query first

2. **Don't skip error checking**
   - Operations can fail
   - Handle failures gracefully

3. **Don't assume windows are running**
   - Check status first
   - Use switch_to_window (it auto-starts)

4. **Don't forget to wait**
   - CDP Proxy needs time to reconnect
   - Default 3 seconds is usually enough

5. **Don't leave windows open unnecessarily**
   - Close windows when done
   - Save system resources

---

## Quick Reference

### Common Commands

```
Get window list:          bitbrowser_get_windows()
Switch to window:         bitbrowser_switch_to_window(window_id="...")
Start window:             bitbrowser_start_window(window_id="...")
Stop window:              bitbrowser_stop_window(window_id="...")
Check system health:      bitbrowser_diagnose()
```

### Typical Flow

```
1. bitbrowser_diagnose()           → Check system
2. bitbrowser_get_windows()        → Get window list
3. bitbrowser_switch_to_window()   → Switch to target
4. [Use browser tools]             → Navigate, click, type
5. bitbrowser_stop_window()        → Close when done (optional)
```

---

## Integration with Browser Tools

After switching to a window, you can use standard browser tools:

```python
# Switch to window
bitbrowser_switch_to_window(window_id="...")

# Now use browser tools:
browser_navigate(url="https://example.com")
browser_click(ref="@e1")
browser_type(ref="@e2", text="Hello")
browser_snapshot()
# ... and more
```

The CDP Proxy handles the connection, so browser tools work transparently.

---

## Summary

**Remember these key points:**

1. 🎯 **Main function**: `bitbrowser_switch_to_window(window_id)`
2. 📋 **Always first**: `bitbrowser_get_windows()` to get IDs
3. 🔍 **Troubleshoot**: `bitbrowser_diagnose()` when issues occur
4. ⏱️ **Wait time**: Default 3 seconds for reconnection
5. 🔄 **No restart**: CDP Proxy switches instantly, no Gateway restart needed

**You're now ready to control BitBrowser windows!** 🚀
