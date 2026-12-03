# -*- coding: utf-8 -*-
"""proto_shim -- 直连套件协议时代适配的共享原语（REQ-TEST-BASELINE-001 批次三）。

三件套（各套件按需取用，避免每套复制粘贴）：
* next_cid()            唯一 32hex clientId（AUTH-CONNECTION-001）：空 cid 的验证码 Redis
                        键前缀落到连接号，跨运行冷却/过期串扰；每请求唯一 cid 解耦。
* code_of(packet)       响应包 caData[0,4) 标准码（PROTO-CODE-001：0=成功，负数=领域失败）。
                        兼容两种包形态：单包元组 (ty, caData, caMsg) 或 None。
* FC_HIT_OFFSET/FC_NEXT_OFFSET  98 响应 hit/miss 续传起点的现行偏移（标准码顺延后 [4]/[32]）。

夹具账号密码链（REQ-PWD-PLAIN-001）：服务端按 md5(md5(所发值)+salt) 校验——套件以 md5-hex
自注册即自洽；存量旧链账号用 reset_pwd_chain(name) 一次性重置（只动 pwd 列）。
"""

import hashlib
import struct
import time

_CID = [0]
FC_HIT_OFFSET = 4     # FASTCHECK_RESP_HIT_OFFSET（PROTO-CODE-001 后标准码占 [0,4)）
FC_NEXT_OFFSET = 32   # FASTCHECK_RESP_NEXT_OFFSET（原 24 已随标准码顺延）


def next_cid():
    _CID[0] = (_CID[0] + 1) & 0xF
    return "%032x" % (int(time.time() * 1000) * 16 + _CID[0])


def code_of(packet):
    """单包元组 (ty, caData, caMsg) 的标准码；None 或不可解析返回 None。"""
    if packet is None:
        return None
    try:
        return struct.unpack("<i", packet[1][:4])[0]
    except (struct.error, IndexError, TypeError):
        return None


def fc_hit(packet):
    return bool(packet[1][FC_HIT_OFFSET]) if packet else False


def reset_pwd_chain(name, pwd="123456", cfg_path=None):
    """把存量夹具账号的 pwd 一次性重置到现行链（服务端会对所发值再做一次 md5）。

    所发值按各套件 creds() 的形态：md5-hex。此处直接按服务端口径写库：
    stored = md5(md5(md5(pwd)+salt) ... 即 md5(md5(所发值)+salt) 的所发值=md5(pwd)。
    只 UPDATE pwd 列，不动其它数据。
    """
    import pymysql
    if cfg_path is None:
        from pathlib import Path
        cfg_path = Path(__file__).resolve().parents[2] / 'Server' / 'connect.config'
    lines = open(cfg_path, encoding='utf-8').read().splitlines()
    conn = pymysql.connect(host=lines[3] or '127.0.0.1', port=int(lines[4]), user=lines[6],
                           password=lines[7], database=lines[5], autocommit=True)
    cur = conn.cursor()
    sent = hashlib.md5(pwd.encode()).hexdigest()          # 套件 creds() 所发值 V
    cur.execute("UPDATE user_info SET pwd=MD5(CONCAT(MD5(%s), salt)) WHERE name=%s",
                (sent, name))
    n = cur.rowcount
    conn.close()
    return n
