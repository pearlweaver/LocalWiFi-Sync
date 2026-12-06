# Phase 1 Report

**Project Name:** LocalWiFi-Sync
**Member 1:** Gohar Umer Sharif BSAI25001
**Member 2:** Muhammad Saad BSAI25020

Laptop (server) ip: `192.168.1.5`. Second machine (client) ip: `192.168.1.19`. Both on the same Wi-Fi.

## 1. Socket tests

| Test | Server binds to | Client connects to | Client runs on | Observed result |
|---|---|---|---|---|
| 1 | `127.0.0.1` | `127.0.0.1` | same PC | Connected, `LOCAL`, client IP `127.0.0.1` |
| 2 | `127.0.0.1` | `192.168.1.5` | second PC | Connection refused (`WinError 10061`) |
| 3 | `0.0.0.0` | `192.168.1.5` | same PC | Connected, `LOCAL`, client IP `192.168.1.5` |
| 4 | `0.0.0.0` | `192.168.1.5` | second PC | Connected, `REMOTE`, client IP `192.168.1.19` |

### Test 1: server `127.0.0.1`, client `127.0.0.1` (same PC)

![Socket Test 1](assets/phase1/02-socket-test1.png)

### Test 2: server `127.0.0.1`, client to LAN IP (second PC)

![Socket Test 2 server](assets/phase1/12a-socket-test2-server.png)
![Socket Test 2 Windows](assets/phase1/12b-socket-test2-windows.png)

### Test 3: server `0.0.0.0`, client to LAN IP (same PC)

![Socket Test 3](assets/phase1/04-socket-test3.png)

### Test 4: server `0.0.0.0`, client to LAN IP (second PC)

![Socket Test 4 server](assets/phase1/11a-socket-test4-server.png)
![Socket Test 4 Windows](assets/phase1/11b-socket-test4-windows.png)

## 2. Connections (`ss -tnp`)

Socket connection (`192.168.1.19:63615` ↔ `192.168.1.5:9000`):

![ss socket](assets/phase1/16a-ss-remote-laptop.png)

Backend-to-database connection (`127.0.0.1` ↔ `127.0.0.1:55432`):

![ss backend db](assets/phase1/08-health-db.png)

## 3. `whoami`

From the laptop (`local`):

![whoami local](assets/phase1/05-whoami-local.png)

From the Windows PC (`remote`):

![whoami remote](assets/phase1/14b-whoami-remote-windows.png)

## 4. Database link

`/health` with `database: true`, then `false` after stopping PostgreSQL:

![health db](assets/phase1/08-health-db.png)

Port 5432 from the Windows PC (`TcpTestSucceeded : False`):

![db port remote](assets/phase1/15-db-port-remote-windows.png)

## 5. REST API

Status codes `200`, `201`, `400`, `401`, `403`:

![api status](assets/phase1/09-api-status.png)

## 6. JWT

![jwt](assets/phase1/10-jwt-encryption.png)

- Cookie flags: `HttpOnly; Max-Age=1200; Path=/; SameSite=strict` (no `Secure` while running on plain HTTP).
- Decoded header: `{"alg": "HS256", "typ": "JWT"}`. Claims: `{"sub": "1", "iat": ..., "exp": ...}`, lifetime 20 minutes.
- **Signed is not encrypted:** the header and claims can be decoded by anyone without the secret; the signature only proves the token was not modified, it does not hide its contents.

## 7. Encryption

Same screenshot as the JWT section: the `users` row shows the bcrypt hash (`$2b$12$...`) and the Fernet ciphertext for the phone, the `records` row shows the encrypted phone, and the API response for that record returns the decrypted `+15551234567`.

![encryption](assets/phase1/10-jwt-encryption.png)

## 8. Answers to the questions

1. **What is a socket? Which four values identify one TCP connection?**
   A socket is one endpoint of a network connection: an IP address plus a port. A TCP connection is identified by the 4-tuple (client IP, client port, server IP, server port), e.g. `192.168.1.19:63615 ↔ 192.168.1.5:9000`.

2. **Listening socket vs connected socket?**
   The listening socket is created by `socket()`, `bind()` and `listen()`; it never exchanges data. `accept()` waits for a client and returns a *new* connected socket tied to that client's 4-tuple, and `recv()`/`send()` happen on the connected socket. One server can therefore serve several clients.

3. **Why does the server see `127.0.0.1` in Test 1 but the LAN IP in Test 3?**
   The source address is chosen by the route to the destination. In Test 1 the destination is loopback, so the source is `127.0.0.1`. In Test 3 the destination is `192.168.1.5`, so the kernel uses the LAN interface and its address as the source. Both are `LOCAL` because the server treats loopback and its own IP as local.

4. **Why was Test 2 refused? What does binding to `127.0.0.1` versus `0.0.0.0` mean?**
   With the server bound to `127.0.0.1`, the kernel only accepts connections addressed to loopback. A SYN sent to `192.168.1.5:9000` finds no listener on that address, so the kernel replies with RST and the client gets "connection refused". Binding `0.0.0.0` means "listen on every interface", so other PCs can reach the server.

5. **Why should the database accept connections only from `127.0.0.1`?**
   Only the backend on the same host needs it. Restricting it to loopback keeps other devices on the Wi-Fi from reaching the database port at all, so the data and credentials are not exposed to the network. Local access still requires PostgreSQL authentication.
