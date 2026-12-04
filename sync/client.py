import socket
import sys

import constants

# ython client_1.py [server_ip]
TARGET_IP = sys.argv[1] if len(sys.argv) > 1 else constants.SERVER

client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client.connect((TARGET_IP, constants.PORT))

def recv_exact(size):
    data = b""
    while len(data) < size:
        chunk = client.recv(size - len(data))
        if not chunk:
            return None
        data += chunk
    return data.decode(constants.FORMAT)

def recv():
    header = recv_exact(constants.HEADER)
    if header is None:
        return None
    return recv_exact(int(header))

def send(msg):
    message = msg.encode(constants.FORMAT)
    message_length = len(message)
    send_length = str(message_length).encode(constants.FORMAT)
    send_length += b' ' * (constants.HEADER - len(send_length))
    client.send(send_length)
    client.send(message)

print(f"[REPLY] {recv()}")

send("Hello Server!")
send("How are you?")
send(constants.DISCONNECT_MESSAGE)

client.close()