class TCPConnection:
    def __init__(self):
        self.state = "CLOSED"

    def connect(self):
        if self.state == "CLOSED":
            self.state = "SYN-SENT"
            print("Client: Sending SYN")

    def receive_syn(self):
        if self.state == "LISTEN":
            self.state = "SYN-RECEIVED"
            print("Server: Received SYN, sending SYN-ACK")

    def receive_syn_ack(self):
        if self.state == "SYN-SENT":
            print("Client: Received SYN-ACK, sending ACK")
            self.state = "ESTABLISHED"

    def receive_ack(self):
        if self.state == "SYN-RECEIVED":
            self.state = "ESTABLISHED"
            print("Server: Received ACK")

    def close(self):
        if self.state == "ESTABLISHED":
            self.state = "FIN-WAIT-1"
            print("Sending FIN")

    def receive_fin_ack(self):
        if self.state == "FIN-WAIT-1":
            self.state = "FIN-WAIT-2"
            print("Received ACK for FIN")

    def receive_fin(self):
        if self.state == "ESTABLISHED":
            self.state = "CLOSE-WAIT"
            print("Received FIN")

    def send_fin(self):
        if self.state == "CLOSE-WAIT":
            self.state = "LAST-ACK"
            print("Sending FIN")

    def receive_final_ack(self):
        if self.state == "LAST-ACK":
            self.state = "CLOSED"
            print("Connection closed")

    def time_wait(self):
        if self.state == "FIN-WAIT-2":
            self.state = "TIME-WAIT"
            print("Entering TIME-WAIT")

    def finish_time_wait(self):
        if self.state == "TIME-WAIT":
            self.state = "CLOSED"
            print("Connection completely closed")


client = TCPConnection()
server = TCPConnection()
server.state = "LISTEN"

print("\n--- TCP Three-Way Handshake ---")

client.connect()
server.receive_syn()
client.receive_syn_ack()
server.receive_ack()

print("Client State:", client.state)
print("Server State:", server.state)

print("\n--- TCP Connection Termination ---")

client.close()
client.receive_fin_ack()
server.receive_fin()
server.send_fin()
client.time_wait()
client.finish_time_wait()
server.receive_final_ack()

print("Client State:", client.state)
print("Server State:", server.state)
