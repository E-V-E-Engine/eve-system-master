import os
import urllib.request
import urllib.error
import subprocess
import re
import sys

def find_master():
    host = os.getenv("MASTER_HOST") or "localhost"
    try:
        import socket
        ip = socket.gethostbyname(host)
        req = urllib.request.Request(f"http://{ip}:8001/health")
        with urllib.request.urlopen(req, timeout=1) as response:
            if response.status == 200:
                print(ip)
                return
    except Exception:
        pass

    # Attempt 2: Scan ARP table
    try:
        arp_out = subprocess.check_output("arp -a", shell=True).decode()
        # Find all IPs
        ips = re.findall(r"10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.\d+\.\d+\.\d+", arp_out)
        unique_ips = list(set(ips))

        for ip in unique_ips:
            if ip.endswith(".255") or ip.endswith(".1"): # Skip broadcast and common router IPs
                continue
            try:
                # Our master API runs on port 8001 (or 80)
                url = f"http://{ip}:8001/health"
                # Just checking if port is open
                req = urllib.request.Request(url, method="GET")
                with urllib.request.urlopen(req, timeout=0.5) as response:
                    print(ip)
                    return
            except urllib.error.HTTPError as e:
                if e.code in [404, 405]: # Port is open, just wrong path
                    print(ip)
                    return
            except Exception:
                continue
    except Exception:
        pass

    print(host)

if __name__ == "__main__":
    find_master()
