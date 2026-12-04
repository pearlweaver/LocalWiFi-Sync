import os
import socket
import sys
import threading

import constants

# python3 server.py [bind_address] [server_lan_ip]
BIND = sys.argv[1] if len(sys.argv) > 1 else constants.SERVER
SERVER_IP = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("SERVER_IP", constants.SERVER)

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind((BIND, constants.PORT))

def label_for(client_ip):
    if client_ip == "127.0.0.1" or client_ip == SERVER_IP:
        return "LOCAL"
    return "REMOTE"

def recv_exact(conn, size):
    data = b""
    while len(data) < size:
        chunk = conn.recv(size - len(data))
        if not chunk:
            return None
        data += chunk
    return data.decode(constants.FORMAT)

def send(conn, msg):
    message = msg.encode(constants.FORMAT)
    send_length = str(len(message)).encode(constants.FORMAT)
    send_length += b' ' * (constants.HEADER - len(send_length))
    conn.send(send_length)
    conn.send(message)

def handle_client(conn, addr):
    print(f"[NEW CONNECTION] {addr} connected.")
    send(conn, label_for(addr[0]))
    connected = True

    while connected:
        msg_header = recv_exact(conn, constants.HEADER)

        if msg_header:
            msg_length = int(msg_header)
            msg = recv_exact(conn, msg_length)

            if msg == constants.DISCONNECT_MESSAGE:
                connected = False
                print(f"[DISCONNECTED] client {addr[0]}:{addr[1]} disconnected.")
            else:
                print(f"[{addr[0]}:{addr[1]}] {msg}")
        else:
            connected = False

    conn.close()

def start():
    server.listen()
    print(f"[LISTENING] server listening on {(BIND, constants.PORT)}.")

    while True:
        conn, addr = server.accept()
        thread = threading.Thread(target=handle_client, args=(conn, addr))
        thread.start()
        print(f"[CONNECTED] client {addr} connected to the server {(BIND, constants.PORT)}")
        print(f"[ACTIVE CONNECTIONS] {threading.active_count() - 1} connections")

print(f"[STARTING] server starting on {(BIND, constants.PORT)}...")
start()