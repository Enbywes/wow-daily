import subprocess, base64, gzip, json
subprocess.run(["python3", "tools/build_talents.py"], check=True)
print("RESULTZ " + base64.b64encode(gzip.compress(open("data/talents.json", "rb").read(), 9)).decode())
