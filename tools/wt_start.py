import sys
sys.path.insert(0, "/opt/axmcp")
import server

TID = "48e4d40e-3c21-4af5-af39-3746f85d0e7c"
print(server.tool_scan_start({"target_id": TID}).get("text"))
