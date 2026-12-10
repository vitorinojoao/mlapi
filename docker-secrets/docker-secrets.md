## Docker Secrets in Linux

You can execute the automated shell script:

```bash
    chmod +x generate-secrets.sh && ./generate-secrets.sh
```

## Docker Secrets in Windows

You can install 'openssl' and manually generate each secret:

```bash
    openssl rand -hex 32 > app_secret_key
```

```bash
    openssl rand -hex 32 > app_password_salt
```

```bash
    openssl rand -hex 32 > db_auth_password
```

```bash
    openssl rand -hex 32 > db_data_password
```

```bash
    openssl rand -hex 32 > cache_password
```
