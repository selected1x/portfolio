import socket,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parent
for port in range(8509,8600):
    with socket.socket() as s:
        try:s.bind(('127.0.0.1',port))
        except OSError:continue
    print(f'MatchLab: http://localhost:{port}',flush=True)
    sys.exit(subprocess.call([sys.executable,'-m','streamlit','run',str(root/'home12.py'),'--server.address','localhost','--server.port',str(port),'--browser.gatherUsageStats','false'],cwd=root))
raise SystemExit('Bos port bulunamadi.')
