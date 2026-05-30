#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
火山引擎 RTC 客户端封装
"""

import json
import time
import hashlib
import hmac
import requests
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from urllib.parse import urlparse

class VolcanoRTCClient:
    """火山引擎 RTC 客户端"""

    def __init__(self, config: Dict[str, Any]):
        self.access_key = config.get("access_key", "")
        self.secret_key = config.get("secret_key", "")
        self.app_id = config.get("app_id", "")
        self.app_key = config.get("app_key", "")
        self.region = config.get("region", "cn-north-1")
        self.service = config.get("service", "rtc")
        self.endpoint = "https://rtc.volcengineapi.com"

    def _hmac_sha256(self, key: bytes, msg: str) -> bytes:
        """HMAC-SHA256 签名"""
        return hmac.new(key, msg.encode('utf-8'), hashlib.sha256).digest()

    def _sha256_hash(self, msg: str) -> str:
        """SHA256 哈希"""
        return hashlib.sha256(msg.encode('utf-8')).hexdigest()

    def _get_canonical_request(self, method: str, uri: str, query: str, headers: Dict, body: str) -> str:
        """构建规范请求字符串"""
        canonical_uri = uri if uri else '/'
        canonical_querystring = query
        signed_headers_list = ['content-type', 'host', 'x-date']
        signed_headers = ';'.join(signed_headers_list)

        canonical_headers = ''
        for header in signed_headers_list:
            if header == 'content-type':
                canonical_headers += f'content-type:{headers["Content-Type"]}\n'
            elif header == 'host':
                canonical_headers += f'host:{headers["Host"]}\n'
            elif header == 'x-date':
                canonical_headers += f'x-date:{headers["X-Date"]}\n'

        payload_hash = self._sha256_hash(body)
        canonical_request = f"{method}\n{canonical_uri}\n{canonical_querystring}\n{canonical_headers}\n{signed_headers}\n{payload_hash}"
        return canonical_request

    def _build_signature_v4(self, method: str, url: str, headers: Dict[str, str], body: str) -> Dict[str, str]:
        """构建 AWS 签名 v4"""
        parsed_url = urlparse(url)
        host = parsed_url.netloc
        path = parsed_url.path if parsed_url.path else '/'
        query = parsed_url.query

        canonical_request = self._get_canonical_request(method, path, query, headers, body)
        amz_date = headers['X-Date']
        date_stamp = amz_date[:8]
        credential_scope = f"{date_stamp}/{self.region}/{self.service}/request"
        hashed_canonical_request = self._sha256_hash(canonical_request)
        string_to_sign = f"HMAC-SHA256\n{amz_date}\n{credential_scope}\n{hashed_canonical_request}"

        def sign(key: bytes, msg: str) -> bytes:
            return hmac.new(key, msg.encode('utf-8'), hashlib.sha256).digest()

        k_date = sign(self.secret_key.encode('utf-8'), date_stamp)
        k_region = sign(k_date, self.region)
        k_service = sign(k_region, self.service)
        k_signing = sign(k_service, "request")
        signature = hmac.new(k_signing, string_to_sign.encode('utf-8'), hashlib.sha256).hexdigest()

        authorization = f"HMAC-SHA256 Credential={self.access_key}/{credential_scope}, SignedHeaders=content-type;host;x-date, Signature={signature}"
        return {'Authorization': authorization}

    def call_api(self, action: str, version: str, body: Dict[str, Any]) -> Dict[str, Any]:
        """调用 RTC API"""
        method = "POST"
        query_params = {"Action": action, "Version": version}
        query_string = '&'.join([f"{k}={v}" for k, v in query_params.items()])
        url = f"{self.endpoint}/?{query_string}"
        body_json = json.dumps(body, ensure_ascii=False)

        now = datetime.now(timezone.utc)
        amz_date = now.strftime('%Y%m%dT%H%M%SZ')
        headers = {
            'Content-Type': 'application/json',
            'Host': self.endpoint.replace('https://', ''),
            'X-Date': amz_date,
        }

        auth_headers = self._build_signature_v4(method, url, headers, body_json)
        headers.update(auth_headers)

        try:
            response = requests.post(url, headers=headers, data=body_json.encode('utf-8'), timeout=30)
            if response.status_code == 200:
                return response.json()
            else:
                return {"error": response.text, "status_code": response.status_code}
        except Exception as e:
            return {"error": str(e)}

    def generate_token(self, room_id: str, user_id: str, expire_time: int = 86400) -> str:
        """生成 RTC Token"""
        from rtc.token import generate_token
        return generate_token(self.app_id, self.app_key, room_id, user_id, expire_time)


class AccessToken:
    """AccessToken 生成器（从火山引擎示例代码提取）"""

    PRIVILEGE_EXPIRE_SECONDS = 3600
    MAX_TIMESTAMP = 1864000000

    def __init__(self, app_id: str, app_key: str, room_id: str, user_id: str):
        self.app_id = app_id
        self.app_key = app_key
        self.room_id = room_id
        self.user_id = user_id
        self.timestamp = int(time.time())
        self.privilege_expire_ts = self.timestamp + self.PRIVILEGE_EXPIRE_SECONDS

    def serialize(self) -> str:
        """序列化 Token"""
        m = hashlib.sha256()
        m.update((self.app_id + self.room_id + str(self.timestamp)).encode('utf-8'))
        signature = m.hexdigest()[:16]
        token = f"{self.app_id},{self.room_id},{self.user_id},{self.timestamp},{self.privilege_expire_ts},{signature}"
        return token


def generate_token(app_id: str, app_key: str, room_id: str, user_id: str, expire_time: int = 86400) -> str:
    """生成 Token（简单版本）"""
    timestamp = int(time.time())
    expire_ts = timestamp + expire_time

    m = hashlib.sha256()
    content = f"{app_id}{app_key}{room_id}{user_id}{str(timestamp)}"
    m.update(content.encode('utf-8'))
    signature = m.hexdigest()[:16]

    return f"{app_id}_{room_id}_{user_id}_{expire_ts}_{signature}"
