# Program 1: TCP State Machine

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


# Program 2: TCP Sequence Number Handling

def generate_segments(message, initial_seq, segment_size):
    segments = []

    for i in range(0, len(message), segment_size):
        data = message[i:i + segment_size]
        seq = initial_seq + i

        segments.append({
            "seq": seq,
            "data": data
        })

    return segments


message = "COMPUTER NETWORK"
initial_seq = 1000
segment_size = 4

segments = generate_segments(message, initial_seq, segment_size)

print("\nTCP Sequence Number Handling\n")

for segment in segments:
    print("Sequence Number:", segment["seq"])
    print("Data:", repr(segment["data"]))
    print("Next Expected ACK:",
          segment["seq"] + len(segment["data"]))
    print()

print("Final ACK Number:", initial_seq + len(message))


# Program 3: TCP Out-of-Order Segment Reassembler

class TCPReassembler:
    def __init__(self, initial_seq):
        self.expected_seq = initial_seq
        self.buffer = {}
        self.received_data = ""

    def receive_segment(self, seq, data):
        print("\nReceived Segment:")
        print("Sequence Number:", seq)
        print("Data:", repr(data))

        for i, char in enumerate(data):
            position = seq + i

            if position >= self.expected_seq:
                if position not in self.buffer:
                    self.buffer[position] = char

        while self.expected_seq in self.buffer:
            char = self.buffer.pop(self.expected_seq)
            self.received_data += char
            self.expected_seq += 1

        print("Next Expected Sequence Number:",
              self.expected_seq)
        print("Current Reassembled Data:",
              repr(self.received_data))
        print("ACK Number:", self.expected_seq)


message = "COMPUTER NETWORK"
initial_seq = 1000
segment_size = 4

segments = []

for i in range(0, len(message), segment_size):
    segments.append(
        (initial_seq + i, message[i:i + segment_size])
    )

receiver = TCPReassembler(initial_seq)

print("\nOriginal Message:", message)

arrival_order = [0, 2, 3, 1]

print("\n--- Out-of-Order Transmission ---")

for index in arrival_order:
    seq, data = segments[index]
    receiver.receive_segment(seq, data)

print("\n--- Final Result ---")
print("Reassembled Message:", receiver.received_data)
print("Expected Final ACK:", receiver.expected_seq)
