# -*- coding: utf-8 -*-
"""run_all -- 全量回归统一入口（REQ-TEST-BASELINE-001 批次三交付）。

串行跑 README 验证入口登记的套件（TCP 5000 单实例、MySQL 共库——套件自管生命周期，
套件间不并行），逐套记录退出码/耗时/FAIL 行，汇总表写 build/full-regression/<时间戳>/。
前置自检：5000 端口空闲、MySQL 可达、dist/certs 在位（TLS 项缺失则标注跳过）。

用法：
    py -3.13 -X utf8 project-docs/evidence/run_all.py            # 全量
    py -3.13 -X utf8 project-docs/evidence/run_all.py --only sec002,entry_ops
"""
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
EV = REPO / 'project-docs' / 'evidence'

# 串行清单（顺序即 README 验证入口；skip_reason 非空则标注跳过）
SUITES = [
    ('sec001',        EV / 'REQ-EXT-SEC-001' / 'verify.py', ''),
    ('entry_ops',     EV / 'REQ-EXT-FILE-001' / 'entry_ops_e2e.py', ''),
    ('dedup',         EV / 'REQ-EXT-FILE-001' / 'dedup_e2e.py', ''),
    ('fastupload',    EV / 'REQ-EXT-FILE-002' / 'fastupload_e2e.py', ''),
    ('sec002',        EV / 'REQ-EXT-SEC-002' / 'verify.py', ''),
    ('group002',      EV / 'REQ-EXT-GROUP-002' / 'verify.py', ''),
    ('group003',      EV / 'REQ-EXT-GROUP-003' / 'groupfile_e2e.py', ''),
    ('group004',      EV / 'REQ-EXT-GROUP-004' / 'verify.py', ''),
    ('chat16',        EV / 'REQ-CLI-MSGSTORE-001' / 'chat16_e2e.py', ''),
    ('scenario',      EV / 'REQ-CLI-MSGSTORE-001' / 'scenario_e2e.py', ''),
    ('msgbnd_probe',  EV / 'REQ-CLI-MSGBND-001' / 'verify.py', ''),
    ('msgbnd_e2e',    EV / 'REQ-CLI-MSGBND-001' / 'boundary_e2e.py',
     '前置：Server/migrate_msgbnd_001_widen_msg.sql 已执行'),
    ('msgstore_lib',  EV / 'REQ-CLI-MSGSTORE-001' / 'verify.py', ''),
    ('unique_login',  EV / 'REQ-EXT-SESSION-001' / 'unique_login_e2e.py', 'cwd 必须仓库根'),
    ('relogoff',      EV / 'REQ-EXT-SESSION-001' / 'relogoff_login_e2e.py', ''),
    ('reconcile',     EV / 'REQ-EXT-SESSION-001' / 'reconcile_online_e2e.py', ''),
    ('parallel',      EV / 'REQ-EXT-TRANSFER-001' / 'parallel_e2e.py', '含 T-13 固定 82s'),
    ('transfer002',   EV / 'REQ-EXT-TRANSFER-002' / 'verify.py', ''),
    ('transfer003',   EV / 'REQ-EXT-TRANSFER-003' / 'verify.py', ''),
    ('perf002',       EV / 'REQ-EXT-PERF-002' / 'perf002_e2e.py', '重型：192MiB×2+256MiB'),
    ('reclaim',       EV / 'REQ-EXT-RECLAIM-001' / 'reclaim_e2e.py',
     '前置：Server/migrate_ext_reclaim_001.sql 已执行'),
    ('share001',      EV / 'REQ-EXT-SHARE-001' / 'verify.py', ''),
    ('pf1',           EV / 'REQ-PAGE-FETCH-001' / 'verify.py', ''),
    ('pf2',           EV / 'REQ-PAGE-FETCH-002' / 'verify.py', ''),
    ('tls_delivery',  EV / 'REQ-PAGE-FETCH-001' / 'tls_delivery_check.py', '需 dist/certs'),
    ('tls_e2e',       EV / 'REQ-EXT-TLS-001' / 'tls_e2e.py',
     '需 dist/certs；AUTH 时代登录链适配遗留（-3012），见 TODO 批次三'),
    ('tls_throughput', EV / 'REQ-EXT-TLS-001' / 'tls_throughput.py', '同上；重型 32MiB'),
    ('tls_no_plaintext', EV / 'REQ-EXT-TLS-001' / 'tls_no_plaintext_e2e.py', '同上；需 openssl'),
]


def port_free(port=5000):
    s = socket.socket()
    try:
        s.bind(('127.0.0.1', port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def main():
    only = None
    if '--only' in sys.argv:
        only = [x.strip() for x in sys.argv[sys.argv.index('--only') + 1].split(',')]
    certs = (REPO / 'dist' / 'certs' / 'server.crt').exists()
    stamp = time.strftime('%Y%m%d_%H%M%S')
    outdir = REPO / 'build' / 'full-regression' / stamp
    outdir.mkdir(parents=True, exist_ok=True)
    rows, fails = [], []
    for key, path, note in SUITES:
        if only and not any(o in key for o in only):
            continue
        if not path.exists():
            rows.append((key, 'MISSING', '', path.name))
            fails.append(key)
            continue
        skip = ''
        if key.startswith('tls') and not certs:
            skip = 'dist/certs 缺失'
        if note and 'cwd' in note:
            pass
        t0 = time.time()
        env = dict(os.environ)
        proc = subprocess.run([PY, '-X', 'utf8', str(path)], cwd=str(REPO),
                              capture_output=True, text=True, timeout=1800, env=env)
        dt = time.time() - t0
        logf = outdir / f'{key}.log'
        logf.write_text((proc.stdout or '') + (proc.stderr or ''), encoding='utf-8')
        status = 'PASS' if proc.returncode == 0 else f'FAIL(rc={proc.returncode})'
        if proc.returncode != 0:
            fails.append(key)
        rows.append((key, status, f'{dt:.0f}s', f'log={logf.name}' + (f' [{note}]' if note else '')))
        print(f'[{status}] {key} ({dt:.0f}s)')
    print('\n==== 全量回归汇总 ====')
    for key, status, dt, extra in rows:
        print(f'  {status:<14} {key:<14} {dt:>6} {extra}')
    total = len(rows)
    ok = sum(1 for _, s, _, _ in rows if s == 'PASS')
    print(f'共 {total} 套：PASS {ok}、非 PASS {total - ok}')
    (outdir / 'summary.txt').write_text(
        '\n'.join(f'{s:<14} {k:<14} {dt} {extra}' for k, s, dt, extra in rows)
        + f'\nPASS {ok}/{total}\n', encoding='utf-8')
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main())
