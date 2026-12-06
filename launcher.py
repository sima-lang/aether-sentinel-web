# launcher.py
import subprocess
import sys
import time
import webbrowser
import signal
from pathlib import Path

def launch():
    print("🚀 Aether Sentinel Launcher v6.0")
    
    base_dir = Path(__file__).parent.resolve()
    backend_script = base_dir / "backend" / "main.py"
    
    if not backend_script.exists():
        print(f"❌ Error: {backend_script} not found!")
        input("Press Enter to exit...")
        return

    cmd = ["pkexec", sys.executable, str(backend_script)]
    
    try:
        print("🔑 Requesting administrator privileges via PolicyKit...")
        
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        url = "http://localhost:8000"
        print("⏳ Starting web server with elevated privileges...")
        
        for i in range(30):
            time.sleep(1)
            
            if process.poll() is not None:
                err = process.stderr.read()
                print(f"❌ Server exited: {err}")
                return
                
            try:
                import urllib.request
                urllib.request.urlopen(url, timeout=1)
                break
            except:
                continue
        else:
            print("❌ Server did not respond in time.")
            process.kill()
            return

        print(f"✅ Server running: {url}")
        print("🌐 Opening browser...")
        webbrowser.open(url)
        print("💡 Terminal can be minimized. Press Ctrl+C to stop.")
        
        process.wait()
        
    except KeyboardInterrupt:
        print("\n🛑 Stopping server...")
        try:
            # Сначала пробуем мягко
            process.terminate()
            process.wait(timeout=3)
        except PermissionError:
            # Если нет прав (из-за pkexec), убиваем жестко
            print("⚠️ Cannot send SIGTERM to root process. Sending SIGKILL...")
            try:
                process.kill()
                process.wait(timeout=2)
            except:
                pass
        except Exception:
            pass
            
        print("✅ Aether Sentinel stopped.")
        
    except FileNotFoundError:
        print("❌ 'pkexec' not found. Install policykit-1.")
    except Exception as e:
        print(f"❌ Critical error: {e}")

if __name__ == "__main__":
    launch()