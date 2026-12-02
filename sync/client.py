import socket

import constants

client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client.connect(constants.ADDR)

def send(msg):
    message = msg.encode(constants.FORMAT)
    message_length = len(message)
    send_length = str(message_length).encode(constants.FORMAT)
    send_length += b' ' * (constants.HEADER - len(send_length))
    client.send(send_length)
    client.send(message)

send("Hello Server!")
send("How are you?")
send(constants.DISCONNECT_MESSAGE)

client.close()