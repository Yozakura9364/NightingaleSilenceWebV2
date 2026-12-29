"""把 NSHome.conf 的两个 server 块改为共用 site-common.inc，可预览、可回滚。

只替换逐字匹配的片段，数量不符就拒绝，不做模糊修改，也不读取或输出回源校验值。
不会执行 nginx -t 或重载，这两步由操作者在确认后运行。

  python3 -I shared_rules.py plan  --conf <NSHome.conf>
  python3 -I shared_rules.py apply --conf <NSHome.conf> --state <目录>
  python3 -I shared_rules.py undo  --conf <NSHome.conf> --state <目录>
"""
import argparse
import difflib
import hashlib
from pathlib import Path

# 1Panel 会在指令行尾加一个空格，下面的片段照抄线上原文，不要顺手清掉。
INCLUDE = '    include /www/site-conf/site-common.inc;\n'

GLAMOUR = '''    location = /api/glamour {
        proxy_pass http://127.0.0.1:8767/api; 
        proxy_http_version 1.1; 
        proxy_set_header Host $host; 
        proxy_set_header X-Real-IP $remote_addr; 
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for; 
        proxy_set_header X-Forwarded-Proto $scheme; 
    }
    location ^~ /api/glamour/ {
        proxy_pass http://127.0.0.1:8767/api/; 
        proxy_http_version 1.1; 
        proxy_set_header Host $host; 
        proxy_set_header X-Real-IP $remote_addr; 
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for; 
        proxy_set_header X-Forwarded-Proto $scheme; 
    }
'''

HOUSING = '''    # Housing: only the public-safe placard projection.
    location = /api/housing/placard-details {
        limit_except GET { deny all; }
        proxy_pass http://127.0.0.1:8790;
        proxy_http_version 1.1;
        proxy_connect_timeout 2s;
        proxy_read_timeout 12s;
        proxy_pass_request_headers off;
        proxy_pass_request_body off;
        proxy_set_header Host $host;
        proxy_set_header Content-Length "";
        proxy_hide_header Access-Control-Allow-Origin;
        add_header Strict-Transport-Security "max-age=31536000" always;
        add_header Link '<https://house.ffxiv.cyou/>; rel="via"' always;
    }
    location ^~ /api/housing/ {
        return 404;
    }
'''

# www 块的源站证书已于 2026-10-12 过期。根域名块的证书同钥、同域名列表，有效至 2027-02-09。
OLD_CERT = '    ssl_certificate /www/sites/NSHome/ssl/fullchain.pem; \n'
NEW_CERT = '    ssl_certificate /www/.fr-private-ipc/spa-full/root-chain-4.pem; \n'

# (旧片段, 新片段, 必须出现的次数)
EDITS = ((GLAMOUR, INCLUDE, 2), (HOUSING, '', 1), (OLD_CERT, NEW_CERT, 1))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def rewrite(text):
    if INCLUDE in text:
        raise SystemExit('已经是共用规则，未修改')
    for old, new, count in EDITS:
        found = text.count(old)
        if found != count:
            raise SystemExit(f'片段应出现 {count} 次，实际 {found} 次，未修改：{old.splitlines()[0].strip()}')
        text = text.replace(old, new)
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('plan', 'apply', 'undo'))
    parser.add_argument('--conf', type=Path, required=True)
    parser.add_argument('--state', type=Path)
    args = parser.parse_args()
    if args.command != 'plan' and not args.state:
        parser.error('apply 和 undo 需要 --state')
    before = args.conf.read_bytes()

    if args.command == 'undo':
        original = (args.state / 'NSHome.conf.before').read_bytes()
        if digest(before) != (args.state / 'after.sha256').read_text().strip():
            raise SystemExit('上线后配置又被改过，整份还原会丢掉那次修改，未回滚')
        args.conf.write_bytes(original)  # 原地写入，保留属主、权限和挂载。
        print(f'已还原 {digest(original)}')
        return

    after = rewrite(before.decode('utf-8')).encode('utf-8')
    if args.command == 'plan':
        print(''.join(difflib.unified_diff(before.decode('utf-8').splitlines(True),
                                           after.decode('utf-8').splitlines(True), 'before', 'after')))
        return
    args.state.mkdir(mode=0o700, parents=True, exist_ok=True)
    backup = args.state / 'NSHome.conf.before'
    if backup.exists():
        raise SystemExit(f'{backup} 已存在，换一个空目录')
    backup.write_bytes(before)
    (args.state / 'after.sha256').write_text(digest(after))
    args.conf.write_bytes(after)
    print(f'{digest(before)} -> {digest(after)}')


if __name__ == '__main__':
    main()
