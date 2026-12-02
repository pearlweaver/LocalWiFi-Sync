import socket

import constants

SERVER = "127.0.0.2"
ADDR = (SERVER, constants.PORT)

client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client.connect(ADDR)

def send(msg):
    message = msg.encode(constants.FORMAT)
    message_length = len(message)
    send_length = str(message_length).encode(constants.FORMAT)
    send_length += b' ' * (constants.HEADER - len(send_length))
    client.send(send_length)
    client.send(message)

send("Hello Server!")
send("How are you?")
send("!DISCONNECT")