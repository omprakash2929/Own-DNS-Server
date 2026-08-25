import socket

# This is a real DNS query packet asking for the A record of "example.com"
# Hardcoded here for testing purposes; we'll learn to build this dynamically later

QUERY = bytes.fromhex(
    "aaaa"      # ID (random identifier, "aaaa" chosen so it's easy to spot)
    "0100"      # Flags: standard query, recursion desired
    "0001"      # QDCOUNT = 1 (one question)
    "0000"      # ANCOUNT = 0
    "0000"      # NSCOUNT = 0
    "0000"      # ARCOUNT = 0
    "076578616d706c6503636f6d00"  # QNAME: "example" + "com" (length-prefixed labels)
    "0001"      # QTYPE = 1 (A record)
    "0001"      # QCLASS = 1 (IN = internet)
)

HOST = "127.0.0.1"
PORT = 5300

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.sendto(QUERY, (HOST, PORT))
print(f"[+] Query sent to {HOST}:{PORT}, {len(QUERY)} bytes")

sock.settimeout(3)
try:
    data, addr = sock.recvfrom(512)
    print(f"[+] Response received: {data.hex()}")
except socket.timeout:
    print("[-] No response received (expected for now, server doesn't reply yet)")