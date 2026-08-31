# Python DNS Server

A DNS server built from scratch in Python using raw UDP sockets. No external DNS libraries were used. Every part of the DNS packet, from the header to the answer section, is parsed and built manually. This project was made as a learning exercise to understand how DNS actually works at the byte level.

## What This Project Does

This server listens for DNS queries and responds in one of three ways:

1. If the requested domain exists in a local records file, it replies directly with the stored answer.
2. If the domain is not found locally, it forwards the query to a public DNS server (Google's 8.8.8.8) and relays the response back to the client.
3. If the domain cannot be resolved anywhere, it replies with a proper NXDOMAIN error, which is the standard DNS way of saying "this domain does not exist".

## Files in This Project

| File | Purpose |
|---|---|
| `dns_server.py` | The main server. Run this to start the DNS server. |
| `records.json` | A simple database of domain names and their records. Edit this file to add or change records without touching any code. |
| `test_client.py` | A small script for manually sending a test DNS query to the server. |

## How to Run It

1. Make sure `dns_server.py` and `records.json` are in the same folder.
2. Start the server:
   ```
   python dns_server.py
   ```
3. You should see:
   ```
   [+] DNS server listening on 127.0.0.1:5300...
   [+] Loaded 5 local record(s) from records.json
   ```
4. In a separate terminal, send a test query:
   ```
   python test_client.py
   ```

The server runs on port 5300 instead of the standard port 53, since binding to port 53 requires admin privileges on most systems.

## Features Explained

### 1. Raw UDP Socket Server

DNS runs over UDP, unlike a typical web server which runs over TCP. The server opens a `SOCK_DGRAM` socket and listens for incoming packets using `recvfrom()`, which also returns the sender's address so a reply can be sent back to the right place.

### 2. DNS Header Parsing

Every DNS packet starts with a fixed 12 byte header containing an ID, flags, and counts for questions, answers, and other sections. The `parse_header()` function reads these 12 bytes using Python's `struct` module and turns them into readable values.

### 3. Question Section Parsing

DNS domain names are not stored as plain text with dots. Instead, they use a length prefixed label format. For example, `example.com` is stored as `[7]example[3]com[0]`, where each number tells you how many characters follow. The `parse_question()` function decodes this format back into a normal domain name string.

### 4. Local Records Lookup and Response Building

The server keeps a dictionary of known domains loaded from `records.json`. When a match is found, `build_response()` constructs a complete DNS response packet by hand, including:

- A header with the response flag set
- The original question echoed back
- An answer section containing the resolved value

A DNS compression pointer (`0xC00C`) is used in the answer section instead of repeating the full domain name, which is how real DNS servers save space.

### 5. Multiple Record Types

The server supports three record types:

- **A** records, which map a domain to an IPv4 address
- **AAAA** records, which map a domain to an IPv6 address
- **CNAME** records, which map a domain to another domain name

Each type stores its answer data differently inside the packet, so `encode_rdata()` handles the encoding differently depending on the record type.

### 6. Forwarding to Upstream DNS

If a domain is not found in the local records file, the server does not just give up. It forwards the exact same raw query bytes to Google's public DNS server (8.8.8.8) and relays whatever response comes back straight to the original client. This turns the server into a basic recursive resolver.

### 7. NXDOMAIN Handling

If a domain cannot be found locally and the upstream server also fails to respond, the server sends back a proper DNS error response with the RCODE set to 3, which means NXDOMAIN. This tells the client clearly that the domain does not exist, rather than leaving it waiting with no response at all.

### 8. Configurable Records File

Instead of hardcoding domain records inside the Python code, all records live in `records.json`. This file can be edited freely to add new domains, change IP addresses, or add CNAME and AAAA entries, without ever touching the server code.

## Example records.json Format

```json
{
    "example.com": {"type": "A", "value": "93.184.216.34"},
    "test.local": {"type": "A", "value": "127.0.0.1"},
    "www.example.com": {"type": "CNAME", "value": "example.com"},
    "ipv6.example.com": {"type": "AAAA", "value": "2606:2800:220:1:248:1893:25c8:1946"}
}
```

## What Was Learned

- How the DNS protocol structures its packets at the byte level
- How to use Python's `struct` module to pack and unpack binary data
- How UDP sockets work compared to TCP
- How DNS domain name encoding and compression pointers work
- How a basic recursive DNS resolver forwards unknown queries
- How to build a configurable system that separates data from code

## Possible Future Improvements

- Strict type matching, so a request for an AAAA record does not return an A record even if one exists
- Support for more record types such as MX and TXT
- A command line tool to add or remove records without manually editing the JSON file
- Caching of forwarded responses to reduce repeated upstream lookups
- Logging queries to a file for later analysis