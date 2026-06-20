import socket, re

MSG = "\r\n".join([
    'M-SEARCH * HTTP/1.1',
    'HOST: 239.255.255.250:1900',
    'MAN: "ssdp:discover"',
    'MX: 2',
    'ST: urn:schemas-sony-com:service:ScalarWebAPI:1',
    '', ''])

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
s.bind(("192.168.122.122", 0))
s.settimeout(4)
s.sendto(MSG.encode(), ("239.255.255.250", 1900))
seen=set()
while True:
    try:
        data, addr = s.recvfrom(2048)
    except socket.timeout:
        break
    txt = data.decode(errors="replace")
    if addr in seen: continue
    seen.add(addr)
    print("FROM", addr)
    m = re.search(r'(?im)^LOCATION:\s*(.+)$', txt)
    if m: print("LOCATION:", m.group(1).strip())
    print("----")
if not seen:
    print("No SSDP responses")
