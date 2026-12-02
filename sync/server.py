import socket
import threading

import constants

SERVER = socket.gethostbyname(socket.gethostname())
ADDR = (SERVER, constants.PORT)

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind(ADDR)

def handle_client(conn, addr):
    pass

def start():
    server.listen()
    print(f"[LISTENING] server listening on {ADDR}")

    while True:
        conn, addr = server.accept()
        thread = threading.Thread(target=handle_client, args=(conn, addr))
        thread.start()
        print(f"[CONNECTED] client ({conn}, {addr}) connected to the server {ADDR}")
        print(f"[ACTIVE CONNECTIONS] {threading.active_count} connections")

print(f"[STARTING] server starting on {ADDR}...")
start()