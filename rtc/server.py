#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RTC HTTP Server
提供本地 API 接口，供前端调用
"""

import json
import os
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Dict, Any

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from main import RTCAudioSystem


class RTCHandler(BaseHTTPRequestHandler):
    """RTC HTTP 请求处理器"""

    system: RTCAudioSystem = None

    def log_message(self, format, *args):
        """自定义日志格式"""
        print(f"[RTC Server] {args[0]}")

    def do_GET(self):
        """处理 GET 请求"""
        if self.path == "/status":
            self._send_json(200, self.system.xp_system.get_status())
        elif self.path == "/prompt":
            self._send_json(200, {"prompt": self.system.get_system_prompt()})
        elif self.path == "/health":
            self._send_json(200, {"status": "ok"})
        else:
            self._send_json(404, {"error": "Not Found"})

    def do_POST(self):
        """处理 POST 请求"""
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8")

        try:
            data = json.loads(body) if body else {}
        except json.JSONDecodeError:
            self._send_json(400, {"error": "Invalid JSON"})
            return

        if self.path == "/xp/allocate":
            result = self._handle_allocate_xp(data)
            self._send_json(200, result)
        elif self.path == "/memory/explicit":
            result = self._handle_save_explicit(data)
            self._send_json(200, result)
        elif self.path == "/memory/implicit":
            result = self._handle_save_implicit(data)
            self._send_json(200, result)
        elif self.path == "/memory/search":
            result = self._handle_search(data)
            self._send_json(200, result)
        elif self.path == "/parrot/should_speak":
            should_speak = self.system.should_parrot_speak()
            self._send_json(200, {"should_speak": should_speak})
        elif self.path == "/parrot/infantize":
            text = data.get("text", "")
            infantized = self.system.infantize_text(text)
            self._send_json(200, {"original": text, "infantized": infantized})
        else:
            self._send_json(404, {"error": "Not Found"})

    def _handle_allocate_xp(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """处理经验值分配"""
        tool_type = data.get("tool_type", "tool_ambient_eavesdropping")
        text = data.get("text", "")
        result = self.system.allocate_xp(tool_type, text)
        return {"success": True, "result": result}

    def _handle_save_explicit(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """处理保存显性词汇"""
        word = data.get("word", "")
        category = data.get("category", "general")
        success = self.system.save_explicit_word(word, category)
        return {"success": success}

    def _handle_save_implicit(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """处理保存隐性文本"""
        text = data.get("text", "")
        success = self.system.save_implicit_text(text)
        return {"success": success}

    def _handle_search(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """处理记忆搜索"""
        query = data.get("query", "")
        results = self.system.search_memories(query)
        return {"success": True, "results": results}

    def _send_json(self, status_code: int, data: Dict[str, Any]):
        """发送 JSON 响应"""
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        response = json.dumps(data, ensure_ascii=False)
        self.wfile.write(response.encode("utf-8"))


def run_server(port: int = 8765, system: RTCAudioSystem = None):
    """运行 RTC HTTP Server"""
    RTCHandler.system = system

    server_address = ("", port)
    httpd = HTTPServer(server_address, RTCHandler)

    print(f"🚀 RTC HTTP Server 启动于 http://localhost:{port}")
    print(f"📌 可用接口:")
    print(f"   GET  /status        - 获取系统状态")
    print(f"   GET  /prompt        - 获取 System Prompt")
    print(f"   GET  /health        - 健康检查")
    print(f"   POST /xp/allocate   - 分配经验值")
    print(f"   POST /memory/explicit - 保存显性词汇")
    print(f"   POST /memory/implicit - 保存隐性文本")
    print(f"   POST /memory/search   - 搜索记忆")
    print(f"   POST /parrot/should_speak - 判断是否模仿说话")
    print(f"   POST /parrot/infantize    - 婴儿化文本")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n👋 RTC HTTP Server 已停止")
        httpd.shutdown()


if __name__ == "__main__":
    import sys

    port = 8765
    if len(sys.argv) > 1:
        port = int(sys.argv[1])

    system = RTCAudioSystem()
    run_server(port, system)
