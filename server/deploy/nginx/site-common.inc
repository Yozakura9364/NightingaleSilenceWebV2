# 根域名与 www 共用的接口和静态 JSON 规则。两个 HTTPS server 块各 include 一次。
# 部署位置：/www/wwwroot/NightingaleSilenceWeb/site-conf/site-common.inc（容器内 /www/site-conf/）。
# 不能放进 conf.d/，那里的文件会被当成独立配置加载。
# 新增或修改 /api/ 规则只改这里，不要再单独写进某一个 server 块。
# 上线、核对、回滚见 docs/ai/DEPLOYMENT_CHECKLIST.md「两个域名共用规则」。

# ── 接口 ─────────────────────────────────────────────────────────────────
location = /api/glamour {
    proxy_pass http://127.0.0.1:8767/api;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    error_page 502 504 = @api_unavailable;
}
location ^~ /api/glamour/ {
    proxy_pass http://127.0.0.1:8767/api/;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    error_page 502 504 = @api_unavailable;
    gzip on;
    gzip_vary on;
    gzip_proxied any;
    gzip_min_length 1024;
    gzip_comp_level 5;
    gzip_types application/json;
}

# 房屋只开放公开安全的门牌与在售名单，其他房屋路由一律 404。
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
    error_page 502 504 = @api_unavailable;
    gzip on;
    gzip_vary on;
    gzip_proxied any;
    gzip_min_length 1024;
    gzip_comp_level 5;
    gzip_types application/json;
}

# 未登记的接口返回 JSON 404，不再落到 index.html。
# 更长的 /api/fitting-room/ 规则和服务器级改写都先于这里生效。
location = /api {
    types { }
    default_type application/json;
    add_header Cache-Control "no-store" always;
    add_header Strict-Transport-Security "max-age=31536000" always;
    return 404 '{"error":"not found"}';
}
location ^~ /api/ {
    types { }
    default_type application/json;
    add_header Cache-Control "no-store" always;
    add_header Strict-Transport-Security "max-age=31536000" always;
    return 404 '{"error":"not found"}';
}
# 只接管 Nginx 自己产生的 502/504。后端返回的错误码和正文原样透传。
location @api_unavailable {
    types { }
    default_type application/json;
    add_header Cache-Control "no-store" always;
    add_header Strict-Transport-Security "max-age=31536000" always;
    return 503 '{"error":"service unavailable"}';
}

# ── 静态 JSON ────────────────────────────────────────────────────────────
# EdgeOne 只压缩和缓存带可缓存响应头的 JSON，所以 expires 与 gzip 都需要。
# 用 expires 而不是 add_header，避免 server 级的 HSTS 在此处失效。
# 更高优先级、不受影响的规则：/data/fashion-check/、/data/glamour/、
# /data/runtime/ffxiv/community-events.json。
location ~ "^/(?:data|gear-coffer/data)/.+\.json$" {
    try_files $uri =404;
    expires 5m;
    gzip on;
    gzip_vary on;
    gzip_proxied any;
    gzip_min_length 1024;
    gzip_comp_level 5;
    gzip_types application/json;
}
