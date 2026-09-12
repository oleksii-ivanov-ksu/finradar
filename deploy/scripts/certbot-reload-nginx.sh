#!/bin/sh
# certbot deploy hook: pick up renewed certificates
systemctl reload nginx
