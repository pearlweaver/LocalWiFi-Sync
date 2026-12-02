import socket
import threading

import constants

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind(constants.ADDR)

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
                print(f"[DISCONNECTED] client {addr[0]}:{addr[1]} disconnected.")
            else:
                print(f"[{addr[0]}:{addr[1]}] {msg}")

def start():
    server.listen()
    print(f"[LISTENING] server listening on {constants.ADDR}.")

    while True:
        conn, addr = server.accept()
        thread = threading.Thread(target=handle_client, args=(conn, addr))
        thread.start()
        print(f"[CONNECTED] client {addr} connected to the server {constants.ADDR}")
        print(f"[ACTIVE CONNECTIONS] {threading.active_count() - 1} connections")

print(f"[STARTING] server starting on {constants.ADDR}...")
start()