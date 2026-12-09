#!/bin/sh
set -eu
umask 077

: "${ARG_CACHE_PORT:?ARG_CACHE_PORT is required}"
: "${ARG_CACHE_PASSWORD_FILE:?ARG_CACHE_PASSWORD_FILE is required}"

if [ ! -r "${ARG_CACHE_PASSWORD_FILE}" ]; then
    echo "Redis cache password secret is missing or unreadable" >&2
    exit 1
fi

cache_password="$(cat "${ARG_CACHE_PASSWORD_FILE}" | tr -d '\r\n')"

if [ -z "$cache_password" ] || printf '%s' "$cache_password" | grep -q '[[:space:]]'; then
    echo "Redis cache password must be non-empty and contain no whitespace" >&2
    exit 1
fi

ARG_CACHE_PASSWORD="$cache_password" \
envsubst '${ARG_CACHE_PORT},${ARG_CACHE_PASSWORD}' \
    < /usr/local/etc/redis-templates/redis.conf.template \
    > /usr/local/etc/redis/redis.conf

exec /usr/local/bin/docker-entrypoint.sh "$@"
