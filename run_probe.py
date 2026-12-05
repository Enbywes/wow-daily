import gzip, base64, json
import gear_advice
r = gear_advice.run()
print("RESULTZ " + base64.b64encode(gzip.compress(json.dumps(r, ensure_ascii=False).encode(), 9)).decode())
