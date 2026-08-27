import socket
import struct

HOST = "127.0.0.1"
PORT = 5300

#! Our own tiny "DNS database": domain name -> IP address

RECORDS = {
    "example.com":'93.184.216.34',
    "test.local":'127.0.0.1'
}

def parse_header(data):
    # The header is always the first 12 bytes.
    # struct.unpack lets us read raw bytes as specific types in one go.
    # ">6H" means: big-endian ('>'), 6 unsigned shorts ('H' = 2 bytes each) = 12 bytes total
    header_fields = struct.unpack(">6H", data[:12])
    query_id, flags, qdcount, ancount, nscount, arcount = header_fields

    return {
        "id": query_id,
        "flags": flags,
        "qdcount": qdcount,
        "ancount": ancount,
        "nscount": nscount,
        "arcount": arcount,
    }


def parse_question(data, offset=12):
    # The question section starts right after the 12-byte header.
    # Domain names use length-prefixed labels, e.g. [7]example[3]com[0]
    labels = []
    while True:
        length = data[offset]  # first byte tells us how many characters follow

        if length == 0:
            offset += 1  # move past the null terminator
            break

        offset += 1
        label = data[offset:offset + length].decode("ascii")
        labels.append(label)
        offset += length

    domain_name = ".".join(labels)

    # Right after the name comes QTYPE (2 bytes) and QCLASS (2 bytes)
    qtype, qclass = struct.unpack(">HH", data[offset:offset + 4])
    offset += 4

    return {
        "domain_name": domain_name,
        "qtype": qtype,
        "qclass": qclass,
    }, offset


def encode_domain(domain_name):
    
    parts = domain_name.split(".")
    encoded = b""
    for part in parts:
        encoded += bytes([len(part)]) + part.encode("asii")
    
    encoded += b"\x00"
    return encoded

def main():
    # AF_INET = IPv4, SOCK_DGRAM = UDP (unlike TCP used in web servers)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((HOST, PORT))
    print(f"[+] DNS server listening on {HOST}:{PORT}...")

    while True:
        # recvfrom() is used for UDP since it's connectionless
        # it returns both the data and the sender's address
        data, addr = sock.recvfrom(512)  # 512 bytes = classic max DNS UDP packet size

        print(f"\n[+] Query received from {addr}, total {len(data)} bytes")
        print(f"[+] Raw bytes (hex): {data.hex()}")

        header = parse_header(data)
        question, _ = parse_question(data)

        print(f"[+] Parsed header: {header}")
        print(f"[+] Parsed question: {question}")

        # No reply sent yet - that's the next step


if __name__ == "__main__":
    main()