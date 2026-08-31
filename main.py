import socket
import struct
import json

HOST = "127.0.0.1"
PORT = 5300

UPSTREAM_DNS = "8.8.8.8"   # Google's public DNS server
UPSTREAM_PORT = 53
FORWARD_TIMEOUT = 3         # seconds to wait before giving up on upstream

#! Our own tiny "DNS database": domain name -> IP address

RECORDS = {
    "example.com":'93.184.216.34',
    "test.local":'127.0.0.1'
}
RECORDS_FILE = "records.json"

# Standard DNS type numbers - these are fixed by the DNS spec
TYPE_NUMBERS = {
    "A": 1,
    "CNAME": 5,
    "AAAA": 28,
}

def forward_query(query_data):
    
    upstream_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    upstream_sock.settimeout(FORWARD_TIMEOUT)

    try:
        upstream_sock.sendto(query_data,(UPSTREAM_DNS,UPSTREAM_PORT))
        respone_data,_ = upstream_sock.recvfrom(512)
        return respone_data
    except socket.timeout:
        return None
    finally:
        upstream_sock.close()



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




def load_recored():
    try:
        with open(RECORDS_FILE,"r") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"[-] {RECORDS_FILE} not found, starting with no local records")
        return {}
    except json.JSONDecodeError as e:
        print(f"[-] Error parsing {RECORDS_FILE}: {e}")
        return {}

def encode_domain_name(domain_name):
     # Reverse of parsing: turn "example.com" back into [7]example[3]com[0]
     parts = domain_name.split(".")
     encoded = b""
     for part in parts:
         encoded += bytes([len(part)]) + part.encode("ascii")
     encoded += b"\x00"  # null terminator marks end of name
    
     return encoded
 
def encode_rdata(record_type, value):
    # Each record type stores its answer data differently in RDATA
    if record_type == "A":
        return socket.inet_aton(value)  # "1.2.3.4" -> 4 raw bytes
    elif record_type == "AAAA":
        return socket.inet_pton(socket.AF_INET6, value)  # IPv6 -> 16 raw bytes
    elif record_type == "CNAME":
        return encode_domain_name(value)  # another domain name, same format as QNAME
    else:
        raise ValueError(f"Unsupported record type: {record_type}")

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
     # Reverse of parsing: turn "example.com" back into [7]example[3]com[0]
    parts = domain_name.split(".")
    encoded = b""
    for part in parts:
        encoded += bytes([len(part)]) + part.encode("ascii")
    
    encoded += b"\x00" # null terminator marks end of name
    return encoded

def build_response(query_header, question, record_type, value):
    # --- Header ---
    response_id = query_header["id"]  # must match the query's ID
 
    # Flags breakdown (as a 16-bit value):
    # QR=1 (this is a response), Opcode=0000, AA=0, TC=0, RD=1 (copy client's request),
    # RA=1 (we support recursion... sort of), Z=000, RCODE=0000 (no error)
    flags = 0x8180
 
    qdcount = 1
    ancount = 1
    nscount = 0
    arcount = 0
 
    header = struct.pack(">6H", response_id, flags, qdcount, ancount, nscount, arcount)
 
    # --- Question section (echoed back exactly as received) ---
    qname = encode_domain_name(question["domain_name"])
    question_section = qname + struct.pack(">HH", question["qtype"], question["qclass"])
 
    # --- Answer section ---
    # 0xC00C is a compression pointer meaning "name is at byte offset 12"
    # (right after the 12-byte header, where the question's name starts)
    name_pointer = struct.pack(">H", 0xC00C)
 
    answer_type = TYPE_NUMBERS[record_type]
    answer_class = 1      # IN
    ttl = 300              # how long (seconds) a resolver may cache this
    rdata = encode_rdata(record_type, value)
    rdlength = len(rdata)
 
    answer_section = (
        name_pointer
        + struct.pack(">HHIH", answer_type, answer_class, ttl, rdlength)
        + rdata
    )
 
    return header + question_section + answer_section


def build_nxdomain_response(query_headers, question):
    # NXDOMAIN tells the client "this domain does not exist"
    response_id = query_headers["id"]
    # Same flags as before, but RCODE (last 4 bits) = 3, which means NXDOMAIN
    # 0x8180 was RCODE=0 (no error); 0x8183 sets RCODE=3 (name error)
    
    flags = 0x8183

    qcount = 1
    ancount = 0 # no answer records, since the domain doest't exist
    nscount = 0
    arcount = 0
    
    header = struct.pack(">6H", response_id,flags,qcount,ancount,nscount,arcount)
    qname = encode_domain_name(question["domain_name"])
    question_section = qname +  struct.pack(">HH", question["qtype"], question["qclass"])

    return header + question_section
    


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

        records = load_recored()
        print(f"[+] Loaded {len(records)} local record(s) from {RECORDS_FILE}")

        # No reply sent yet - that's the next step
        
        domain = question["domain_name"]
 
        if domain in records:
            record = records[domain]
            response = build_response(header, question, record["type"], record["value"])
            sock.sendto(response, addr)
            print(f"[+] Replied with {record['type']} {record['value']} for {domain} (local record)")
        else:
            print(f"[i] No local record for {domain}, forwarding to {UPSTREAM_DNS}...")
            response = forward_query(data)
 
            if response:
                sock.sendto(response, addr)
                print(f"[+] Forwarded response for {domain} back to client")
            else:
                print(f"[-] Upstream did not respond, sending NXDOMAIN for {domain}")
                nx_response = build_nxdomain_response(header, question)
                sock.sendto(nx_response, addr)


if __name__ == "__main__":
    main()