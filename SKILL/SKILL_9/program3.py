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

        print("Next Expected Sequence Number:", self.expected_seq)
        print("Current Reassembled Data:", repr(self.received_data))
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

print("Original Message:", message)
print("\n--- Out-of-Order Transmission ---")

arrival_order = [0, 2, 3, 1]

for index in arrival_order:
    seq, data = segments[index]
    receiver.receive_segment(seq, data)

print("\n--- Final Result ---")
print("Reassembled Message:", receiver.received_data)
print("Expected Final ACK:", receiver.expected_seq)
