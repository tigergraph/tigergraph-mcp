# Authentication

tigergraph-mcp can sign in to TigerGraph in four ways. This page explains what each one is, how to get it, how to give it to the server, and which one wins when more than one is set.

## The four credentials

| Credential | What it is | How to get it | Env var | HTTP header | Use it when |
|---|---|---|---|---|---|
| **Username and password** | A TigerGraph database account. | Your TigerGraph admin creates it, or use the one you installed with. The defaults are `tigergraph` / `tigergraph`, which you should change on anything real. | `TG_USERNAME`, `TG_PASSWORD` | `X-TG-Username`, `X-TG-Password` | Local installs and quick tests. |
| **GSQL secret** | A long-lived key tied to one database user, created for programs to use instead of a password. | Create it for a user in GSQL or in the TigerGraph UI. See [Managing credentials: secrets](https://docs.tigergraph.com/tigergraph-server/current/user-access/managing-credentials#_secrets). | `TG_SECRET` | `X-TG-Secret` | TigerGraph Savanna, and any setup where you would rather not keep a password in a config file. |
| **API token** | A short-lived token for the REST endpoints, sent as `Authorization: Bearer <token>`. | Request one with a secret, or with a username and password. See [Request a token](https://docs.tigergraph.com/tigergraph-server/3.10/api/built-in-endpoints#_request_a_token). pyTigerGraph's `getToken()` does the same call. | `TG_API_TOKEN` | `X-TG-Api-Token` | You already have a token from another system, or you want the server to hold something that expires. |
| **JWT** | A signed token your own identity system issued, sent as `Authorization: Bearer <jwt>`. | From whatever issues your JWTs. | `TG_JWT_TOKEN` | `X-TG-Jwt-Token` | Your deployment is set up to accept JWTs from your own identity provider. |

A token cannot mint another token by itself. To get an API token you start from a secret or from a username and password, which is why those two do not go away even when you use tokens.

## Which one wins

If more than one is set, the server uses the first match in this order:

1. **JWT**
2. **API token**
3. **GSQL secret**
4. **Username and password**

A JWT or an API token makes the server ignore the username and password, and the secret. With a valid token and a wrong password, calls still succeed, because the password is never sent. A secret replaces the username and password in the same way.

This order comes from pyTigerGraph 2.0.5, which builds the request header as JWT, then API token, then Basic auth, and which treats a secret as the credential in place of the username and password. It also matches what was checked against a live TigerGraph 4.2.6 on Savanna for the secret, the API token and a wrong password (see [issue #20](https://github.com/tigergraph/tigergraph-mcp/issues/20)). JWT has not been tested against a live database.

## Which should I use?

- **Local TigerGraph, just trying things out:** username and password in a `.env` file.
- **TigerGraph Savanna:** a GSQL secret. You do not need a username or password. Set `TG_TGCLOUD=true`:

  ```bash
  TG_HOST=https://<your-workspace>.i.tgcloud.io
  TG_SECRET=<your-database-secret>
  TG_TGCLOUD=true
  TG_GRAPHNAME=MyGraph
  ```

- **A token you already have:** set `TG_API_TOKEN` (or `TG_JWT_TOKEN` if it is a JWT).
- **A shared server over HTTP where each person has their own account:** leave credentials out of the server's env file, so every caller must identify themselves, and have each caller send their own `X-TG-*` headers. See [Which connection a request gets](../README.md#which-connection-a-request-gets) and [Serving several users](../README.md#serving-several-users).

Whatever you pick, keep the value out of version control. A `.env` file is git-ignored in this repository.

## Checking what the server thinks it is using

`show_connection` reports an `auth_mode` of `token (JWT)`, `token (API)` or `password`. It has no value for a secret, so **with only a secret set it reports `password`** and `username: "tigergraph"`. That is a display quirk, not a sign that the secret is being ignored: the secret is still what is sent.

## What is never logged

Passwords, GSQL secrets, API tokens and JWTs are never written to the log, at any setting, and neither are tool arguments. See [Logging Tool Calls](../README.md#logging-tool-calls). Note that tokens and secrets show up as `user=-` in the optional caller-identity log, because they do not say which account is behind them.
