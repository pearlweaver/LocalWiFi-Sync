import socket
import threading

import constants

SERVER = socket.gethostbyname(socket.gethostname())
ADDR = (SERVER, constants.PORT)

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind(ADDR)

def handle_client(conn, addr):
    print(f"[NEW CONNECTION] {addr} connected.")
    connected = True

    while connected:
        msg_header = conn.recv(constants.HEADER).decode(constants.FORMAT)
        
        if msg_header:
            msg_length = int(msg_header)
            msg = conn.recv(msg_length).decode(constants.FORMAT)

            if msg == constants.DISCONNECT_MESSAGE:
                connected = False
                print(f"[DISCONNECTED] client {addr} disconnected.")
            else:
                print(f"[{addr}] {msg}")

def start():
    server.listen()
    print(f"[LISTENING] server listening on {ADDR}.")

    while True:
        conn, addr = server.accept()
        thread = threading.Thread(target=handle_client, args=(conn, addr))
        thread.start()
        print(f"[CONNECTED] client {addr} connected to the server {ADDR}")
        print(f"[ACTIVE CONNECTIONS] {threading.active_count() - 1} connections")

print(f"[STARTING] server starting on {ADDR}...")
start()