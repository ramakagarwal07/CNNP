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

print("TCP Sequence Number Handling\n")

for segment in segments:
    print("Sequence Number:", segment["seq"])
    print("Data:", repr(segment["data"]))
    print("Next Expected ACK:",
          segment["seq"] + len(segment["data"]))
    print()

print("Final ACK Number:", initial_seq + len(message))
